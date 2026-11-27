from fastapi import APIRouter
from app.services.author_service import AuthorService

router = APIRouter(prefix="/api/authors", tags=["Authors"])

@router.get("/{author_id}")
def get_author_profile(author_id: int):
    return AuthorService.get_public_author_profile(author_id)
