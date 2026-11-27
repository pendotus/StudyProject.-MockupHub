from typing import Any, Dict
from fastapi import APIRouter, Depends, Request, Response

from app.models import UserLogin, UserProfileUpdate, UserRegister
from app.security import (
    clear_auth_cookie,
    require_admin,
    require_user,
    set_auth_cookie,
)
from app.services.auth_service import AuthService
from app.services.author_service import AuthorService

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/register")
def register(user_data: UserRegister, request: Request, response: Response):
    result = AuthService.register(
        email=user_data.email,
        password=user_data.password,
        name=user_data.name,
    )
    set_auth_cookie(response, result["access_token"], request)
    return result


@router.post("/login")
def login(login_data: UserLogin, request: Request, response: Response):
    result = AuthService.login(
        email=login_data.email,
        password=login_data.password,
    )
    set_auth_cookie(response, result["access_token"], request)
    return result


@router.post("/logout")
def logout(response: Response):
    clear_auth_cookie(response)
    return {"status": "success", "message": "Вы вышли из системы"}


@router.get("/me")
def get_current_user(current_user: Dict[str, Any] = Depends(require_user)):
    return AuthService.get_user_by_id(current_user["id"])


@router.put("/profile")
@router.patch("/profile")
def update_profile(
    profile_data: UserProfileUpdate,
    current_user: Dict[str, Any] = Depends(require_user),
):
    return AuthService.update_profile(
        user_id=current_user["id"],
        name=profile_data.name,
        avatar_url=profile_data.avatar_url,
        social_telegram=profile_data.social_telegram,
        social_behance=profile_data.social_behance,
        social_dribbble=profile_data.social_dribbble,
        banner_url=profile_data.banner_url,
        bio=profile_data.bio,
        featured_mockup_ids=profile_data.featured_mockup_ids,
    )


@router.get("/users")
def get_all_users(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AuthService.list_users()


@router.get("/users/{user_id}/profile")
def get_user_public_profile(user_id: int):
    return AuthorService.get_public_author_profile(user_id)
