import sqlite3
from typing import Dict, Any, List, Optional
from fastapi import HTTPException
from app.config import COMMISSION_RATE
from app.database import get_db

class CartService:

    @staticmethod
    def get_cart(user_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name, balance FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        cursor.execute("""
        SELECT 
            c.id as cart_item_id,
            c.created_at as added_at,
            m.id as mockup_id,
            m.id,
            m.title,
            m.slug,
            m.description,
            m.price,
            m.is_free,
            m.preview_url,
            m.format,
            m.resolution,
            m.category_name,
            m.subcategory_name,
            m.material_name,
            m.style,
            m.angle,
            m.author_id,
            m.author_name
        FROM cart_items c
        JOIN mockups m ON c.mockup_id = m.id
        WHERE c.user_id = ?
        ORDER BY c.created_at DESC, c.id DESC
        """, (user_id,))
        rows = cursor.fetchall()
        items = [dict(r) for r in rows]

        total_price = sum(item['price'] for item in items if not item['is_free'])
        total_price = round(total_price, 2)

        user_balance = round(user['balance'], 2)
        conn.close()

        return {
            "items": items,
            "total_items": len(items),
            "total_price": total_price,
            "user_balance": user_balance,
            "can_checkout": user_balance >= total_price
        }

    @staticmethod
    def add_to_cart(user_id: int, mockup_id: int) -> Dict[str, Any]:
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

        # Check if user already purchased this mockup
        cursor.execute("SELECT id FROM user_purchases WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
        if cursor.fetchone():
            conn.close()
            return {
                "status": "already_owned",
                "message": f"Вы уже приобрели мокап «{mockup['title']}»",
                "mockup_id": mockup_id
            }

        # Check if already in cart
        cursor.execute("SELECT id FROM cart_items WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
        if cursor.fetchone():
            conn.close()
            return {
                "status": "already_in_cart",
                "message": f"Мокап «{mockup['title']}» уже добавлен в корзину",
                "mockup_id": mockup_id
            }

        cursor.execute("INSERT INTO cart_items (user_id, mockup_id) VALUES (?, ?)", (user_id, mockup_id))
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "message": f"Мокап «{mockup['title']}» добавлен в корзину",
            "mockup_id": mockup_id
        }

    @staticmethod
    def remove_from_cart(user_id: int, mockup_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM cart_items WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
        item = cursor.fetchone()
        if not item:
            conn.close()
            return {
                "status": "not_found",
                "message": "Мокап отсутствует в корзине",
                "mockup_id": mockup_id
            }

        cursor.execute("DELETE FROM cart_items WHERE user_id = ? AND mockup_id = ?", (user_id, mockup_id))
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "message": "Мокап удален из корзины",
            "mockup_id": mockup_id
        }

    @staticmethod
    def clear_cart(user_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        return {
            "status": "success",
            "message": "Корзина успешно очищена"
        }

    @staticmethod
    def checkout(
        user_id: int,
        payment_method: str = "balance",
        card_last4: str = "4242",
        promo_code: Optional[str] = None
    ) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        try:
            # BEGIN EXCLUSIVE/IMMEDIATE TRANSACTION
            cursor.execute("BEGIN IMMEDIATE")

            cursor.execute("SELECT id, name, email, balance FROM users WHERE id = ?", (user_id,))
            buyer = cursor.fetchone()
            if not buyer:
                raise HTTPException(status_code=404, detail="Покупатель не найден")

            cursor.execute("""
            SELECT c.id as cart_item_id, m.id as mockup_id, m.title, m.price, m.is_free, m.author_id, m.author_name
            FROM cart_items c
            JOIN mockups m ON c.mockup_id = m.id
            WHERE c.user_id = ?
            """, (user_id,))
            items = [dict(r) for r in cursor.fetchall()]

            if not items:
                raise HTTPException(status_code=400, detail="Корзина пуста")

            original_payable = sum(item['price'] for item in items if not item['is_free'])
            original_payable = round(original_payable, 2)
            total_payable = original_payable
            discount_applied = 0.0
            applied_code = None

            # Apply promocode if provided
            if promo_code and promo_code.strip():
                from app.services.promocode_service import PromocodeService
                promo_res = PromocodeService.validate_and_apply(
                    code=promo_code,
                    user_id=user_id,
                    cart_total=original_payable,
                    record_redemption=True,
                    external_conn=conn
                )
                discount_applied = promo_res['discount_applied']
                total_payable = promo_res['final_total']
                applied_code = promo_res['code']

            # 1. Process Buyer Balance Debit (if paying via balance)
            new_buyer_balance = None
            if payment_method == "balance" and total_payable > 0:
                if buyer['balance'] < total_payable:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Недостаточно средств. Баланс: {buyer['balance']} ₽, требуется: {total_payable} ₽"
                    )

                new_buyer_balance = round(buyer['balance'] - total_payable, 2)
                cursor.execute("UPDATE users SET balance = ? WHERE id = ?", (new_buyer_balance, user_id))

                desc = f"Оплата заказа из корзины ({len(items)} мокап(ов)) со счета"
                if discount_applied > 0:
                    desc += f" (скидка {discount_applied} ₽ по промокоду «{applied_code}»)"

                # Double-entry ledger entry for buyer checkout
                cursor.execute("""
                INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
                VALUES (?, ?, ?, 'purchase', NULL, ?)
                """, (user_id, -total_payable, new_buyer_balance, desc))

            elif payment_method != "balance":
                # External card payment simulation
                new_buyer_balance = buyer['balance']
            else:
                # 100% discount, zero balance spent
                new_buyer_balance = buyer['balance']

            purchased_ids = []
            effective_ratio = (total_payable / original_payable) if original_payable > 0 else 0.0

            # 2. Process each purchased item
            for item in items:
                mockup_id = item['mockup_id']
                mockup_title = item['title']
                price = round(item['price'] * effective_ratio, 2) if not item['is_free'] else 0.0
                platform_fee = round(price * COMMISSION_RATE, 2) if price > 0 else 0.0
                author_net = round(price - platform_fee, 2) if price > 0 else 0.0

                # Record transaction
                cursor.execute("""
                INSERT INTO transactions (user_id, mockup_id, amount, platform_fee, author_amount, payment_method, status)
                VALUES (?, ?, ?, ?, ?, ?, 'completed')
                """, (user_id, mockup_id, price, platform_fee, author_net, f"{payment_method} (*{card_last4})"))
                tx_id = cursor.lastrowid

                # Record user purchase
                cursor.execute("""
                INSERT OR REPLACE INTO user_purchases (user_id, mockup_id, price_paid, payment_method, transaction_id)
                VALUES (?, ?, ?, ?, ?)
                """, (user_id, mockup_id, price, payment_method, tx_id))

                # Update mockup statistics
                cursor.execute("""
                UPDATE mockups 
                SET sales_count = sales_count + 1, downloads_count = downloads_count + 1 
                WHERE id = ?
                """, (mockup_id,))

                # Credit author
                if author_net > 0:
                    cursor.execute("SELECT balance FROM users WHERE id = ?", (item['author_id'],))
                    author_row = cursor.fetchone()
                    if author_row:
                        author_new_balance = round(author_row['balance'] + author_net, 2)
                        cursor.execute("UPDATE users SET balance = ? WHERE id = ?", (author_new_balance, item['author_id']))
                        cursor.execute("""
                        INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
                        VALUES (?, ?, ?, 'sale_revenue', ?, ?)
                        """, (item['author_id'], author_net, author_new_balance, tx_id, f"Выручка от продажи «{mockup_title}» через корзину (80%)"))

                # Credit platform admin (id=1)
                if platform_fee > 0:
                    cursor.execute("SELECT balance FROM users WHERE id = 1")
                    admin_row = cursor.fetchone()
                    if admin_row:
                        admin_new_balance = round(admin_row['balance'] + platform_fee, 2)
                        cursor.execute("UPDATE users SET balance = ? WHERE id = 1", (admin_new_balance,))
                        cursor.execute("""
                        INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
                        VALUES (1, ?, ?, 'platform_fee', ?, ?)
                        """, (platform_fee, admin_new_balance, tx_id, f"Комиссия платформы (20%) с «{mockup_title}» через корзину"))

                purchased_ids.append(mockup_id)

            # 3. Clear cart
            cursor.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))

            conn.commit()

            msg = f"Оплата заказа на сумму {total_payable} ₽ успешно завершена!"
            if discount_applied > 0:
                msg += f" (Скидка по промокоду {applied_code}: {discount_applied} ₽)"

            return {
                "status": "success",
                "message": msg,
                "original_total": original_payable,
                "discount_applied": discount_applied,
                "total_paid": total_payable,
                "promo_code": applied_code,
                "items_count": len(items),
                "purchased_mockup_ids": purchased_ids,
                "buyer_new_balance": new_buyer_balance
            }

        except Exception as e:
            conn.rollback()
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(status_code=500, detail=f"Ошибка оформления заказа: {str(e)}")
        finally:
            conn.close()
