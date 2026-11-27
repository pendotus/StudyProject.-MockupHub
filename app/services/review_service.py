import html
import sqlite3
from typing import Dict, Any, List, Optional
from fastapi import HTTPException
from app.database import get_db

class ReviewService:

    @staticmethod
    def add_review(
        mockup_id: int,
        user_id: int,
        rating: int,
        comment: str
    ) -> Dict[str, Any]:
        # 1. Rating 1-5 validation
        try:
            rating_val = int(rating)
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Оценка должна быть целым числом от 1 до 5")

        if rating_val < 1 or rating_val > 5:
            raise HTTPException(status_code=400, detail="Оценка должна быть в диапазоне от 1 до 5")

        # 2. HTML escape comment
        if not comment or not comment.strip():
            raise HTTPException(status_code=400, detail="Текст отзыва не может быть пустым")
        clean_comment = html.escape(comment.strip())

        conn = get_db()
        cursor = conn.cursor()

        # Check user existence
        cursor.execute("SELECT id, name, role FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        # Check mockup existence
        cursor.execute("SELECT id, title, author_id, is_free FROM mockups WHERE id = ?", (mockup_id,))
        mockup = cursor.fetchone()
        if not mockup:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")

        # 3. Verified Buyer Check
        cursor.execute("SELECT id FROM user_purchases WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
        purchase_entry = cursor.fetchone()

        is_verified = False
        if purchase_entry:
            is_verified = True
        elif mockup['is_free']:
            # Free mockup downloaded check
            cursor.execute("SELECT id FROM downloads WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
            if cursor.fetchone():
                is_verified = True

        if not is_verified:
            conn.close()
            raise HTTPException(
                status_code=403,
                detail="Оставлять отзывы могут только подтвержденные покупатели (Verified Buyer)"
            )

        # 4. Save review (insert or update)
        cursor.execute("SELECT id FROM mockup_reviews WHERE mockup_id = ? AND user_id = ?", (mockup_id, user_id))
        existing = cursor.fetchone()

        if existing:
            review_id = existing['id']
            cursor.execute("""
            UPDATE mockup_reviews 
            SET rating = ?, comment = ?, created_at = CURRENT_TIMESTAMP 
            WHERE id = ?
            """, (rating_val, clean_comment, review_id))
        else:
            cursor.execute("""
            INSERT INTO mockup_reviews (mockup_id, user_id, user_name, rating, comment)
            VALUES (?, ?, ?, ?, ?)
            """, (mockup_id, user_id, user['name'], rating_val, clean_comment))
            review_id = cursor.lastrowid

        conn.commit()

        cursor.execute("SELECT * FROM mockup_reviews WHERE id = ?", (review_id,))
        saved = dict(cursor.fetchone())
        conn.close()

        return {
            "status": "success",
            "message": "Отзыв успешно опубликован",
            "review": saved
        }

    @staticmethod
    def list_reviews(mockup_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, title FROM mockups WHERE id = ?", (mockup_id,))
        mockup = cursor.fetchone()
        if not mockup:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")

        cursor.execute("""
        SELECT 
            r.id,
            r.mockup_id,
            r.user_id,
            r.user_name,
            r.rating,
            r.comment,
            r.author_reply,
            r.author_reply_at,
            r.created_at,
            u.avatar_url
        FROM mockup_reviews r
        LEFT JOIN users u ON r.user_id = u.id
        WHERE r.mockup_id = ?
        ORDER BY r.created_at DESC, r.id DESC
        """, (mockup_id,))
        rows = cursor.fetchall()
        reviews = [dict(r) for r in rows]

        total_reviews = len(reviews)
        avg_rating = round(sum(r['rating'] for r in reviews) / total_reviews, 1) if total_reviews > 0 else 0.0

        distribution = {i: 0 for i in range(1, 6)}
        for r in reviews:
            distribution[r['rating']] = distribution.get(r['rating'], 0) + 1

        conn.close()

        return {
            "mockup_id": mockup_id,
            "mockup_title": mockup['title'],
            "reviews": reviews,
            "total_reviews": total_reviews,
            "average_rating": avg_rating,
            "rating_distribution": distribution
        }

    @staticmethod
    def add_author_reply(review_id: int, author_id: int, reply: str) -> Dict[str, Any]:
        if not reply or not reply.strip():
            raise HTTPException(status_code=400, detail="Текст ответа автора не может быть пустым")

        clean_reply = html.escape(reply.strip())

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT 
            r.id,
            r.mockup_id,
            m.author_id as mockup_author_id,
            m.title as mockup_title,
            u.role as current_user_role
        FROM mockup_reviews r
        JOIN mockups m ON r.mockup_id = m.id
        LEFT JOIN users u ON u.id = ?
        WHERE r.id = ?
        """, (author_id, review_id))
        row = cursor.fetchone()

        if not row:
            conn.close()
            raise HTTPException(status_code=404, detail="Отзыв не найден")

        # Permission check: author of mockup or admin
        is_mockup_author = (row['mockup_author_id'] == author_id)
        is_admin = (row['current_user_role'] == 'admin')

        if not (is_mockup_author or is_admin):
            conn.close()
            raise HTTPException(
                status_code=403,
                detail="Только автор мокапа или администратор имеет право отвечать на отзывы"
            )

        cursor.execute("""
        UPDATE mockup_reviews 
        SET author_reply = ?, author_reply_at = CURRENT_TIMESTAMP 
        WHERE id = ?
        """, (clean_reply, review_id))
        conn.commit()

        cursor.execute("SELECT * FROM mockup_reviews WHERE id = ?", (review_id,))
        updated = dict(cursor.fetchone())
        conn.close()

        return {
            "status": "success",
            "message": "Ответ автора успешно сохранен",
            "review_id": review_id,
            "author_reply": clean_reply,
            "review": updated
        }
