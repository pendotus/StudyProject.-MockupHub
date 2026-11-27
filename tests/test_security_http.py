import hashlib
import time
import unittest
from fastapi.testclient import TestClient

from app.crypto import LEGACY_AUTH_SALT, create_access_token
from app.database import get_db, init_db
from app.main import app


class TestSecurityAndGoogleDriveHTTP(unittest.TestCase):
    """
    Сквозные HTTP-тесты (TestClient) продакшен-безопасности и облачного хранилища Google Диск:
    1. JWT-авторизация, отсутствие утечки password_hash и HttpOnly cookie
    2. PBKDF2-HMAC-SHA256 в БД и автоматический апгрейд устаревших SHA-256 хэшей при входе
    3. Закрытие IDOR на админке, промокодах, отчетах, /api/auth/users и /api/purchases
    4. Сокрытие защищенных Google Drive URL, внутренних путей и email из публичных API
    5. Авторизованный 302-редирект на Google Диск при скачивании и защита от подделки URL
    """

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)
        cls.client = TestClient(app)
        cls.created_user_ids = []
        cls.created_mockup_ids = []

    @classmethod
    def tearDownClass(cls):
        conn = get_db()
        try:
            cursor = conn.cursor()
            for mid in cls.created_mockup_ids:
                cursor.execute("DELETE FROM downloads WHERE mockup_id = ?", (mid,))
                cursor.execute("DELETE FROM user_purchases WHERE mockup_id = ?", (mid,))
                cursor.execute("DELETE FROM cart_items WHERE mockup_id = ?", (mid,))
                cursor.execute("DELETE FROM mockup_reviews WHERE mockup_id = ?", (mid,))
                cursor.execute("DELETE FROM mockup_gallery WHERE mockup_id = ?", (mid,))
                cursor.execute("DELETE FROM transactions WHERE mockup_id = ?", (mid,))
                cursor.execute("DELETE FROM mockups WHERE id = ?", (mid,))
            for uid in cls.created_user_ids:
                cursor.execute("DELETE FROM search_presets WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM cart_items WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM user_purchases WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM downloads WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM payouts WHERE author_id = ?", (uid,))
                cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM users WHERE id = ?", (uid,))
            conn.commit()
        finally:
            conn.close()

    def _register_temp_user(self, prefix: str = "httpsec") -> dict:
        email = f"{prefix}_{time.time_ns()}@test.ru"
        res = self.client.post(
            "/api/auth/register",
            json={"name": "Тест Юзер", "email": email, "password": "StrongPass123!"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.created_user_ids.append(data["id"])
        return data

    def test_01_login_returns_jwt_and_never_exposes_password_hash(self):
        res = self.client.post(
            "/api/auth/login",
            json={"email": "admin@mockuphub.ru", "password": "admin123"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["role"], "admin")
        self.assertNotIn("password_hash", data, "password_hash НИКОГДА не должен возвращаться API")
        self.assertIn("mh_access_token", res.cookies)

    def test_02_pbkdf2_hash_and_legacy_sha256_upgrade(self):
        conn = get_db()
        cursor = conn.cursor()
        adm_hash = cursor.execute("SELECT password_hash FROM users WHERE id = 1").fetchone()["password_hash"]
        self.assertTrue(adm_hash.startswith("pbkdf2$200000$"), "Стартовый админ обязан иметь PBKDF2-хэш")

        legacy_email = f"legacy_{time.time_ns()}@test.ru"
        legacy_pass = "legacyPass99"
        legacy_sha = hashlib.sha256((LEGACY_AUTH_SALT + legacy_pass).encode("utf-8")).hexdigest()
        cursor.execute(
            "INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, ?, 'Legacy User', 'user', 0.0)",
            (legacy_email, legacy_sha),
        )
        uid = cursor.lastrowid
        conn.commit()
        conn.close()
        self.created_user_ids.append(uid)

        login_res = self.client.post(
            "/api/auth/login",
            json={"email": legacy_email, "password": legacy_pass},
        )
        self.assertEqual(login_res.status_code, 200)

        conn = get_db()
        upgraded = conn.execute("SELECT password_hash FROM users WHERE id = ?", (uid,)).fetchone()["password_hash"]
        conn.close()
        self.assertTrue(upgraded.startswith("pbkdf2$200000$"), "При успешном входе старый SHA-256 должен обновляться до PBKDF2")

    def test_03_admin_and_users_list_idor_blocked(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/api/admin/stats?admin_id=1").status_code, 401)
        self.assertEqual(self.client.get("/api/auth/users").status_code, 401)
        self.assertEqual(
            self.client.post("/api/promocodes", json={"code": "FREEALL", "discount_type": "percent", "discount_value": 100}).status_code,
            401,
        )

        buyer = self._register_temp_user("buyer_sec")
        buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
        self.assertEqual(self.client.get("/api/admin/stats?admin_id=1", headers=buyer_headers).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/users", headers=buyer_headers).status_code, 403)
        self.assertEqual(
            self.client.post("/api/promocodes", json={"code": "FREEALL", "discount_type": "percent", "discount_value": 100}, headers=buyer_headers).status_code,
            403,
        )

        admin_token = create_access_token(1, "admin", "admin@mockuphub.ru")
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        ok_res = self.client.get("/api/admin/stats", headers=admin_headers)
        self.assertEqual(ok_res.status_code, 200)
        self.assertGreaterEqual(ok_res.json()["total_mockups"], 20)

    def test_04_reports_and_fake_free_purchase_blocked(self):
        buyer = self._register_temp_user("idor_buyer")
        buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}

        # Buyer tries to steal author #2's CSV sales report
        self.assertEqual(self.client.get("/api/reports/author/2/sales/csv", headers=buyer_headers).status_code, 403)

        # Buyer tries to record a paid mockup (#2, 390 RUB) via /api/purchases without paying
        fake_buy = self.client.post(
            "/api/purchases",
            json={"user_id": buyer["id"], "mockup_id": 2, "price_paid": 0.0},
            headers=buyer_headers,
        )
        self.assertEqual(fake_buy.status_code, 403)

        # Author #2 CAN access their own report
        author_headers = {"Authorization": f"Bearer {create_access_token(2, 'creator', 'author@mockuphub.ru')}"}
        self.assertEqual(self.client.get("/api/reports/author/2/sales/csv", headers=author_headers).status_code, 200)

    def test_05_public_apis_hide_drive_urls_and_emails(self):
        cat_res = self.client.get("/api/catalog").json()
        self.assertGreaterEqual(len(cat_res), 20)
        for item in cat_res:
            self.assertNotIn("external_download_url", item)
            self.assertNotIn("file_path", item)

        card = self.client.get("/api/mockups/2").json()
        self.assertNotIn("external_download_url", card)
        self.assertNotIn("file_path", card)
        self.assertNotIn("email", card["author"])

        pub_author = self.client.get("/api/authors/2").json()
        self.assertNotIn("email", pub_author["author"])
        for m in pub_author["mockups"]:
            self.assertNotIn("external_download_url", m)

    def test_06_download_authorization_and_gdrive_redirect(self):
        self.client.cookies.clear()
        # Unauthenticated spoofing via ?email=... must fail with 401
        spoof = self.client.get("/api/mockups/2/download?email=author@mockuphub.ru", follow_redirects=False)
        self.assertEqual(spoof.status_code, 401)

        buyer = self._register_temp_user("dl_buyer")
        buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}

        # Paid mockup #2 without purchase -> 403
        unpaid = self.client.get("/api/mockups/2/download", headers=buyer_headers, follow_redirects=False)
        self.assertEqual(unpaid.status_code, 403)

        # Free mockup #1 -> 302 redirect straight to Google Drive
        free_dl = self.client.get("/api/mockups/1/download", headers=buyer_headers, follow_redirects=False)
        self.assertEqual(free_dl.status_code, 302)
        self.assertTrue(free_dl.headers["location"].startswith("https://drive.google.com/uc?export=download&id="))

        # Author #2 downloading own paid mockup #2 -> 302 redirect to Google Drive
        author_headers = {"Authorization": f"Bearer {create_access_token(2, 'creator', 'author@mockuphub.ru')}"}
        own_dl = self.client.get("/api/mockups/2/download", headers=author_headers, follow_redirects=False)
        self.assertEqual(own_dl.status_code, 302)
        self.assertEqual(
            own_dl.headers["location"],
            "https://drive.google.com/uc?export=download&id=16wghjd1RnY74DVISBtI6MNkQQb0gad96",
        )

    def test_07_cloud_upload_validation_and_drive_normalization(self):
        author = self._register_temp_user("cloud_uploader")
        headers = {"Authorization": f"Bearer {author['access_token']}"}

        # Reject javascript: XSS scheme
        bad_res = self.client.post(
            "/api/mockups/upload",
            data={
                "title": "Bad URL Test",
                "category_name": "Брендинг",
                "subcategory_name": "Визитки & Карточки",
                "material_name": "Крафт",
                "format_type": ".PSD",
                "external_download_url": "javascript:alert(1)",
            },
            headers=headers,
        )
        self.assertEqual(bad_res.status_code, 400)

        # Normalize Google Drive /file/d/<ID>/view URL -> direct uc?export=download URL
        ok_res = self.client.post(
            "/api/mockups/upload",
            data={
                "title": "Cloud Drive Test Mockup",
                "category_name": "Брендинг",
                "subcategory_name": "Визитки & Карточки",
                "material_name": "Крафт",
                "format_type": ".PSD",
                "is_free": "true",
                "file_size_mb": "77.5",
                "external_download_url": "https://drive.google.com/file/d/1TestDriveFileIdXYZ/view?usp=sharing",
            },
            headers=headers,
        )
        self.assertEqual(ok_res.status_code, 200)
        created = ok_res.json()
        self.created_mockup_ids.append(created["id"])
        self.assertNotIn("external_download_url", created)

        dl_json = self.client.get(f"/api/mockups/{created['id']}/download?redirect=false", headers=headers)
        self.assertEqual(dl_json.status_code, 200)
        self.assertEqual(
            dl_json.json()["download_url"],
            "https://drive.google.com/uc?export=download&id=1TestDriveFileIdXYZ",
        )


if __name__ == "__main__":
    unittest.main()
