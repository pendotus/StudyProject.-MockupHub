import unittest
import sqlite3
import html
import time
from fastapi import HTTPException
from app.database import get_db, init_db
from app.services.cart_service import CartService
from app.services.review_service import ReviewService
from app.services.purchase_service import PurchaseService
from app.services.catalog_service import CatalogService
from app.services.author_service import AuthorService
from app.services.auth_service import AuthService
from app.services.mockup_service import MockupService
from app.services.admin_service import AdminService

class TestSprint2Backend(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)

    @classmethod
    def tearDownClass(cls):
        # Clean up any test users created during Sprint 2 tests
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email LIKE '%_sprint2_%'")
        test_user_ids = [r['id'] for r in cursor.fetchall()]
        if test_user_ids:
            for uid in test_user_ids:
                cursor.execute("DELETE FROM cart_items WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM mockup_reviews WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM user_purchases WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM downloads WHERE user_id = ?", (uid,))
                cursor.execute("DELETE FROM users WHERE id = ?", (uid,))
            conn.commit()
        conn.close()

    def _create_test_user(self, email_suffix: str, initial_balance: float = 0.0) -> int:
        conn = get_db()
        cursor = conn.cursor()
        email = f"user_{int(time.time()*1000)}_{email_suffix}_sprint2_@mockuphub.ru"
        cursor.execute(
            "INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, 'pwd', 'Тестер Спринт2', 'user', ?)",
            (email, initial_balance)
        )
        user_id = cursor.lastrowid
        if initial_balance > 0:
            cursor.execute(
                "INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, ?, ?, 'initial_deposit', 'Депозит')",
                (user_id, initial_balance, initial_balance)
            )
        conn.commit()
        conn.close()
        return user_id

    def test_01_db_schema_sprint2_tables_and_columns(self):
        """Проверка существования новых таблиц и колонок Sprint 2"""
        conn = get_db()
        cursor = conn.cursor()

        # Check required tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cursor.fetchall()]
        for req_table in ['cart_items', 'user_purchases', 'mockup_reviews', 'mockup_gallery']:
            self.assertIn(req_table, tables, f"Таблица {req_table} обязана существовать в базе данных")

        # Check columns in mockups
        cursor.execute("PRAGMA table_info(mockups)")
        mockup_cols = [r[1] for r in cursor.fetchall()]
        self.assertIn('style', mockup_cols, "Колонка style обязана присутствовать в mockups")
        self.assertIn('angle', mockup_cols, "Колонка angle обязана присутствовать в mockups")
        self.assertIn('status', mockup_cols, "Колонка status обязана присутствовать в mockups")

        # Check columns in users
        cursor.execute("PRAGMA table_info(users)")
        user_cols = [r[1] for r in cursor.fetchall()]
        self.assertIn('social_telegram', user_cols, "Колонка social_telegram обязана присутствовать в users")
        self.assertIn('social_behance', user_cols, "Колонка social_behance обязана присутствовать в users")
        self.assertIn('social_dribbble', user_cols, "Колонка social_dribbble обязана присутствовать в users")
        conn.close()

    def test_02_catalog_sorting_and_filtering(self):
        """Проверка сортировки (popular, newest, price_asc, price_desc) и фильтрации (style, angle)"""
        # 1. Filter by style: retro
        retro_items = CatalogService.list_catalog(style="retro")
        self.assertTrue(len(retro_items) > 0, "Каталог должен возвращать элементы стиля 'retro'")
        for item in retro_items:
            self.assertEqual(item['style'].lower(), 'retro')

        # 2. Filter by angle: front
        front_items = CatalogService.list_catalog(angle="front")
        self.assertTrue(len(front_items) > 0, "Каталог должен возвращать элементы ракурса 'front'")
        for item in front_items:
            self.assertEqual(item['angle'].lower(), 'front')

        # 3. Sort by price_asc
        asc_items = CatalogService.list_catalog(sort="price_asc")
        prices = [item['price'] for item in asc_items]
        self.assertEqual(prices, sorted(prices), "Сортировка price_asc должна идти по возрастанию цены")

        # 4. Sort by price_desc
        desc_items = CatalogService.list_catalog(sort="price_desc")
        prices_desc = [item['price'] for item in desc_items]
        self.assertEqual(prices_desc, sorted(prices_desc, reverse=True), "Сортировка price_desc должна идти по убыванию цены")

        # 5. Filter options endpoint
        opts = CatalogService.get_filter_options()
        self.assertIn("styles", opts)
        self.assertIn("angles", opts)
        self.assertIn("sort_options", opts)

    def test_03_cart_workflow_and_atomic_checkout(self):
        """Проверка корзины: добавление, удаление, расчет баланса и атомарный чекаут со списанием и леджером"""
        buyer_id = self._create_test_user("cart", initial_balance=2000.0)

        # Mockups: 2 (price 390.0) and 4 (price 590.0) -> total 980.0 ₽
        CartService.clear_cart(user_id=buyer_id)
        CartService.add_to_cart(user_id=buyer_id, mockup_id=2)
        CartService.add_to_cart(user_id=buyer_id, mockup_id=4)

        cart = CartService.get_cart(user_id=buyer_id)
        self.assertEqual(cart['total_items'], 2)
        self.assertEqual(cart['total_price'], 980.0)
        self.assertTrue(cart['can_checkout'])

        # Checkout via balance
        checkout_res = CartService.checkout(user_id=buyer_id, payment_method="balance")
        self.assertEqual(checkout_res['status'], "success")
        self.assertEqual(checkout_res['total_paid'], 980.0)
        self.assertEqual(checkout_res['items_count'], 2)

        # Verify buyer balance is 2000.0 - 980.0 = 1020.0 ₽
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = ?", (buyer_id,))
        curr_bal = cursor.fetchone()['balance']
        self.assertEqual(curr_bal, 1020.0, "Баланс покупателя обязан уменьшиться ровно на сумму заказа")

        # Verify user_purchases contains both items
        cursor.execute("SELECT mockup_id FROM user_purchases WHERE user_id = ?", (buyer_id,))
        purchased_mids = [r['mockup_id'] for r in cursor.fetchall()]
        self.assertIn(2, purchased_mids)
        self.assertIn(4, purchased_mids)

        # Verify cart is empty after checkout
        cursor.execute("SELECT count(*) FROM cart_items WHERE user_id = ?", (buyer_id,))
        self.assertEqual(cursor.fetchone()[0], 0, "После чекаута корзина должна быть очищена")
        conn.close()

        # Verify ledger audit mathematical consistency
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], f"Леджер должен оставаться строго сбалансированным: {audit['discrepancies']}")

    def test_04_cart_insufficient_funds(self):
        """Проверка чекаута при нехватке баланса (Insufficient Funds)"""
        poor_id = self._create_test_user("poor", initial_balance=50.0)

        CartService.clear_cart(user_id=poor_id)
        CartService.add_to_cart(user_id=poor_id, mockup_id=2) # price 390.0

        with self.assertRaises(HTTPException) as ctx:
            CartService.checkout(user_id=poor_id, payment_method="balance")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Недостаточно средств", ctx.exception.detail)

    def test_05_review_verified_buyer_check(self):
        """Проверка отзывов: проверка Verified Buyer (отклонение отзыва от непокупателя)"""
        unverified_id = self._create_test_user("unverified", initial_balance=0.0)

        # Attempt to leave review for paid mockup 3 without purchasing
        with self.assertRaises(HTTPException) as ctx:
            ReviewService.add_review(
                mockup_id=3,
                user_id=unverified_id,
                rating=5,
                comment="Отличный мокап, но я его не покупал"
            )
        self.assertEqual(ctx.exception.status_code, 403, "Непокупатель должен получить 403 Forbidden")

    def test_06_review_validation_and_xss_sanitization(self):
        """Проверка отзывов: валидация рейтинга (1-5), защита от Stored XSS и ответ автора"""
        rev_user_id = self._create_test_user("rev", initial_balance=0.0)

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO user_purchases (user_id, mockup_id, price_paid, payment_method) VALUES (?, 1, 0.0, 'free')", (rev_user_id,))
        conn.commit()
        conn.close()

        # 1. Rating validation: rejecting 0 and 6
        with self.assertRaises(HTTPException) as ctx0:
            ReviewService.add_review(mockup_id=1, user_id=rev_user_id, rating=0, comment="Плохо")
        self.assertEqual(ctx0.exception.status_code, 400)

        with self.assertRaises(HTTPException) as ctx6:
            ReviewService.add_review(mockup_id=1, user_id=rev_user_id, rating=6, comment="Сверхшедевр")
        self.assertEqual(ctx6.exception.status_code, 400)

        # 2. XSS payload sanitization
        xss_comment = "<script>alert('steal-cookie')</script>Отличный винтажный ТВ!"
        res = ReviewService.add_review(mockup_id=1, user_id=rev_user_id, rating=5, comment=xss_comment)
        review_id = res['review']['id']

        # Verify sanitized in DB
        rev_list = ReviewService.list_reviews(mockup_id=1)
        found_rev = next(r for r in rev_list['reviews'] if r['id'] == review_id)
        self.assertNotIn("<script>", found_rev['comment'], "Опасные теги <script> должны быть экранированы в HTML")
        self.assertIn("&lt;script&gt;", found_rev['comment'])

        # 3. Author reply
        # Mockup 1 author is Mark (id=2)
        reply_res = ReviewService.add_author_reply(review_id=review_id, author_id=2, reply="<b>Спасибо за отзыв!</b>")
        self.assertEqual(reply_res['status'], "success")
        self.assertNotIn("<b>", reply_res['author_reply'])
        self.assertIn("&lt;b&gt;", reply_res['author_reply'])

        # 4. Reject reply from non-author / regular user
        with self.assertRaises(HTTPException) as ctx_reply:
            ReviewService.add_author_reply(review_id=review_id, author_id=rev_user_id, reply="Я не автор, но отвечу")
        self.assertEqual(ctx_reply.exception.status_code, 403)

    def test_07_purchases_service_and_status(self):
        """Проверка PurchaseService: запись покупки, список купленных мокапов и проверка статуса"""
        buyer_id = self._create_test_user("direct", initial_balance=0.0)

        self.assertFalse(PurchaseService.is_mockup_purchased(user_id=buyer_id, mockup_id=5))

        rec = PurchaseService.record_purchase(user_id=buyer_id, mockup_id=5, price_paid=0.0, payment_method="free")
        self.assertEqual(rec['status'], "success")

        self.assertTrue(PurchaseService.is_mockup_purchased(user_id=buyer_id, mockup_id=5))

        user_mockups = PurchaseService.get_user_purchased_mockups(user_id=buyer_id)
        self.assertEqual(len(user_mockups), 1)
        self.assertEqual(user_mockups[0]['id'], 5)

    def test_08_author_public_profile(self):
        """Проверка чужого профиля автора: соцсети, рейтинг, активные мокапы"""
        profile = AuthorService.get_public_author_profile(author_id=2)
        self.assertEqual(profile['author_id'], 2)
        self.assertEqual(profile['author_name'], "Марк Яцив")
        self.assertIn('social_telegram', profile)
        self.assertIn('social_behance', profile)
        self.assertIn('social_dribbble', profile)
        self.assertIn('author_rating', profile)
        self.assertIn('mockups', profile)
        self.assertTrue(len(profile['mockups']) > 0)
        # All returned mockups must be active
        for m in profile['mockups']:
            self.assertEqual(m['status'], 'active')
            self.assertEqual(m['author_id'], 2)

    def test_09_mockup_details_author_info(self):
        """Проверка детальной страницы мокапа: полные данные автора, рейтинг и соцсети"""
        mockup = MockupService.get_mockup_by_id(mockup_id=1)
        self.assertIn('author_id', mockup)
        self.assertIn('author_username', mockup)
        self.assertIn('author_rating', mockup)
        self.assertIn('social_telegram', mockup)
        self.assertIn('social_behance', mockup)
        self.assertIn('social_dribbble', mockup)
        self.assertIn('author', mockup)
        self.assertEqual(mockup['author_username'], "Марк Яцив")

    def test_10_author_free_download_permission(self):
        """Проверка бесплатного скачивания мокапа автором без покупки"""
        # Mockup 2 is paid (390.0), author is Mark (id=2)
        mockup_info = MockupService.get_mockup_by_id(mockup_id=2)
        self.assertFalse(mockup_info['is_free'])
        self.assertEqual(mockup_info['author_id'], 2)

        # 1. Author downloads by user_id -> allowed (Google Drive URL or local file)
        author_file = MockupService.record_download(mockup_id=2, user_id=2)
        self.assertTrue(
            (isinstance(author_file, str) and author_file.startswith("https://drive.google.com/"))
            or author_file.exists()
        )

        # 2. Author downloads by email -> allowed
        author_file_email = MockupService.record_download(mockup_id=2, user_email="author@mockuphub.ru")
        self.assertTrue(
            (isinstance(author_file_email, str) and author_file_email.startswith("https://drive.google.com/"))
            or author_file_email.exists()
        )

        # 3. Non-author, non-buyer user -> 403 Forbidden
        unauthorized_uid = self._create_test_user("unauth_dl", initial_balance=0.0)
        with self.assertRaises(HTTPException) as ctx:
            MockupService.record_download(mockup_id=2, user_id=unauthorized_uid)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("платного мокапа", ctx.exception.detail)

    def test_11_admin_batch_operations_rbac(self):
        """Проверка изоляции прав (RBAC) для массовых админ-операций"""
        # User 2 is creator (not admin) -> must receive 403 Forbidden
        with self.assertRaises(HTTPException) as ctx1:
            AdminService.approve_all_pending_payouts(admin_id=2)
        self.assertEqual(ctx1.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx2:
            AdminService.batch_approve_payouts(admin_id=2, payout_ids=[1])
        self.assertEqual(ctx2.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx3:
            AdminService.approve_all_mockups(admin_id=2)
        self.assertEqual(ctx3.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx4:
            AdminService.batch_update_mockups_status(admin_id=2, mockup_ids=[1], status="hidden")
        self.assertEqual(ctx4.exception.status_code, 403)

    def test_12_admin_batch_operations_functional(self):
        """Проверка функционала массовых операций выплат и модерации мокапов администратором"""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO payouts (author_id, amount, payment_details, status) VALUES (2, 50.0, '4242', 'pending')")
        p_id1 = cursor.lastrowid
        cursor.execute("INSERT INTO payouts (author_id, amount, payment_details, status) VALUES (2, 60.0, '4242', 'pending')")
        p_id2 = cursor.lastrowid
        conn.commit()
        conn.close()

        # 1. Batch approve specific payouts
        res1 = AdminService.batch_approve_payouts(admin_id=1, payout_ids=[p_id1])
        self.assertEqual(res1['status'], 'success')
        self.assertEqual(res1['approved_count'], 1)

        # 2. Approve all pending payouts
        res2 = AdminService.approve_all_pending_payouts(admin_id=1)
        self.assertEqual(res2['status'], 'success')
        self.assertIn(p_id2, res2['approved_payout_ids'])

        # 3. Batch mockups status change
        res3 = AdminService.batch_update_mockups_status(admin_id=1, mockup_ids=[1, 2], status="hidden")
        self.assertEqual(res3['status'], 'success')
        self.assertEqual(res3['updated_count'], 2)

        # 4. Approve all mockups (return to active)
        res4 = AdminService.approve_all_mockups(admin_id=1)
        self.assertEqual(res4['status'], 'success')
        self.assertIn(1, res4['mockup_ids'])
        self.assertIn(2, res4['mockup_ids'])

        # Clean up test payouts
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM payouts WHERE id IN (?, ?)", (p_id1, p_id2))
        conn.commit()
        conn.close()

if __name__ == '__main__':
    unittest.main()
