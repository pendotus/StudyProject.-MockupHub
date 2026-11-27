from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import (
    APP_NAME,
    APP_VERSION,
    CORS_ORIGINS,
    STATIC_DIR,
    STORAGE_DIR,
    UPLOADS_DIR,
)
from app.database import get_db, init_db
from app.routers import (
    admin,
    audit,
    auth,
    author,
    authors,
    cart,
    catalog,
    categories,
    mockups,
    presets,
    promocodes,
    purchases,
    reports,
    reviews,
)
from app.services.author_service import AuthorService


def ensure_db_schema():
    init_db()
    conn = get_db()
    cursor = conn.cursor()
    tables = [
        r[0]
        for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    ]
    for req_table in [
        "cart_items",
        "user_purchases",
        "mockup_reviews",
        "mockup_gallery",
        "promocodes",
        "promocode_redemptions",
        "search_presets",
    ]:
        if req_table not in tables:
            init_db()
            break

    mockup_cols = [r[1] for r in cursor.execute("PRAGMA table_info(mockups)").fetchall()]
    if "style" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN style TEXT DEFAULT 'minimal';")
    if "angle" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN angle TEXT DEFAULT 'front';")
    if "status" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN status TEXT NOT NULL DEFAULT 'active';")
    if "color_palette" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN color_palette TEXT DEFAULT 'dark';")
    if "screen_rect" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN screen_rect TEXT;")
    if "external_download_url" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN external_download_url TEXT;")

    user_cols = [r[1] for r in cursor.execute("PRAGMA table_info(users)").fetchall()]
    if "social_telegram" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN social_telegram TEXT;")
    if "social_behance" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN social_behance TEXT;")
    if "social_dribbble" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN social_dribbble TEXT;")
    if "banner_url" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN banner_url TEXT;")
    if "bio" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN bio TEXT;")
    if "featured_mockup_ids" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN featured_mockup_ids TEXT;")

    conn.commit()
    conn.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ensure_db_schema()
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="MockupHub API — Учебный проект по СТРПО (Преподаватель Волков А.И., студент Яцив Марк)",
    lifespan=lifespan,
)

allowed_origins = CORS_ORIGINS if CORS_ORIGINS else ["http://localhost:8000", "http://127.0.0.1:8000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(mockups.router)
app.include_router(catalog.router)
app.include_router(categories.router)
app.include_router(auth.router)
app.include_router(author.router)
app.include_router(authors.router)
app.include_router(cart.router)
app.include_router(reviews.router)
app.include_router(purchases.router)
app.include_router(audit.router)
app.include_router(admin.router)
app.include_router(promocodes.router)
app.include_router(presets.router)
app.include_router(reports.router)


@app.get("/api/users/{user_id}/profile", tags=["Users"])
def get_user_profile_direct(user_id: int):
    return AuthorService.get_public_author_profile(user_id)


STORAGE_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    return FileResponse(STATIC_DIR / "favicon.ico", media_type="image/x-icon")


@app.get("/")
def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/admin")
def serve_admin():
    return FileResponse(STATIC_DIR / "admin.html")


@app.get("/audit")
def redirect_audit():
    return RedirectResponse(url="/admin")


@app.get("/health")
def health_check():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}
