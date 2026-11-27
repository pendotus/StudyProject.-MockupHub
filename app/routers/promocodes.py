from typing import Any, Dict
from fastapi import APIRouter, Depends

from app.models import PromocodeCreateRequest, PromocodeValidateRequest
from app.security import require_admin, require_user
from app.services.promocode_service import PromocodeService

router = APIRouter(prefix="/api/promocodes", tags=["Promocodes"])


@router.get("")
@router.get("/")
def list_promocodes():
    """Получить список активных промокодов."""
    return PromocodeService.list_active_promocodes()


@router.post("/validate")
def validate_promocode(
    data: PromocodeValidateRequest,
    current_user: Dict[str, Any] = Depends(require_user),
):
    """Проверить промокод и рассчитать скидку для корзины."""
    return PromocodeService.validate_and_apply(
        code=data.code,
        user_id=current_user["id"],
        cart_total=data.cart_total,
        record_redemption=False,
    )


@router.post("")
@router.post("/")
def create_promocode(
    data: PromocodeCreateRequest,
    current_admin: Dict[str, Any] = Depends(require_admin),
):
    """Создать новый промокод (только администратор)."""
    return PromocodeService.create_promocode(
        code=data.code,
        discount_type=data.discount_type,
        discount_value=data.discount_value,
        max_uses=data.max_uses,
    )
