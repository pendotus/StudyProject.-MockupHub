import json
import re
import secrets
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, UploadFile
from PIL import Image

from app.config import (
    ALLOWED_ARCHIVE_EXTENSIONS,
    ALLOWED_PREVIEW_EXTENSIONS,
    MAX_FILE_SIZE_BYTES,
    MAX_PREVIEW_BYTES,
    STORAGE_DIR,
    UPLOADS_DIR,
)
from app.database import get_db
from app.security import normalize_external_download_url, sanitize_mockup_public


def _safe_slug(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9а-яА-ЯёЁ_-]+", "-", text.strip().lower()).strip("-")
    return slug or f"mockup-{secrets.token_hex(4)}"


class MockupService:

    @staticmethod
    def list_mockups(
        query: Optional[str] = None,
        category: Optional[str] = None,
        format_filter: Optional[str] = None,
        price_type: Optional[str] = None,
        style: Optional[str] = None,
        angle: Optional[str] = None,
        sort: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conn = get_db()
        cursor = conn.cursor()

        sql = "SELECT * FROM mockups WHERE status = 'active'"
        params = []

        if isinstance(query, str) and query.strip():
            sql += " AND (title LIKE ? OR description LIKE ? OR subcategory_name LIKE ?)"
            q = f"%{query.strip()}%"
            params.extend([q, q, q])

        if isinstance(category, str) and category.lower() != "all":
            sql += " AND (category_name = ? OR subcategory_name = ?)"
            params.extend([category, category])

        if isinstance(format_filter, str) and format_filter.lower() != "all":
            sql += " AND format = ?"
            params.append(format_filter)

        if isinstance(price_type, str):
            if price_type == "free":
                sql += " AND is_free = 1"
            elif price_type == "paid":
                sql += " AND is_free = 0"

        if isinstance(style, str) and style.lower() != "all":
            sql += " AND LOWER(style) = LOWER(?)"
            params.append(style)

        if isinstance(angle, str) and angle.lower() != "all":
            sql += " AND LOWER(angle) = LOWER(?)"
            params.append(angle)

        sort_mode = sort.lower() if isinstance(sort, str) else None
        if sort_mode in ("popular", "downloads"):
            sql += " ORDER BY downloads_count DESC, id DESC"
        elif sort_mode == "newest":
            sql += " ORDER BY created_at DESC, id DESC"
        elif sort_mode == "price_asc":
            sql += " ORDER BY price ASC, id ASC"
        elif sort_mode == "price_desc":
            sql += " ORDER BY price DESC, id DESC"
        else:
            sql += " ORDER BY id ASC"

        cursor.execute(sql, params)
        rows = cursor.fetchall()
        result = [dict(row) for row in rows]

        cursor.execute(
            "SELECT id, name, avatar_url, social_telegram, social_behance, social_dribbble FROM users"
        )
        users_map = {u["id"]: dict(u) for u in cursor.fetchall()}

        cursor.execute("""
        SELECT m.author_id, AVG(r.rating) as avg_rating
        FROM mockup_reviews r
        JOIN mockups m ON r.mockup_id = m.id
        GROUP BY m.author_id
        """)
        author_rating_map = {
            ar["author_id"]: round(ar["avg_rating"], 1)
            for ar in cursor.fetchall()
            if ar["avg_rating"]
        }

        for m in result:
            sanitize_mockup_public(m)
            a_info = users_map.get(m["author_id"], {})
            author_name = a_info.get("name", m["author_name"])
            author_rating = author_rating_map.get(m["author_id"], 0.0)

            m["author_username"] = author_name
            m["author_avatar_url"] = a_info.get("avatar_url")
            m["author_rating"] = author_rating
            m["social_telegram"] = a_info.get("social_telegram")
            m["social_behance"] = a_info.get("social_behance")
            m["social_dribbble"] = a_info.get("social_dribbble")
            m["author"] = {
                "id": m["author_id"],
                "name": author_name,
                "username": author_name,
                "avatar_url": a_info.get("avatar_url"),
                "rating": author_rating,
                "social_telegram": a_info.get("social_telegram"),
                "social_behance": a_info.get("social_behance"),
                "social_dribbble": a_info.get("social_dribbble"),
                "socials": {
                    "telegram": a_info.get("social_telegram"),
                    "behance": a_info.get("social_behance"),
                    "dribbble": a_info.get("social_dribbble"),
                },
            }

        conn.close()
        return result

    @staticmethod
    def get_mockup_by_id(mockup_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mockups WHERE id = ?", (mockup_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")
        res = sanitize_mockup_public(dict(row))

        cursor.execute(
            "SELECT image_url FROM mockup_gallery WHERE mockup_id = ? ORDER BY display_order ASC",
            (mockup_id,),
        )
        gallery_rows = cursor.fetchall()
        res["gallery"] = (
            [g["image_url"] for g in gallery_rows]
            if gallery_rows
            else ([res["preview_url"]] if res.get("preview_url") else [])
        )

        cursor.execute(
            "SELECT AVG(rating) as avg_rating, COUNT(*) as cnt FROM mockup_reviews WHERE mockup_id = ?",
            (mockup_id,),
        )
        rev_stat = cursor.fetchone()
        res["average_rating"] = (
            round(rev_stat["avg_rating"], 1) if rev_stat and rev_stat["avg_rating"] else 0.0
        )
        res["reviews_count"] = rev_stat["cnt"] if rev_stat else 0

        # Do NOT expose private author email on public product cards
        cursor.execute(
            """
            SELECT id, name, avatar_url, role,
                   social_telegram, social_behance, social_dribbble
            FROM users WHERE id = ?
            """,
            (res["author_id"],),
        )
        author_row = cursor.fetchone()

        cursor.execute(
            """
            SELECT AVG(r.rating) as avg_rating, COUNT(r.id) as cnt
            FROM mockup_reviews r
            JOIN mockups m ON r.mockup_id = m.id
            WHERE m.author_id = ?
            """,
            (res["author_id"],),
        )
        author_rev_stat = cursor.fetchone()
        author_rating = (
            round(author_rev_stat["avg_rating"], 1)
            if author_rev_stat and author_rev_stat["avg_rating"]
            else 0.0
        )
        author_reviews_count = author_rev_stat["cnt"] if author_rev_stat else 0

        author_name = author_row["name"] if author_row else res["author_name"]
        res["author_username"] = author_name
        res["author_rating"] = author_rating
        res["author_reviews_count"] = author_reviews_count
        res["author_avatar_url"] = author_row["avatar_url"] if author_row else None
        res["social_telegram"] = author_row["social_telegram"] if author_row else None
        res["social_behance"] = author_row["social_behance"] if author_row else None
        res["social_dribbble"] = author_row["social_dribbble"] if author_row else None

        res["author"] = {
            "id": res["author_id"],
            "name": author_name,
            "username": author_name,
            "avatar_url": author_row["avatar_url"] if author_row else None,
            "rating": author_rating,
            "social_telegram": author_row["social_telegram"] if author_row else None,
            "social_behance": author_row["social_behance"] if author_row else None,
            "social_dribbble": author_row["social_dribbble"] if author_row else None,
            "socials": {
                "telegram": author_row["social_telegram"] if author_row else None,
                "behance": author_row["social_behance"] if author_row else None,
                "dribbble": author_row["social_dribbble"] if author_row else None,
            },
        }

        conn.close()
        return res

    @staticmethod
    def resolve_download_target(
        mockup_id: int,
        user_email: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Authorize download, audit event, and return either Google Drive external_url or local_path."""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mockups WHERE id = ?", (mockup_id,))
        mockup = cursor.fetchone()
        if not mockup:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")

        user = None
        u_id = user_id if isinstance(user_id, int) else None
        u_email = user_email.strip() if isinstance(user_email, str) and user_email.strip() else None

        if u_id:
            cursor.execute("SELECT id, email, role FROM users WHERE id = ?", (u_id,))
            user = cursor.fetchone()
        elif u_email:
            cursor.execute("SELECT id, email, role FROM users WHERE LOWER(email) = LOWER(?)", (u_email,))
            user = cursor.fetchone()
            if user:
                u_id = user["id"]

        is_free = bool(mockup["is_free"]) or (mockup["price"] == 0)
        is_author = (user and user["id"] == mockup["author_id"]) or (u_id and u_id == mockup["author_id"])
        is_admin = bool(user and user["role"] == "admin")

        has_purchased = False
        if u_id:
            cursor.execute(
                "SELECT 1 FROM user_purchases WHERE user_id = ? AND mockup_id = ?",
                (u_id, mockup_id),
            )
            if cursor.fetchone():
                has_purchased = True

        if not is_free and not (is_author or is_admin or has_purchased):
            conn.close()
            raise HTTPException(
                status_code=403,
                detail="Для скачивания платного мокапа необходимо предварительно приобрести его. Автор мокапа может скачивать его бесплатно.",
            )

        cursor.execute(
            "UPDATE mockups SET downloads_count = downloads_count + 1 WHERE id = ?",
            (mockup_id,),
        )

        resolved_email = user["email"] if user else (u_email or "guest@designer.com")
        cursor.execute(
            """
            INSERT INTO downloads (user_id, mockup_id, user_email)
            VALUES (?, ?, ?)
            """,
            (u_id, mockup_id, resolved_email),
        )

        # Auto-register free download into user's library if logged in
        if u_id and is_free and not has_purchased:
            cursor.execute(
                """
                INSERT OR IGNORE INTO user_purchases (user_id, mockup_id, price_paid, payment_method)
                VALUES (?, ?, 0.0, 'free_download')
                """,
                (u_id, mockup_id),
            )

        conn.commit()
        conn.close()

        ext_url = mockup["external_download_url"] if "external_download_url" in mockup.keys() else None
        if ext_url:
            return {
                "external_url": ext_url,
                "local_path": None,
                "filename": f"{mockup['slug']}{mockup['format'].lower()}",
            }

        rel = (mockup["file_path"] or "").lstrip("/")
        if rel.startswith("storage_mockups/"):
            rel = rel[len("storage_mockups/"):]
        full_path = STORAGE_DIR / rel

        if full_path.exists():
            return {"external_url": None, "local_path": full_path, "filename": full_path.name}

        fallback = STORAGE_DIR / "tv wall" / "Retro TV Screen Mockup_1.psd"
        if fallback.exists():
            return {"external_url": None, "local_path": fallback, "filename": fallback.name}

        raise HTTPException(status_code=404, detail="Файл мокапа отсутствует на сервере и Google Диске")

    @staticmethod
    def record_download(
        mockup_id: int,
        user_email: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Optional[Path]:
        target = MockupService.resolve_download_target(
            mockup_id=mockup_id,
            user_email=user_email,
            user_id=user_id,
        )
        return target.get("local_path") or target.get("external_url")

    @staticmethod
    async def create_mockup(
        title: str,
        category_name: str,
        subcategory_name: str,
        material_name: str,
        format_type: str,
        resolution: str,
        is_free: bool,
        price: float,
        description: str,
        author_id: int,
        external_download_url: Optional[str] = None,
        file_size_mb: Optional[float] = None,
        style: str = "minimal",
        angle: str = "front",
        status: str = "active",
        archive_file: Optional[UploadFile] = None,
        preview_file: Optional[UploadFile] = None,
    ) -> Dict[str, Any]:
        clean_ext_url: Optional[str] = None
        if external_download_url and external_download_url.strip():
            clean_ext_url = normalize_external_download_url(external_download_url)

        has_archive = archive_file is not None and bool(archive_file.filename)
        if not clean_ext_url and not has_archive:
            raise HTTPException(
                status_code=400,
                detail="Укажите ссылку на Google Диск с исходником мокапа или прикрепите файл",
            )

        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        unique_prefix = f"{_safe_slug(title)}_{secrets.token_hex(3)}"

        db_file_path = "google-drive"
        resolved_size_mb = float(file_size_mb) if file_size_mb and file_size_mb > 0 else 65.0
        archive_path: Optional[Path] = None

        if has_archive:
            archive_ext = Path(archive_file.filename).suffix.lower()
            if archive_ext not in ALLOWED_ARCHIVE_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Недопустимый формат архива: {archive_ext}. Разрешены: {', '.join(ALLOWED_ARCHIVE_EXTENSIONS)}",
                )
            content = await archive_file.read(MAX_FILE_SIZE_BYTES + 1)
            if len(content) > MAX_FILE_SIZE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail="Размер загружаемого файла превышает лимит сервера. Загрузите файл на Google Диск и вставьте ссылку!",
                )
            archive_filename = f"{unique_prefix}{archive_ext}"
            archive_path = UPLOADS_DIR / archive_filename
            archive_path.write_bytes(content)
            db_file_path = f"uploads/{archive_filename}"
            resolved_size_mb = max(0.1, round(len(content) / (1024 * 1024), 1))

        # Preview Handling (lightweight cover stored locally / on persistent volume)
        preview_url = "/storage/tv wall/preview.jpg"
        if preview_file and preview_file.filename:
            preview_ext = Path(preview_file.filename).suffix.lower()
            if preview_ext not in ALLOWED_PREVIEW_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Недопустимый формат превью: {preview_ext}. Разрешены: {', '.join(ALLOWED_PREVIEW_EXTENSIONS)}",
                )
            prev_bytes = await preview_file.read(MAX_PREVIEW_BYTES + 1)
            if len(prev_bytes) > MAX_PREVIEW_BYTES:
                raise HTTPException(status_code=413, detail="Превью-картинка не должна превышать 10 МБ")
            preview_filename = f"preview_{unique_prefix}{preview_ext}"
            preview_path = UPLOADS_DIR / preview_filename
            preview_path.write_bytes(prev_bytes)
            preview_url = f"/uploads/{preview_filename}"
        elif archive_path and archive_path.suffix.lower() == ".psd":
            try:
                psd_img = Image.open(archive_path)
                preview_filename = f"preview_{unique_prefix}.jpg"
                preview_path = UPLOADS_DIR / preview_filename
                psd_img.save(preview_path, "JPEG")
                preview_url = f"/uploads/{preview_filename}"
            except Exception:
                pass

        safe_status = status if status in ("active", "draft") else "active"
        safe_style = style if style in ("minimal", "retro", "studio", "urban") else "minimal"
        safe_angle = angle if angle in ("front", "top", "isometric", "perspective") else "front"
        default_rect = json.dumps({"x": 0.25, "y": 0.20, "w": 0.50, "h": 0.55, "width": 0.50, "height": 0.55, "radius": 10})

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM categories WHERE name = ? LIMIT 1", (category_name,))
        cat_row = cursor.fetchone()
        cat_id = cat_row["id"] if cat_row else 1

        cursor.execute("SELECT name FROM users WHERE id = ?", (author_id,))
        user_row = cursor.fetchone()
        author_name = user_row["name"] if user_row else "Автор"

        cursor.execute(
            """
            INSERT INTO mockups (
                title, slug, description, category_id, category_name, subcategory_name, material_name,
                format, file_size_mb, resolution, layers_type, license, is_free, price,
                file_path, external_download_url, preview_url,
                author_id, author_name, downloads_count, sales_count,
                style, angle, status, color_palette, screen_rect
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, 'dark', ?)
            """,
            (
                title.strip(),
                unique_prefix,
                (description or "Высокодетализированный мокап со смарт-объектами.").strip(),
                cat_id,
                category_name,
                subcategory_name,
                material_name,
                format_type.upper(),
                resolved_size_mb,
                resolution or "4000 × 3000 px",
                "Smart Objects",
                "Commercial & Personal",
                1 if is_free else 0,
                0.0 if is_free else max(0.0, float(price)),
                db_file_path,
                clean_ext_url,
                preview_url,
                author_id,
                author_name,
                safe_style,
                safe_angle,
                safe_status,
                default_rect,
            ),
        )

        new_id = cursor.lastrowid
        cursor.execute(
            "INSERT INTO mockup_gallery (mockup_id, image_url, display_order) VALUES (?, ?, 1)",
            (new_id, preview_url),
        )
        conn.commit()
        conn.close()

        return MockupService.get_mockup_by_id(new_id)
