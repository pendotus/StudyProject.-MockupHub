from typing import Any, Dict, Optional
from fastapi import HTTPException

from app.crypto import (
    create_access_token,
    hash_password,
    is_legacy_sha256,
    verify_password,
)
from app.database import get_db

USER_SAFE_COLS = (
    "id, email, name, role, balance, avatar_url, created_at, "
    "social_telegram, social_behance, social_dribbble, "
    "banner_url, bio, featured_mockup_ids"
)


class AuthService:

    @staticmethod
    def register(email: str, password: str, name: str) -> Dict[str, Any]:
        clean_email = email.strip()
        clean_name = name.strip()
        if "@" not in clean_email or "." not in clean_email:
            raise HTTPException(status_code=400, detail="Укажите корректный email")
        if len(password or "") < 4:
            raise HTTPException(status_code=400, detail="Пароль должен содержать минимум 4 символа")

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (clean_email,))
        if cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=400, detail="Пользователь с таким email уже зарегистрирован")

        pwd_hash = hash_password(password)

        # Create user with welcome bonus 1000 ₽
        cursor.execute("""
        INSERT INTO users (email, password_hash, name, role, balance)
        VALUES (?, ?, ?, 'user', 1000.0)
        """, (clean_email, pwd_hash, clean_name))
        new_id = cursor.lastrowid

        # Strict Double-Entry Ledger Entry for Registration Bonus
        cursor.execute("""
        INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
        VALUES (?, 1000.0, 1000.0, 'bonus', ?, 'Приветственный стартовый бонус при регистрации')
        """, (new_id, new_id))

        conn.commit()
        conn.close()

        user_dict = AuthService.get_user_by_id(new_id)
        user_dict["access_token"] = create_access_token(
            user_id=user_dict["id"],
            role=user_dict["role"],
            email=user_dict["email"],
        )
        user_dict["token_type"] = "bearer"
        return user_dict

    @staticmethod
    def login(email: str, password: str) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),))
        user = cursor.fetchone()

        if not user or not verify_password(password, user["password_hash"]):
            conn.close()
            raise HTTPException(status_code=401, detail="Неверный email или пароль")

        # Transparently upgrade legacy SHA-256 hash to PBKDF2 upon valid login
        if is_legacy_sha256(user["password_hash"]):
            upgraded_hash = hash_password(password)
            cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (upgraded_hash, user["id"]))
            conn.commit()

        user_id = user["id"]
        conn.close()

        safe_user = AuthService.get_user_by_id(user_id)
        safe_user["access_token"] = create_access_token(
            user_id=safe_user["id"],
            role=safe_user["role"],
            email=safe_user["email"],
        )
        safe_user["token_type"] = "bearer"
        return safe_user

    @staticmethod
    def get_user_by_id(user_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(f"SELECT {USER_SAFE_COLS} FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        conn.close()
        if not user:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        return dict(user)

    @staticmethod
    def update_profile(
        user_id: int,
        name: Optional[str] = None,
        avatar_url: Optional[str] = None,
        social_telegram: Optional[str] = None,
        social_behance: Optional[str] = None,
        social_dribbble: Optional[str] = None,
        banner_url: Optional[str] = None,
        bio: Optional[str] = None,
        featured_mockup_ids: Optional[str] = None
    ) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        updates = []
        params = []
        if name is not None:
            updates.append("name = ?")
            params.append(name.strip())
        if avatar_url is not None:
            updates.append("avatar_url = ?")
            params.append(avatar_url.strip())
        if social_telegram is not None:
            updates.append("social_telegram = ?")
            params.append(social_telegram.strip())
        if social_behance is not None:
            updates.append("social_behance = ?")
            params.append(social_behance.strip())
        if social_dribbble is not None:
            updates.append("social_dribbble = ?")
            params.append(social_dribbble.strip())
        if banner_url is not None:
            updates.append("banner_url = ?")
            params.append(banner_url.strip())
        if bio is not None:
            updates.append("bio = ?")
            params.append(bio.strip())
        if featured_mockup_ids is not None:
            updates.append("featured_mockup_ids = ?")
            params.append(featured_mockup_ids.strip())

        if updates:
            params.append(user_id)
            cursor.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
            conn.commit()

        conn.close()
        return AuthService.get_user_by_id(user_id)

    @staticmethod
    def list_users() -> list:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, email, name, role, balance FROM users")
        users = [dict(u) for u in cursor.fetchall()]
        conn.close()
        return users
