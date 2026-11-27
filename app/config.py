import os
import secrets
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage_mockups"
STATIC_DIR = BASE_DIR / "app" / "static"

# Persistent data directory (uses /data automatically on Amvera Cloud if writable)
_env_data_dir = os.getenv("MOCKUPHUB_DATA_DIR")
if _env_data_dir:
    DATA_DIR = Path(_env_data_dir)
elif Path("/data").exists() and os.access("/data", os.W_OK):
    DATA_DIR = Path("/data")
else:
    DATA_DIR = BASE_DIR

DB_PATH = Path(os.getenv("MOCKUPHUB_DB_PATH", str(DATA_DIR / "mockuphub.db")))
UPLOADS_DIR = STORAGE_DIR / "uploads" if DATA_DIR == BASE_DIR else DATA_DIR / "uploads"

# Platform Settings
APP_NAME = "MockupHub"
APP_VERSION = "3.1.0-Cloud"
COMMISSION_RATE = 0.20  # 20% platform commission on paid mockups

def _resolve_jwt_secret() -> str:
    env_secret = os.getenv("JWT_SECRET", "").strip()
    if env_secret:
        return env_secret
    secret_file = DATA_DIR / ".jwt_secret"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if secret_file.exists():
            stored = secret_file.read_text(encoding="utf-8").strip()
            if stored:
                return stored
        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        return generated
    except Exception:
        return secrets.token_urlsafe(48)

JWT_SECRET = _resolve_jwt_secret()
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_SECONDS = int(os.getenv("JWT_EXPIRE_SECONDS", str(7 * 24 * 3600)))

# CORS & Security
_raw_cors = os.getenv("CORS_ORIGINS", "")
CORS_ORIGINS = [o.strip() for o in _raw_cors.split(",") if o.strip()]

# Allowed upload extensions & limits
ALLOWED_ARCHIVE_EXTENSIONS = {".psd", ".fig", ".zip", ".tar", ".gz"}
ALLOWED_PREVIEW_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE_BYTES = int(os.getenv("MAX_FILE_SIZE_BYTES", str(20 * 1024 * 1024)))  # 20 MB for previews/uploads
MAX_PREVIEW_BYTES = 10 * 1024 * 1024  # 10 MB for cover previews
