import sqlite3
from typing import List, Dict, Any, Optional
from app.database import get_db
from app.security import sanitize_mockup_public

class CatalogService:

    ALLOWED_STYLES = {"minimal", "retro", "studio", "urban"}
    ALLOWED_ANGLES = {"front", "top", "isometric", "perspective"}
    ALLOWED_PALETTES = {"dark", "light", "neon", "pastel", "warm", "cool"}
    SORT_MODES = {"popular", "downloads", "newest", "price_asc", "price_desc"}

    @staticmethod
    def list_catalog(
        query: Optional[str] = None,
        category: Optional[str] = None,
        format_filter: Optional[str] = None,
        price_type: Optional[str] = "all",
        style: Optional[str] = None,
        angle: Optional[str] = None,
        palette: Optional[str] = None,
        sort: Optional[str] = "popular"
    ) -> List[Dict[str, Any]]:
        conn = get_db()
        cursor = conn.cursor()

        sql = "SELECT m.* FROM mockups m WHERE m.status = 'active'"
        params = []

        if isinstance(query, str) and query.strip():
            sql += " AND (m.title LIKE ? OR m.description LIKE ? OR m.subcategory_name LIKE ?)"
            q = f"%{query.strip()}%"
            params.extend([q, q, q])

        if isinstance(category, str) and category.lower() != 'all':
            sql += " AND (m.category_name = ? OR m.subcategory_name = ?)"
            params.extend([category, category])

        if isinstance(format_filter, str) and format_filter.lower() != 'all':
            sql += " AND m.format = ?"
            params.append(format_filter)

        if isinstance(price_type, str):
            if price_type == 'free':
                sql += " AND m.is_free = 1"
            elif price_type == 'paid':
                sql += " AND m.is_free = 0"

        if isinstance(style, str) and style.lower() != 'all':
            sql += " AND LOWER(m.style) = LOWER(?)"
            params.append(style)

        if isinstance(angle, str) and angle.lower() != 'all':
            sql += " AND LOWER(m.angle) = LOWER(?)"
            params.append(angle)

        if isinstance(palette, str) and palette.lower() != 'all':
            sql += " AND LOWER(m.color_palette) = LOWER(?)"
            params.append(palette)

        sort_mode = (sort.lower() if isinstance(sort, str) else "popular")
        if sort_mode in ("popular", "downloads"):
            sql += " ORDER BY m.downloads_count DESC, m.sales_count DESC, m.id DESC"
        elif sort_mode == "newest":
            sql += " ORDER BY m.created_at DESC, m.id DESC"
        elif sort_mode == "price_asc":
            sql += " ORDER BY m.price ASC, m.id ASC"
        elif sort_mode == "price_desc":
            sql += " ORDER BY m.price DESC, m.id DESC"
        else:
            sql += " ORDER BY m.downloads_count DESC, m.id DESC"

        cursor.execute(sql, params)
        rows = cursor.fetchall()
        mockups = [dict(r) for r in rows]

        # Gallery lookup map
        cursor.execute("SELECT mockup_id, image_url FROM mockup_gallery ORDER BY display_order ASC, id ASC")
        gallery_map: Dict[int, List[str]] = {}
        for g in cursor.fetchall():
            gallery_map.setdefault(g['mockup_id'], []).append(g['image_url'])

        # Reviews summary lookup map
        cursor.execute("""
        SELECT mockup_id, AVG(rating) as avg_rating, COUNT(*) as cnt 
        FROM mockup_reviews 
        GROUP BY mockup_id
        """)
        review_map: Dict[int, Dict[str, Any]] = {}
        for rev in cursor.fetchall():
            review_map[rev['mockup_id']] = {
                "avg_rating": round(rev['avg_rating'], 1) if rev['avg_rating'] else 0.0,
                "reviews_count": rev['cnt']
            }

        # Users/Authors map
        cursor.execute("""
        SELECT id, name, avatar_url, social_telegram, social_behance, social_dribbble 
        FROM users
        """)
        users_map: Dict[int, Dict[str, Any]] = {u['id']: dict(u) for u in cursor.fetchall()}

        # Author average rating map across all mockups
        cursor.execute("""
        SELECT m.author_id, AVG(r.rating) as avg_rating, COUNT(r.id) as cnt
        FROM mockup_reviews r
        JOIN mockups m ON r.mockup_id = m.id
        GROUP BY m.author_id
        """)
        author_rating_map: Dict[int, float] = {}
        for ar in cursor.fetchall():
            author_rating_map[ar['author_id']] = round(ar['avg_rating'], 1) if ar['avg_rating'] else 0.0

        # Enrich each mockup
        for m in mockups:
            sanitize_mockup_public(m)
            m_id = m['id']
            m['gallery'] = gallery_map.get(m_id, [m['preview_url']] if m.get('preview_url') else [])
            rev_stat = review_map.get(m_id, {"avg_rating": 0.0, "reviews_count": 0})
            m['average_rating'] = rev_stat["avg_rating"]
            m['reviews_count'] = rev_stat["reviews_count"]

            a_info = users_map.get(m['author_id'], {})
            author_name = a_info.get('name', m['author_name'])
            author_rating = author_rating_map.get(m['author_id'], 0.0)

            m['author_username'] = author_name
            m['author_avatar_url'] = a_info.get('avatar_url')
            m['author_rating'] = author_rating
            m['social_telegram'] = a_info.get('social_telegram')
            m['social_behance'] = a_info.get('social_behance')
            m['social_dribbble'] = a_info.get('social_dribbble')
            m['author'] = {
                "id": m['author_id'],
                "name": author_name,
                "username": author_name,
                "avatar_url": a_info.get('avatar_url'),
                "rating": author_rating,
                "social_telegram": a_info.get('social_telegram'),
                "social_behance": a_info.get('social_behance'),
                "social_dribbble": a_info.get('social_dribbble'),
                "socials": {
                    "telegram": a_info.get('social_telegram'),
                    "behance": a_info.get('social_behance'),
                    "dribbble": a_info.get('social_dribbble')
                }
            }

        conn.close()
        return mockups

    @staticmethod
    def get_filter_options() -> Dict[str, Any]:
        return {
            "styles": [
                {"id": "all", "name": "Все стили"},
                {"id": "minimal", "name": "Минимализм"},
                {"id": "retro", "name": "Ретро / Винтаж"},
                {"id": "studio", "name": "Студийный свет"},
                {"id": "urban", "name": "Уличный / Урбан"}
            ],
            "angles": [
                {"id": "all", "name": "Все ракурсы"},
                {"id": "front", "name": "Фронтальный"},
                {"id": "top", "name": "Вид сверху (Top)"},
                {"id": "isometric", "name": "Изометрия"},
                {"id": "perspective", "name": "Динамичная перспектива"}
            ],
            "palettes": [
                {"id": "all", "name": "Все палитры"},
                {"id": "dark", "name": "Темная"},
                {"id": "light", "name": "Светлая"},
                {"id": "neon", "name": "Неоновая"},
                {"id": "pastel", "name": "Пастельная"},
                {"id": "warm", "name": "Теплая"},
                {"id": "cool", "name": "Холодная"}
            ],
            "sort_options": [
                {"id": "popular", "name": "По популярности"},
                {"id": "newest", "name": "Сначала новинки"},
                {"id": "price_asc", "name": "Сначала недорогие"},
                {"id": "price_desc", "name": "Сначала дорогие"}
            ]
        }
