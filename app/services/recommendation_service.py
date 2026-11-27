import sqlite3
from typing import List, Dict, Any, Optional
from fastapi import HTTPException
from app.database import get_db
from app.security import sanitize_mockup_public

class RecommendationService:

    @staticmethod
    def get_similar_mockups(mockup_id: int, limit: int = 4) -> List[Dict[str, Any]]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM mockups WHERE id = ?", (mockup_id,))
        raw_target = cursor.fetchone()
        if not raw_target:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")
        target = dict(raw_target)

        # Fetch other active mockups
        cursor.execute("""
        SELECT * FROM mockups
        WHERE id != ? AND status = 'active'
        """, (mockup_id,))
        candidates = [dict(m) for m in cursor.fetchall()]

        t_subcat = target['subcategory_name']
        t_cat = target['category_name']
        t_style = target.get('style') or ''
        t_angle = target.get('angle') or ''
        t_palette = target.get('color_palette') or ''

        # Rank candidates based on semantic & stylistic similarity
        for c in candidates:
            score = 0
            if c['subcategory_name'] == t_subcat:
                score += 4
            elif c['category_name'] == t_cat:
                score += 2

            if c.get('style') and c.get('style') == t_style:
                score += 3

            if c.get('color_palette') and c.get('color_palette') == t_palette:
                score += 2

            if c.get('angle') and c.get('angle') == t_angle:
                score += 1

            c['_score'] = score

        # Sort by score DESC, then downloads_count DESC
        candidates.sort(key=lambda x: (x['_score'], x.get('downloads_count', 0)), reverse=True)
        recommended = candidates[:limit]

        # Gallery lookup map
        cursor.execute("SELECT mockup_id, image_url FROM mockup_gallery ORDER BY display_order ASC")
        gallery_map = {}
        for g in cursor.fetchall():
            gallery_map.setdefault(g['mockup_id'], []).append(g['image_url'])

        # Reviews lookup map
        cursor.execute("SELECT mockup_id, AVG(rating) as avg_r, COUNT(*) as cnt FROM mockup_reviews GROUP BY mockup_id")
        reviews_map = {r['mockup_id']: {"avg_rating": round(r['avg_r'], 1) if r['avg_r'] else 0.0, "reviews_count": r['cnt']} for r in cursor.fetchall()}

        # Users map for author details
        cursor.execute("SELECT id, name, avatar_url, social_telegram, social_behance, social_dribbble FROM users")
        users_map = {u['id']: dict(u) for u in cursor.fetchall()}

        for m in recommended:
            sanitize_mockup_public(m)
            m_id = m['id']
            m.pop('_score', None)
            m['gallery'] = gallery_map.get(m_id, [m['preview_url']] if m.get('preview_url') else [])
            rev_stat = reviews_map.get(m_id, {"avg_rating": 0.0, "reviews_count": 0})
            m['average_rating'] = rev_stat["avg_rating"]
            m['reviews_count'] = rev_stat["reviews_count"]

            u = users_map.get(m['author_id'], {})
            author_name = u.get('name', m['author_name'])
            m['author_username'] = author_name
            m['author_avatar_url'] = u.get('avatar_url')
            m['social_telegram'] = u.get('social_telegram')
            m['social_behance'] = u.get('social_behance')
            m['social_dribbble'] = u.get('social_dribbble')

        conn.close()
        return recommended
