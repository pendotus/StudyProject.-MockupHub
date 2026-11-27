from typing import Any, Dict
from fastapi import APIRouter, Depends, Query

from app.models import AuthorReplyCreate, ReviewCreate
from app.security import require_user
from app.services.review_service import ReviewService

router = APIRouter(prefix="/api/reviews", tags=["Reviews"])


@router.get("")
@router.get("/")
def list_reviews_by_query(mockup_id: int = Query(..., description="ID мокапа")):
    return ReviewService.list_reviews(mockup_id=mockup_id)


@router.get("/{mockup_id}")
def list_reviews_by_path(mockup_id: int):
    return ReviewService.list_reviews(mockup_id=mockup_id)


@router.post("")
@router.post("/")
def create_review(
    review_data: ReviewCreate,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return ReviewService.add_review(
        mockup_id=review_data.mockup_id,
        user_id=current_user["id"],
        rating=review_data.rating,
        comment=review_data.comment,
    )


@router.post("/{review_id}/reply")
def reply_to_review(
    review_id: int,
    reply_data: AuthorReplyCreate,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return ReviewService.add_author_reply(
        review_id=review_id,
        author_id=current_user["id"],
        reply=reply_data.reply,
    )
