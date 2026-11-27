import sqlite3
import html
from typing import Dict, Any, List, Optional
from fastapi import HTTPException
from app.config import COMMISSION_RATE
from app.database import get_db
from app.security import sanitize_mockup_public

class AuthorService:

    @staticmethod
    def get_author_dashboard(author_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name, email, balance, role FROM users WHERE id = ?", (author_id,))
        author = cursor.fetchone()
        if not author:
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        if author['role'] == 'admin':
            cursor.execute("SELECT * FROM mockups WHERE status != 'deleted' ORDER BY id DESC")
        else:
            cursor.execute("SELECT * FROM mockups WHERE author_id = ? AND status != 'deleted' ORDER BY id DESC", (author_id,))
        mockups = [dict(m) for m in cursor.fetchall()]

        total_downloads = sum(m['downloads_count'] for m in mockups)
        total_sales = sum(m['sales_count'] for m in mockups)

        cursor.execute("""
        SELECT t.*, m.title as mockup_title 
        FROM transactions t
        JOIN mockups m ON t.mockup_id = m.id
        WHERE m.author_id = ?
        ORDER BY t.created_at DESC LIMIT 10
        """, (author_id,))
        transactions = [dict(t) for t in cursor.fetchall()]

        cursor.execute("""
        SELECT * FROM payouts WHERE author_id = ? ORDER BY created_at DESC LIMIT 5
        """, (author_id,))
        payouts = [dict(p) for p in cursor.fetchall()]

        cursor.execute("""
        SELECT * FROM wallet_ledger WHERE user_id = ? ORDER BY created_at DESC LIMIT 10
        """, (author_id,))
        ledger = [dict(l) for l in cursor.fetchall()]

        conn.close()

        return {
            "author": dict(author),
            "stats": {
                "balance": author['balance'],
                "mockups_count": len(mockups),
                "total_downloads": total_downloads,
                "total_sales": total_sales,
                "commission_percent": int(COMMISSION_RATE * 100)
            },
            "mockups": mockups,
            "transactions": transactions,
            "payouts": payouts,
            "ledger": ledger
        }

    @staticmethod
    def get_public_author_profile(author_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT id, name, avatar_url, role, created_at,
               social_telegram, social_behance, social_dribbble,
               banner_url, bio, featured_mockup_ids
        FROM users WHERE id = ?
        """, (author_id,))
        author = cursor.fetchone()
        if not author:
            conn.close()
            raise HTTPException(status_code=404, detail="Автор не найден")

        # Active mockups of author
        cursor.execute("""
        SELECT * FROM mockups 
        WHERE author_id = ? AND status = 'active'
        ORDER BY id DESC
        """, (author_id,))
        mockups = [dict(m) for m in cursor.fetchall()]

        # Author's average rating across all their mockups
        cursor.execute("""
        SELECT AVG(r.rating) as avg_rating, COUNT(r.id) as reviews_count
        FROM mockup_reviews r
        JOIN mockups m ON r.mockup_id = m.id
        WHERE m.author_id = ?
        """, (author_id,))
        rev_stat = cursor.fetchone()
        avg_rating = round(rev_stat['avg_rating'], 1) if rev_stat and rev_stat['avg_rating'] else 0.0
        total_reviews = rev_stat['reviews_count'] if rev_stat else 0

        total_downloads = sum(m.get('downloads_count', 0) for m in mockups)
        total_sales = sum(m.get('sales_count', 0) for m in mockups)

        # Attach gallery and ratings to each mockup
        for m in mockups:
            sanitize_mockup_public(m)
            cursor.execute("SELECT image_url FROM mockup_gallery WHERE mockup_id = ? ORDER BY display_order ASC", (m['id'],))
            g_rows = cursor.fetchall()
            m['gallery'] = [g['image_url'] for g in g_rows] if g_rows else ([m['preview_url']] if m.get('preview_url') else [])
            cursor.execute("SELECT AVG(rating) as avg_r, COUNT(*) as cnt FROM mockup_reviews WHERE mockup_id = ?", (m['id'],))
            mr = cursor.fetchone()
            m['average_rating'] = round(mr['avg_r'], 1) if mr and mr['avg_r'] else 0.0
            m['reviews_count'] = mr['cnt'] if mr else 0

        conn.close()

        author_data = dict(author)
        author_data['rating'] = avg_rating
        author_data['reviews_count'] = total_reviews

        return {
            "author": author_data,
            "author_id": author['id'],
            "author_name": author['name'],
            "author_username": author['name'],
            "author_avatar_url": author['avatar_url'],
            "author_rating": avg_rating,
            "total_reviews": total_reviews,
            "mockups_count": len(mockups),
            "total_downloads": total_downloads,
            "total_sales": total_sales,
            "social_telegram": author['social_telegram'],
            "social_behance": author['social_behance'],
            "social_dribbble": author['social_dribbble'],
            "socials": {
                "telegram": author['social_telegram'],
                "behance": author['social_behance'],
                "dribbble": author['social_dribbble']
            },
            "mockups": mockups
        }

    @staticmethod
    def buy_mockup(
        mockup_id: int, 
        buyer_id: Optional[int] = None, 
        buyer_email: Optional[str] = None,
        payment_method: str = "card",
        card_last4: str = "4242"
    ) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        try:
            # BEGIN EXCLUSIVE/IMMEDIATE TRANSACTION
            cursor.execute("BEGIN IMMEDIATE")

            cursor.execute("SELECT * FROM mockups WHERE id = ?", (mockup_id,))
            mockup = cursor.fetchone()
            if not mockup:
                raise HTTPException(status_code=404, detail="Мокап не найден")

            price = mockup['price']
            if price <= 0:
                conn.commit()
                conn.close()
                return {"status": "free", "message": "Мокап бесплатный, оплата не требуется", "new_balance": None}

            platform_fee = round(price * COMMISSION_RATE, 2)
            author_net = round(price - platform_fee, 2)

            # 1. Process Buyer Balance Debit (if paying via balance)
            new_buyer_balance = None
            if buyer_id and payment_method == "balance":
                cursor.execute("SELECT balance, name FROM users WHERE id = ?", (buyer_id,))
                buyer = cursor.fetchone()
                if not buyer:
                    raise HTTPException(status_code=404, detail="Покупатель не найден")
                if buyer['balance'] < price:
                    raise HTTPException(status_code=400, detail=f"Недостаточно средств. Баланс: {buyer['balance']} ₽, требуется: {price} ₽")

                new_buyer_balance = round(buyer['balance'] - price, 2)
                cursor.execute("UPDATE users SET balance = ? WHERE id = ?", (new_buyer_balance, buyer_id))

                # Double-entry ledger for buyer
                cursor.execute("""
                INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
                VALUES (?, ?, ?, 'purchase', ?, ?)
                """, (buyer_id, -price, new_buyer_balance, mockup_id, f"Покупка мокапа «{mockup['title']}» со счета"))

            # 2. Record Transaction
            cursor.execute("""
            INSERT INTO transactions (user_id, mockup_id, amount, platform_fee, author_amount, payment_method, status)
            VALUES (?, ?, ?, ?, ?, ?, 'completed')
            """, (buyer_id or 1, mockup_id, price, platform_fee, author_net, f"{payment_method} (*{card_last4})"))
            tx_id = cursor.lastrowid

            # Record verified purchase for buyer
            cursor.execute("""
            INSERT OR REPLACE INTO user_purchases (user_id, mockup_id, price_paid, payment_method, transaction_id)
            VALUES (?, ?, ?, ?, ?)
            """, (buyer_id or 1, mockup_id, price, payment_method, tx_id))

            # 3. Update Mockup Statistics
            cursor.execute("""
            UPDATE mockups 
            SET sales_count = sales_count + 1, downloads_count = downloads_count + 1 
            WHERE id = ?
            """, (mockup_id,))

            # 4. Credit Author Balance
            cursor.execute("SELECT balance FROM users WHERE id = ?", (mockup['author_id'],))
            author_curr = cursor.fetchone()
            author_new_balance = round(author_curr['balance'] + author_net, 2)

            cursor.execute("UPDATE users SET balance = ? WHERE id = ?", (author_new_balance, mockup['author_id']))

            # Double-entry ledger for author
            cursor.execute("""
            INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
            VALUES (?, ?, ?, 'sale_revenue', ?, ?)
            """, (mockup['author_id'], author_net, author_new_balance, tx_id, f"Выручка от продажи «{mockup['title']}» (80%)"))

            # Double-entry ledger for platform revenue (Admin account id=1)
            cursor.execute("SELECT balance FROM users WHERE id = 1")
            admin_curr = cursor.fetchone()
            if admin_curr:
                admin_new_balance = round(admin_curr['balance'] + platform_fee, 2)
                cursor.execute("UPDATE users SET balance = ? WHERE id = 1", (admin_new_balance,))
                cursor.execute("""
                INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
                VALUES (1, ?, ?, 'platform_fee', ?, ?)
                """, (platform_fee, admin_new_balance, tx_id, f"Комиссия платформы (20%) с мокапа «{mockup['title']}»"))

            conn.commit()

            receipt_email = buyer_email or "ваш email"
            return {
                "status": "success",
                "message": f"Оплата {price} ₽ прошла успешно! Ссылка отправлена на {receipt_email}.",
                "price": price,
                "platform_fee": platform_fee,
                "author_credited": author_net,
                "author_new_balance": author_new_balance,
                "buyer_new_balance": new_buyer_balance
            }

        except Exception as e:
            conn.rollback()
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(status_code=500, detail=f"Ошибка транзакции: {str(e)}")
        finally:
            conn.close()

    @staticmethod
    def request_payout(author_id: int, amount: float, payment_details: str) -> Dict[str, Any]:
        if amount <= 0:
            raise HTTPException(status_code=400, detail="Сумма вывода должна быть строго положительной (> 0 ₽)")

        clean_details = html.escape(payment_details.strip())
        if not clean_details:
            raise HTTPException(status_code=400, detail="Реквизиты вывода не могут быть пустыми")

        conn = get_db()
        cursor = conn.cursor()

        try:
            cursor.execute("BEGIN IMMEDIATE")

            cursor.execute("SELECT balance, name FROM users WHERE id = ?", (author_id,))
            user = cursor.fetchone()
            if not user:
                raise HTTPException(status_code=404, detail="Пользователь не найден")

            if user['balance'] < amount:
                raise HTTPException(status_code=400, detail=f"Недостаточно средств. Доступно: {user['balance']} ₽")

            new_balance = round(user['balance'] - amount, 2)
            cursor.execute("UPDATE users SET balance = ? WHERE id = ?", (new_balance, author_id))

            cursor.execute("""
            INSERT INTO payouts (author_id, amount, payment_details, status)
            VALUES (?, ?, ?, 'pending')
            """, (author_id, amount, clean_details))
            payout_id = cursor.lastrowid

            # Record Ledger entry
            cursor.execute("""
            INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
            VALUES (?, ?, ?, 'payout', ?, ?)
            """, (author_id, -amount, new_balance, payout_id, f"Заявка на вывод средств #{payout_id} ({clean_details})"))

            conn.commit()

            return {
                "payout_id": payout_id,
                "status": "pending",
                "amount": amount,
                "new_balance": new_balance,
                "message": f"Заявка на вывод {amount} ₽ принята. Новый баланс: {new_balance} ₽"
            }

        except Exception as e:
            conn.rollback()
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(status_code=500, detail=f"Ошибка обработки выплаты: {str(e)}")
        finally:
            conn.close()

    @staticmethod
    def get_ledger_audit() -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT l.*, u.name as user_name, u.email as user_email
        FROM wallet_ledger l
        JOIN users u ON l.user_id = u.id
        ORDER BY l.id DESC LIMIT 50
        """)
        entries = [dict(r) for r in cursor.fetchall()]

        # Verification: check sum of ledger vs user balances
        cursor.execute("SELECT id, name, email, balance FROM users")
        users = [dict(u) for u in cursor.fetchall()]

        discrepancies = []
        for u in users:
            cursor.execute("SELECT SUM(amount) as total FROM wallet_ledger WHERE user_id = ?", (u['id'],))
            calc_sum = round(cursor.fetchone()['total'] or 0.0, 2)
            stored_bal = round(u['balance'], 2)
            if abs(calc_sum - stored_bal) > 0.01:
                discrepancies.append({
                    "user_id": u['id'],
                    "name": u['name'],
                    "stored_balance": stored_bal,
                    "ledger_sum": calc_sum,
                    "diff": round(stored_bal - calc_sum, 2)
                })

        conn.close()

        return {
            "total_entries": len(entries),
            "is_valid": len(discrepancies) == 0,
            "discrepancies": discrepancies,
            "entries": entries,
            "users": users
        }

    @staticmethod
    def delete_mockup(mockup_id: int, user_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT role FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        cursor.execute("SELECT id, title, author_id FROM mockups WHERE id = ?", (mockup_id,))
        mockup = cursor.fetchone()
        if not mockup:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")

        if user['role'] != 'admin' and mockup['author_id'] != user_id:
            conn.close()
            raise HTTPException(status_code=403, detail="У вас нет прав на удаление этого мокапа")

        cursor.execute("SELECT COUNT(*) FROM transactions WHERE mockup_id = ?", (mockup_id,))
        tx_count = cursor.fetchone()[0]

        if tx_count > 0:
            cursor.execute("UPDATE mockups SET status = 'deleted' WHERE id = ?", (mockup_id,))
        else:
            cursor.execute("DELETE FROM downloads WHERE mockup_id = ?", (mockup_id,))
            cursor.execute("DELETE FROM mockups WHERE id = ?", (mockup_id,))

        conn.commit()
        conn.close()

        return {
            "status": "success",
            "mockup_id": mockup_id,
            "title": mockup['title'],
            "message": f"Мокап «{mockup['title']}» успешно удален из витрины"
        }
