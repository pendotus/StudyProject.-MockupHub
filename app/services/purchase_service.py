import sqlite3
from typing import List, Dict, Any, Optional
from fastapi import HTTPException
from app.database import get_db
from app.security import sanitize_mockup_public

class PurchaseService:

    @staticmethod
    def record_purchase(
        user_id: int,
        mockup_id: int,
        price_paid: float = 0.0,
        payment_method: str = "balance",
        transaction_id: Optional[int] = None
    ) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        cursor.execute("SELECT id, title, price, is_free FROM mockups WHERE id = ?", (mockup_id,))
        mockup = cursor.fetchone()
        if not mockup:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")

        cursor.execute("""
        INSERT OR REPLACE INTO user_purchases (user_id, mockup_id, price_paid, payment_method, transaction_id)
        VALUES (?, ?, ?, ?, ?)
        """, (user_id, mockup_id, price_paid, payment_method, transaction_id))
        purchase_id = cursor.lastrowid
        conn.commit()

        cursor.execute("SELECT * FROM user_purchases WHERE id = ?", (purchase_id,))
        record = dict(cursor.fetchone())
        conn.close()
        return {
            "status": "success",
            "message": f"Покупка «{mockup['title']}» успешно зарегистрирована",
            "purchase": record
        }

    @staticmethod
    def get_user_purchased_mockups(user_id: int) -> List[Dict[str, Any]]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        cursor.execute("""
        SELECT 
            p.id as purchase_id,
            p.price_paid,
            p.payment_method,
            p.transaction_id,
            p.created_at as purchased_at,
            m.*
        FROM user_purchases p
        JOIN mockups m ON p.mockup_id = m.id
        WHERE p.user_id = ?
        ORDER BY p.created_at DESC, p.id DESC
        """, (user_id,))
        rows = cursor.fetchall()
        result = [dict(r) for r in rows]

        # Attach gallery images
        for item in result:
            sanitize_mockup_public(item)
            cursor.execute("SELECT image_url FROM mockup_gallery WHERE mockup_id = ? ORDER BY display_order ASC", (item['id'],))
            item['gallery'] = [g['image_url'] for g in cursor.fetchall()]

        conn.close()
        return result

    @staticmethod
    def is_mockup_purchased(user_id: int, mockup_id: int) -> bool:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM user_purchases WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
        exists = cursor.fetchone() is not None
        conn.close()
        return exists
