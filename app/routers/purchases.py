from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.models import PurchaseCreate
from app.security import require_user
from app.services.purchase_service import PurchaseService

router = APIRouter(prefix="/api/purchases", tags=["Purchases"])


@router.get("")
@router.get("/")
def list_user_purchases(current_user: Dict[str, Any] = Depends(require_user)):
    return PurchaseService.get_user_purchased_mockups(user_id=current_user["id"])


@router.get("/{user_id}")
def list_user_purchases_by_id(
    user_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    if current_user["id"] != user_id and current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Доступ к чужим покупкам запрещен")
    return PurchaseService.get_user_purchased_mockups(user_id=user_id)


@router.get("/check/{mockup_id}")
def check_purchase(
    mockup_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return {
        "user_id": current_user["id"],
        "mockup_id": mockup_id,
        "purchased": PurchaseService.is_mockup_purchased(
            user_id=current_user["id"],
            mockup_id=mockup_id,
        ),
    }


@router.post("")
@router.post("/")
def create_purchase(
    req: PurchaseCreate,
    current_user: Dict[str, Any] = Depends(require_user),
):
    # Only free mockups or author/admin own recordings may bypass payment checkout
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT is_free, price, author_id FROM mockups WHERE id = ?", (req.mockup_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Мокап не найден")

    is_free = bool(row["is_free"]) or (row["price"] == 0)
    is_owner_or_admin = (current_user["id"] == row["author_id"]) or (current_user.get("role") == "admin")
    if not is_free and not is_owner_or_admin:
        raise HTTPException(
            status_code=403,
            detail="Платный мокап можно получить только через оплату (/buy или /cart/checkout)",
        )

    return PurchaseService.record_purchase(
        user_id=current_user["id"],
        mockup_id=req.mockup_id,
        price_paid=0.0,
        payment_method="free_download" if is_free else "author_access",
    )
