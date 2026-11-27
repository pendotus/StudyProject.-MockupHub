import sqlite3
from typing import Dict, Any, List
from fastapi import HTTPException
from app.database import get_db

class AdminService:

    @staticmethod
    def verify_admin(user_id: int):
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT role FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        conn.close()
        if not user or user['role'] != 'admin':
            raise HTTPException(
                status_code=403, 
                detail="Доступ запрещен: требуются права Администратора платформы"
            )

    @staticmethod
    def get_platform_stats(admin_id: int) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()

        # 1. Total GMV & Platform fee revenue
        cursor.execute("SELECT SUM(amount) as gmv, SUM(platform_fee) as fee FROM transactions WHERE status = 'completed'")
        tx_row = cursor.fetchone()
        total_gmv = round(tx_row['gmv'] or 0.0, 2)
        total_platform_revenue = round(tx_row['fee'] or 0.0, 2)

        # 2. Total mockups
        cursor.execute("SELECT COUNT(*) as total, SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) as active FROM mockups")
        m_row = cursor.fetchone()
        total_mockups = m_row['total'] or 0
        active_mockups = m_row['active'] or 0

        # 3. Downloads count
        cursor.execute("SELECT COUNT(*) as dl FROM downloads")
        total_downloads = cursor.fetchone()['dl'] or 0

        # 4. Users breakdown
        cursor.execute("SELECT COUNT(*) as total, SUM(CASE WHEN role = 'admin' THEN 1 ELSE 0 END) as admins, SUM(CASE WHEN role = 'creator' THEN 1 ELSE 0 END) as creators, SUM(CASE WHEN role = 'user' THEN 1 ELSE 0 END) as users FROM users")
        u_row = cursor.fetchone()

        # 5. Admin balance
        cursor.execute("SELECT balance FROM users WHERE id = ?", (admin_id,))
        admin_balance = round(cursor.fetchone()['balance'], 2)

        conn.close()

        return {
            "gmv": total_gmv,
            "platform_revenue": total_platform_revenue,
            "admin_balance": admin_balance,
            "total_mockups": total_mockups,
            "active_mockups": active_mockups,
            "total_downloads": total_downloads,
            "users": {
                "total": u_row['total'] or 0,
                "admins": u_row['admins'] or 0,
                "creators": u_row['creators'] or 0,
                "buyers": u_row['users'] or 0
            }
        }

    @staticmethod
    def get_all_mockups(admin_id: int) -> List[Dict[str, Any]]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT m.*, u.name as author_name, u.email as author_email
        FROM mockups m
        JOIN users u ON m.author_id = u.id
        ORDER BY m.id DESC
        """)
        mockups = [dict(m) for m in cursor.fetchall()]
        conn.close()
        return mockups

    @staticmethod
    def toggle_mockup_status(admin_id: int, mockup_id: int) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT status, title FROM mockups WHERE id = ?", (mockup_id,))
        mockup = cursor.fetchone()
        if not mockup:
            conn.close()
            raise HTTPException(status_code=404, detail="Мокап не найден")

        new_status = 'hidden' if mockup['status'] == 'active' else 'active'
        cursor.execute("UPDATE mockups SET status = ? WHERE id = ?", (new_status, mockup_id))
        conn.commit()
        conn.close()

        return {
            "mockup_id": mockup_id,
            "title": mockup['title'],
            "new_status": new_status,
            "message": f"Статус мокапа изменен на «{new_status}»"
        }

    @staticmethod
    def get_all_payouts(admin_id: int) -> List[Dict[str, Any]]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT p.*, u.name as author_name, u.email as author_email, u.balance as author_balance
        FROM payouts p
        JOIN users u ON p.author_id = u.id
        ORDER BY p.id DESC
        """)
        payouts = [dict(p) for p in cursor.fetchall()]
        conn.close()
        return payouts

    @staticmethod
    def update_payout_status(admin_id: int, payout_id: int, new_status: str) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM payouts WHERE id = ?", (payout_id,))
        payout = cursor.fetchone()
        if not payout:
            conn.close()
            raise HTTPException(status_code=404, detail="Заявка не найдена")

        cursor.execute("UPDATE payouts SET status = ? WHERE id = ?", (new_status, payout_id))
        conn.commit()
        conn.close()

        return {
            "payout_id": payout_id,
            "new_status": new_status,
            "message": f"Статус заявки #{payout_id} изменен на «{new_status}»"
        }

    @staticmethod
    def get_all_transactions(admin_id: int) -> List[Dict[str, Any]]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT t.*, u.name as buyer_name, u.email as buyer_email, m.title as mockup_title, m.author_name
        FROM transactions t
        LEFT JOIN users u ON t.user_id = u.id
        JOIN mockups m ON t.mockup_id = m.id
        ORDER BY t.id DESC LIMIT 50
        """)
        transactions = [dict(t) for t in cursor.fetchall()]
        conn.close()
        return transactions

    @staticmethod
    def approve_all_pending_payouts(admin_id: int) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM payouts WHERE status = 'pending'")
        pending_rows = cursor.fetchall()
        pending_ids = [r['id'] for r in pending_rows]

        if pending_ids:
            placeholders = ','.join('?' * len(pending_ids))
            cursor.execute(f"UPDATE payouts SET status = 'completed' WHERE id IN ({placeholders})", pending_ids)
            conn.commit()

        conn.close()
        return {
            "status": "success",
            "approved_count": len(pending_ids),
            "approved_payout_ids": pending_ids,
            "message": f"Одобрено всех ожидающих выплат: {len(pending_ids)}"
        }

    @staticmethod
    def batch_approve_payouts(admin_id: int, payout_ids: List[int]) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)
        if not payout_ids:
            return {
                "status": "success",
                "approved_count": 0,
                "approved_payout_ids": [],
                "message": "Список выплат пуст"
            }

        conn = get_db()
        cursor = conn.cursor()

        placeholders = ','.join('?' * len(payout_ids))
        cursor.execute(f"UPDATE payouts SET status = 'completed' WHERE id IN ({placeholders})", payout_ids)
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "approved_count": len(payout_ids),
            "approved_payout_ids": payout_ids,
            "message": f"Одобрено выбранных выплат: {len(payout_ids)}"
        }

    @staticmethod
    def approve_all_mockups(admin_id: int) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM mockups WHERE status != 'active'")
        target_ids = [r['id'] for r in cursor.fetchall()]

        cursor.execute("UPDATE mockups SET status = 'active' WHERE status != 'active'")
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "activated_count": len(target_ids),
            "mockup_ids": target_ids,
            "message": f"Все мокапы переведены в статус «active» ({len(target_ids)} обновлено)"
        }

    @staticmethod
    def batch_update_mockups_status(admin_id: int, mockup_ids: List[int], status: str) -> Dict[str, Any]:
        AdminService.verify_admin(admin_id)

        clean_status = (status or "").strip().lower()
        if clean_status not in ("active", "hidden", "draft", "deleted"):
            raise HTTPException(status_code=400, detail="Недопустимый статус мокапа")

        if not mockup_ids:
            return {
                "status": "success",
                "updated_count": 0,
                "mockup_ids": [],
                "new_status": clean_status,
                "message": "Список мокапов пуст"
            }

        conn = get_db()
        cursor = conn.cursor()

        placeholders = ','.join('?' * len(mockup_ids))
        params = [clean_status] + list(mockup_ids)
        cursor.execute(f"UPDATE mockups SET status = ? WHERE id IN ({placeholders})", params)
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "updated_count": len(mockup_ids),
            "mockup_ids": mockup_ids,
            "new_status": clean_status,
            "message": f"Статус {len(mockup_ids)} мокап(ов) изменен на «{clean_status}»"
        }
