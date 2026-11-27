from typing import Any, Dict
from fastapi import APIRouter, Depends

from app.models import PayoutRequest
from app.security import require_user
from app.services.author_service import AuthorService

router = APIRouter(prefix="/api/author", tags=["Author"])


@router.get("/dashboard")
def get_dashboard(current_user: Dict[str, Any] = Depends(require_user)):
    return AuthorService.get_author_dashboard(current_user["id"])


@router.get("/profile/{author_id}")
@router.get("/{author_id}/profile")
def get_author_profile_route(author_id: int):
    return AuthorService.get_public_author_profile(author_id)


@router.post("/payout")
def request_payout(
    payout_data: PayoutRequest,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return AuthorService.request_payout(
        author_id=current_user["id"],
        amount=payout_data.amount,
        payment_details=payout_data.payment_details,
    )


@router.delete("/mockups/{mockup_id}")
def delete_author_mockup(
    mockup_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return AuthorService.delete_mockup(mockup_id=mockup_id, user_id=current_user["id"])
