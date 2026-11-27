import sqlite3
from typing import Dict, Any, List, Optional
from fastapi import HTTPException
from app.database import get_db

class PromocodeService:

    @staticmethod
    def validate_and_apply(
        code: str,
        user_id: int,
        cart_total: float,
        record_redemption: bool = False,
        external_conn: Optional[sqlite3.Connection] = None
    ) -> Dict[str, Any]:
        if not code or not code.strip():
            raise HTTPException(status_code=400, detail="Код промокода не может быть пустым")

        clean_code = code.strip().upper()
        cart_sum = round(float(cart_total), 2)

        conn = external_conn if external_conn else get_db()
        cursor = conn.cursor()

        try:
            cursor.execute("""
            SELECT id, code, discount_type, discount_value, max_uses, current_uses, is_active
            FROM promocodes
            WHERE UPPER(code) = ?
            """, (clean_code,))
            promo = cursor.fetchone()

            if not promo or not promo['is_active']:
                raise HTTPException(status_code=404, detail=f"Промокод «{clean_code}» не найден или неактивен")

            if promo['current_uses'] >= promo['max_uses']:
                raise HTTPException(status_code=400, detail=f"Лимит активаций промокода «{clean_code}» исчерпан")

            # Check if user already used this promocode
            cursor.execute("""
            SELECT id FROM promocode_redemptions
            WHERE promo_id = ? AND user_id = ?
            """, (promo['id'], user_id))
            if cursor.fetchone():
                raise HTTPException(status_code=400, detail=f"Вы уже использовали промокод «{clean_code}»")

            # Calculate discount
            disc_type = promo['discount_type']
            disc_val = float(promo['discount_value'])

            if disc_type == 'percent':
                discount_applied = round(cart_sum * (disc_val / 100.0), 2)
            elif disc_type == 'fixed':
                discount_applied = round(min(disc_val, cart_sum), 2)
            else:
                discount_applied = 0.0

            final_total = max(0.0, round(cart_sum - discount_applied, 2))

            if record_redemption:
                cursor.execute("""
                INSERT INTO promocode_redemptions (promo_id, user_id, discount_applied)
                VALUES (?, ?, ?)
                """, (promo['id'], user_id, discount_applied))

                cursor.execute("""
                UPDATE promocodes SET current_uses = current_uses + 1 WHERE id = ?
                """, (promo['id'],))

                if not external_conn:
                    conn.commit()

            return {
                "status": "valid",
                "promo_id": promo['id'],
                "code": promo['code'],
                "discount_type": disc_type,
                "discount_value": disc_val,
                "discount_applied": discount_applied,
                "original_total": cart_sum,
                "final_total": final_total,
                "message": f"Промокод «{promo['code']}» успешно применен! Скидка: {discount_applied} ₽"
            }

        finally:
            if not external_conn:
                conn.close()

    @staticmethod
    def list_active_promocodes() -> List[Dict[str, Any]]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT id, code, discount_type, discount_value, max_uses, current_uses, is_active, created_at
        FROM promocodes
        WHERE is_active = 1
        ORDER BY id ASC
        """)
        promos = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return promos

    @staticmethod
    def create_promocode(
        code: str,
        discount_type: str,
        discount_value: float,
        max_uses: int = 1000
    ) -> Dict[str, Any]:
        clean_code = code.strip().upper()
        clean_type = discount_type.strip().lower()

        if clean_type not in ('percent', 'fixed'):
            raise HTTPException(status_code=400, detail="Недопустимый тип скидки: ожидается 'percent' или 'fixed'")
        if discount_value <= 0:
            raise HTTPException(status_code=400, detail="Размер скидки должен быть положительным числом")

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute("""
            INSERT INTO promocodes (code, discount_type, discount_value, max_uses, current_uses, is_active)
            VALUES (?, ?, ?, ?, 0, 1)
            """, (clean_code, clean_type, discount_value, max_uses))
            promo_id = cursor.lastrowid
            conn.commit()
            cursor.execute("SELECT * FROM promocodes WHERE id = ?", (promo_id,))
            created = dict(cursor.fetchone())
            return created
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=400, detail=f"Промокод «{clean_code}» уже существует")
        finally:
            conn.close()
