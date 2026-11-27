"""
Pure cryptographic utilities (stdlib-only):
- PBKDF2-HMAC-SHA256 password hashing with per-user 16-byte random salt
- Constant-time verification with transparent legacy SHA-256 upgrade support
- RFC 7519 HS256 JWT token generation and validation
"""
import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional

from app.config import JWT_EXPIRE_SECONDS, JWT_SECRET

LEGACY_AUTH_SALT = "mockuphub_strpo_2026_salt"
PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def is_legacy_sha256(stored_hash: str) -> bool:
    return bool(stored_hash) and len(stored_hash) == 64 and not stored_hash.startswith("pbkdf2$")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify password against PBKDF2 or legacy salted SHA-256 hash using constant-time comparison."""
    if not stored_hash or not plain_password:
        return False

    if stored_hash.startswith("pbkdf2$"):
        try:
            _, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
            iterations = int(iter_str)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(hash_hex)
            actual = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, iterations)
            return hmac.compare_digest(actual, expected)
        except Exception:
            return False

    if is_legacy_sha256(stored_hash):
        legacy = hashlib.sha256((LEGACY_AUTH_SALT + plain_password).encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy, stored_hash)

    return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_access_token(user_id: int, role: str, email: str, expires_in: int = JWT_EXPIRE_SECONDS) -> str:
    """Create a signed HS256 JWT token."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "role": role,
        "email": email,
        "iat": now,
        "exp": now + expires_in,
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify HS256 JWT signature and expiration. Returns payload dict or None."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(actual_sig, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None
