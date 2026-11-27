"""
FastAPI security dependencies, session cookies, URL validation, and public payload sanitizers.
"""
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, Response

from app.config import JWT_EXPIRE_SECONDS
from app.crypto import create_access_token, decode_access_token
from app.database import get_db

ACCESS_COOKIE_NAME = "mh_access_token"

USER_PUBLIC_COLUMNS = (
    "id, email, name, role, balance, avatar_url, created_at, "
    "social_telegram, social_behance, social_dribbble, "
    "banner_url, bio, featured_mockup_ids"
)


def set_auth_cookie(response: Response, token: str, request: Optional[Request] = None) -> None:
    is_https = False
    if request is not None:
        proto = request.headers.get("x-forwarded-proto") or request.url.scheme
        is_https = proto == "https"
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=JWT_EXPIRE_SECONDS,
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")


def _extract_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


def get_optional_user(request: Request) -> Optional[Dict[str, Any]]:
    """Extract and validate authenticated user from Bearer JWT or HttpOnly cookie, if present."""
    token = _extract_token(request)
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        return None

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(f"SELECT {USER_PUBLIC_COLUMNS} FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def require_user(user: Optional[Dict[str, Any]] = Depends(get_optional_user)) -> Dict[str, Any]:
    """Require valid JWT authentication (401 Unauthorized otherwise)."""
    if not user:
        raise HTTPException(status_code=401, detail="Требуется авторизация (войдите в аккаунт)")
    return user


def require_admin(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    """Require administrator role (403 Forbidden otherwise)."""
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Доступ запрещен: требуются права Администратора платформы",
        )
    return user


def sanitize_mockup_public(item: Dict[str, Any]) -> Dict[str, Any]:
    """Remove protected Google Drive download URLs and internal paths from public API payloads."""
    item.pop("external_download_url", None)
    item.pop("file_path", None)
    return item


def normalize_external_download_url(raw_url: str) -> str:
    """
    Validate and normalize Google Drive or external HTTPS download URL.
    Rejects non-http(s) schemes (like javascript:, file:, data:) to prevent XSS/SSRF.
    Converts Google Drive view URLs (/file/d/<ID>/view) into direct download URLs.
    """
    url = (raw_url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="Укажите ссылку на файл (Google Диск)")

    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="Некорректная ссылка: требуется https://...")

    host = parsed.netloc.lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "169.254.169.254"):
        raise HTTPException(status_code=400, detail="Запрещено указывать локальный адрес")

    # Normalize standard Google Drive share link -> uc?export=download&id=<FILE_ID>
    if "drive.google.com" in host and "/file/d/" in parsed.path:
        parts = [p for p in parsed.path.split("/") if p]
        try:
            d_idx = parts.index("d")
            file_id = parts[d_idx + 1]
            return f"https://drive.google.com/uc?export=download&id={file_id}"
        except (ValueError, IndexError):
            pass

    return url
