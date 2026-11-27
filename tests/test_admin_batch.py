import unittest
import sqlite3
import time
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.database import get_db, init_db
from app.main import app
from app.crypto import create_access_token
from app.services.admin_service import AdminService
from app.routers import admin as admin_router
from app.models import BatchPayoutApproveRequest, BatchMockupStatusRequest


class TestAdminBatchOperations(unittest.TestCase):
    """
    Тестирование массовых операций (Batch Operations) в админ-панели:
    1. Массовое одобрение всех ожидающих выплат (approve-all payouts)
    2. Выборочное массовое одобрение выплат по списку ID (batch-approve payouts)
    3. Массовая модерация мокапов (approve-all и batch-status)
    4. Строгая проверка RBAC verify_admin (403 Forbidden для не-админов)
    """

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)
        cls.created_payout_ids = []
        cls.created_mockup_ids = []

    def tearDown(self):
        conn = get_db()
        cursor = conn.cursor()
        if self.created_payout_ids:
            placeholders = ','.join('?' * len(self.created_payout_ids))
            cursor.execute(f"DELETE FROM payouts WHERE id IN ({placeholders})", self.created_payout_ids)
            self.created_payout_ids = []

        if self.created_mockup_ids:
            placeholders = ','.join('?' * len(self.created_mockup_ids))
            cursor.execute(f"DELETE FROM mockup_gallery WHERE mockup_id IN ({placeholders})", self.created_mockup_ids)
            cursor.execute(f"DELETE FROM mockup_reviews WHERE mockup_id IN ({placeholders})", self.created_mockup_ids)
            cursor.execute(f"DELETE FROM mockups WHERE id IN ({placeholders})", self.created_mockup_ids)
            self.created_mockup_ids = []

        conn.commit()
        conn.close()

    def _create_test_payout(self, author_id: int = 2, amount: float = 1000.0, status: str = "pending") -> int:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO payouts (author_id, amount, payment_details, status) VALUES (?, ?, '4242 0000 0000 4242', ?)",
            (author_id, amount, status)
        )
        pid = cursor.lastrowid
        conn.commit()
        conn.close()
        self.created_payout_ids.append(pid)
        return pid

    def _create_test_mockup(self, title_suffix: str = "Batch", status: str = "hidden") -> int:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO mockups (
            title, slug, description, category_id, category_name, subcategory_name, material_name,
            format, file_size_mb, resolution, layers_type, license, is_free, price, file_path, preview_url,
            author_id, author_name, downloads_count, sales_count, style, angle, status
        ) VALUES (
            ?, ?, 'Описание тестового мокапа',
            1, 'Электроника', 'Телевизоры & Экраны', 'Пластик',
            '.PSD', 30.0, '3000x2000', 'Smart Objects', 'Commercial', 0, 300.0,
            'uploads/test.psd', '/storage/tv wall/preview.jpg',
            2, 'Марк Яцив', 0, 0, 'minimal', 'front', ?
        )
        """, (f"Тест Мокап {title_suffix} {int(time.time()*1000)}", f"test-mockup-{title_suffix.lower()}-{int(time.time()*1000)}", status))
        mid = cursor.lastrowid
        conn.commit()
        conn.close()
        self.created_mockup_ids.append(mid)
        return mid

    def test_01_payouts_approve_all(self):
        """1. Проверка approve-all для выплат: одобряет все ожидающие выплаты одним вызовом"""
        p1 = self._create_test_payout(author_id=2, amount=300.0, status="pending")
        p2 = self._create_test_payout(author_id=2, amount=400.0, status="pending")
        p3 = self._create_test_payout(author_id=2, amount=500.0, status="pending")

        # Вызов сервиса администратором (admin_id=1)
        res = AdminService.approve_all_pending_payouts(admin_id=1)
        self.assertEqual(res["status"], "success")
        self.assertGreaterEqual(res["approved_count"], 3)
        self.assertTrue(set([p1, p2, p3]).issubset(set(res["approved_payout_ids"])))

        # Проверка статусов в БД
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT status FROM payouts WHERE id IN (?, ?, ?)", (p1, p2, p3))
        statuses = [r["status"] for r in cursor.fetchall()]
        conn.close()

        self.assertEqual(statuses, ["completed", "completed", "completed"])

        # Проверка через роутер
        p4 = self._create_test_payout(author_id=2, amount=250.0, status="pending")
        router_res = admin_router.approve_all_payouts(current_admin={"id": 1, "role": "admin"})
        self.assertEqual(router_res["status"], "success")
        self.assertIn(p4, router_res["approved_payout_ids"])

    def test_02_payouts_batch_approve(self):
        """2. Проверка batch-approve для списка выбранных выплат: одобряет только указанные ID"""
        p1 = self._create_test_payout(author_id=2, amount=100.0, status="pending")
        p2 = self._create_test_payout(author_id=2, amount=200.0, status="pending")
        p3 = self._create_test_payout(author_id=2, amount=300.0, status="pending")

        # Одобряем только p1 и p3
        res = AdminService.batch_approve_payouts(admin_id=1, payout_ids=[p1, p3])
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["approved_count"], 2)
        self.assertEqual(sorted(res["approved_payout_ids"]), sorted([p1, p3]))

        # Проверка в БД: p1 и p3 -> completed, p2 -> остался pending
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, status FROM payouts WHERE id IN (?, ?, ?)", (p1, p2, p3))
        status_map = {r["id"]: r["status"] for r in cursor.fetchall()}
        conn.close()

        self.assertEqual(status_map[p1], "completed")
        self.assertEqual(status_map[p3], "completed")
        self.assertEqual(status_map[p2], "pending")

        # Проверка через роутер для p2
        router_res = admin_router.batch_approve_payouts(
            BatchPayoutApproveRequest(payout_ids=[p2]),
            current_admin={"id": 1, "role": "admin"}
        )
        self.assertEqual(router_res["status"], "success")
        self.assertEqual(router_res["approved_payout_ids"], [p2])

    def test_03_mockups_approve_all_and_batch_status(self):
        """3. Проверка approve-all и batch-status для мокапов: массовая публикация и скрытие"""
        m1 = self._create_test_mockup(title_suffix="Batch1", status="hidden")
        m2 = self._create_test_mockup(title_suffix="Batch2", status="draft")

        # 3.1. Массовый перевод m1 в статус 'active' через batch-status
        batch_res = AdminService.batch_update_mockups_status(admin_id=1, mockup_ids=[m1], status="active")
        self.assertEqual(batch_res["status"], "success")
        self.assertEqual(batch_res["updated_count"], 1)

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT status FROM mockups WHERE id = ?", (m1,))
        self.assertEqual(cursor.fetchone()["status"], "active")

        # 3.2. Массовый перевод m1 обратно в 'hidden' через роутер
        router_batch_res = admin_router.batch_update_mockups_status(
            BatchMockupStatusRequest(mockup_ids=[m1], status="hidden"),
            current_admin={"id": 1, "role": "admin"}
        )
        self.assertEqual(router_batch_res["status"], "success")
        cursor.execute("SELECT status FROM mockups WHERE id = ?", (m1,))
        self.assertEqual(cursor.fetchone()["status"], "hidden")

        # 3.3. approve-all для мокапов: переводит все неактивные в 'active'
        approve_all_res = AdminService.approve_all_mockups(admin_id=1)
        self.assertEqual(approve_all_res["status"], "success")
        self.assertGreaterEqual(approve_all_res["activated_count"], 2)

        cursor.execute("SELECT status FROM mockups WHERE id IN (?, ?)", (m1, m2))
        mockup_statuses = [r["status"] for r in cursor.fetchall()]
        conn.close()

        self.assertEqual(mockup_statuses, ["active", "active"])

        # 3.4. Валидация недопустимого статуса
        with self.assertRaises(HTTPException) as ctx:
            AdminService.batch_update_mockups_status(admin_id=1, mockup_ids=[m1], status="invalid_status_xyz")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_04_rbac_verify_admin_protection(self):
        """4. Проверка RBAC: все массовые операции строго блокируются (403 Forbidden) для не-администраторов"""
        non_admin_id = 2  # Автор Марк (role = 'creator')
        buyer_id = 3      # Покупатель Артём (role = 'user')

        for forbidden_id in [non_admin_id, buyer_id]:
            # Выплаты approve-all
            with self.assertRaises(HTTPException) as ctx:
                AdminService.approve_all_pending_payouts(admin_id=forbidden_id)
            self.assertEqual(ctx.exception.status_code, 403)

            # Выплаты batch-approve
            with self.assertRaises(HTTPException) as ctx:
                AdminService.batch_approve_payouts(admin_id=forbidden_id, payout_ids=[1])
            self.assertEqual(ctx.exception.status_code, 403)

            # Мокапы approve-all
            with self.assertRaises(HTTPException) as ctx:
                AdminService.approve_all_mockups(admin_id=forbidden_id)
            self.assertEqual(ctx.exception.status_code, 403)

            # Мокапы batch-status
            with self.assertRaises(HTTPException) as ctx:
                AdminService.batch_update_mockups_status(admin_id=forbidden_id, mockup_ids=[1], status="active")
            self.assertEqual(ctx.exception.status_code, 403)

            # Роутеры по реальному HTTP + JWT (FastAPI Depends(require_admin))
            client = TestClient(app)
            role = "creator" if forbidden_id == 2 else "user"
            email = "author@mockuphub.ru" if forbidden_id == 2 else "designer@example.com"
            headers = {"Authorization": f"Bearer {create_access_token(forbidden_id, role, email)}"}

            self.assertEqual(client.post("/api/admin/payouts/approve-all", headers=headers).status_code, 403)
            self.assertEqual(client.post("/api/admin/payouts/batch-approve", json={"payout_ids": [1]}, headers=headers).status_code, 403)
            self.assertEqual(client.post("/api/admin/mockups/approve-all", headers=headers).status_code, 403)
            self.assertEqual(client.post("/api/admin/mockups/batch-status", json={"mockup_ids": [1], "status": "active"}, headers=headers).status_code, 403)


if __name__ == "__main__":
    unittest.main()
