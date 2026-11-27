import unittest
import sqlite3
import time
import html
from fastapi import HTTPException

from app.database import get_db, init_db
from app.services.cart_service import CartService
from app.services.review_service import ReviewService
from app.services.purchase_service import PurchaseService
from app.services.catalog_service import CatalogService
from app.services.author_service import AuthorService
from app.services.mockup_service import MockupService
from app.models import CartItemAdd, CartCheckout, ReviewCreate, AuthorReplyCreate, PurchaseCreate
from app.routers import cart as cart_router
from app.routers import reviews as reviews_router
from app.routers import purchases as purchases_router
from app.routers import catalog as catalog_router
from app.routers import authors as authors_router


class TestVersion2Features(unittest.TestCase):
    """
    Комплексный набор тестов функционала Спринта 2 (Версия 2.0):
    1. Корзина и защита от дубликатов (Cart add & duplicate prevention)
    2. Атомарность списания баланса при чекауте (Atomic rollback on insufficient funds)
    3. Финансовый леджер при чекауте корзины (Wallet ledger records & double-entry balance)
    4. Доступ к купленным мокапам (User purchases access)
    5. Защита отзывов: только подтвержденные покупатели (Verified Buyer 403 check)
    6. Валидация диапазона рейтинга 1-5 и экранирование XSS-инъекций (Rating range & XSS escape)
    7. Сортировка и фильтрация каталога (Sort by price/date/popularity, style & angle filters)
    8. Видимость черновиков мокапов (Mockup draft visibility: hidden from catalog, visible to author)
    """

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)
        cls.created_user_ids = []
        cls.created_mockup_ids = []

    @classmethod
    def tearDownClass(cls):
        # Окончательная очистка созданных тестовых сущностей
        conn = get_db()
        cursor = conn.cursor()
        for uid in cls.created_user_ids:
            cursor.execute("DELETE FROM mockup_reviews WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM cart_items WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM user_purchases WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM downloads WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM users WHERE id = ?", (uid,))

        for mid in cls.created_mockup_ids:
            cursor.execute("DELETE FROM mockup_gallery WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM mockup_reviews WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM cart_items WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM user_purchases WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM downloads WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM transactions WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM mockups WHERE id = ?", (mid,))

        conn.commit()
        conn.close()

    def _create_user(self, email_prefix: str = "v2_test", role: str = "user", balance: float = 0.0) -> int:
        conn = get_db()
        cursor = conn.cursor()
        email = f"{email_prefix}_{int(time.time() * 1000)}_{len(self.created_user_ids)}@v2test.ru"
        cursor.execute(
            "INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, 'hash123', 'Тест Пользователь V2', ?, ?)",
            (email, role, balance)
        )
        user_id = cursor.lastrowid
        if balance > 0:
            cursor.execute(
                "INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, ?, ?, 'initial_deposit', 'Тестовый депозит')",
                (user_id, balance, balance)
            )
        conn.commit()
        conn.close()
        self.created_user_ids.append(user_id)
        return user_id

    def test_cart_add_and_duplicate_prevention(self):
        """
        1. Проверка корзины: добавление, защита от дублей, защита от покупки уже приобретенного мокапа, удаление и очистка.
        """
        user_id = self._create_user("cart_user", balance=0.0)
        target_mockup_id = 2  # 001 TV Wall Exhibition Stage (Paid)

        # 1.1. Добавление в корзину
        add_res = CartService.add_to_cart(user_id=user_id, mockup_id=target_mockup_id)
        self.assertEqual(add_res["status"], "success")
        self.assertEqual(add_res["mockup_id"], target_mockup_id)

        # 1.2. Проверка состояния корзины
        cart = CartService.get_cart(user_id=user_id)
        self.assertEqual(cart["total_items"], 1)
        self.assertEqual(cart["items"][0]["mockup_id"], target_mockup_id)

        # 1.3. Повторное добавление того же мокапа (защита от дубликатов)
        duplicate_res = CartService.add_to_cart(user_id=user_id, mockup_id=target_mockup_id)
        self.assertEqual(duplicate_res["status"], "already_in_cart")
        self.assertIn("уже добавлен", duplicate_res["message"])

        # Количество товаров в корзине не увеличилось
        cart_after_dup = CartService.get_cart(user_id=user_id)
        self.assertEqual(cart_after_dup["total_items"], 1)

        # 1.4. Проверка через роутер cart_router.add_to_cart
        router_dup_res = cart_router.add_to_cart(
            CartItemAdd(user_id=user_id, mockup_id=target_mockup_id),
            current_user={"id": user_id, "role": "user"}
        )
        self.assertEqual(router_dup_res["status"], "already_in_cart")

        # 1.5. Добавление второго мокапа
        second_mockup_id = 3
        CartService.add_to_cart(user_id=user_id, mockup_id=second_mockup_id)
        cart_two = CartService.get_cart(user_id=user_id)
        self.assertEqual(cart_two["total_items"], 2)

        # 1.6. Удаление одного мокапа
        remove_res = CartService.remove_from_cart(user_id=user_id, mockup_id=target_mockup_id)
        self.assertEqual(remove_res["status"], "success")
        cart_after_rem = CartService.get_cart(user_id=user_id)
        self.assertEqual(cart_after_rem["total_items"], 1)
        self.assertEqual(cart_after_rem["items"][0]["mockup_id"], second_mockup_id)

        # 1.7. Очистка корзины
        clear_res = CartService.clear_cart(user_id=user_id)
        self.assertEqual(clear_res["status"], "success")
        cart_empty = CartService.get_cart(user_id=user_id)
        self.assertEqual(cart_empty["total_items"], 0)

        # 1.8. Попытка добавить в корзину уже купленный мокап
        purchased_mockup_id = 4
        PurchaseService.record_purchase(user_id=user_id, mockup_id=purchased_mockup_id, price_paid=590.0)
        already_owned_res = CartService.add_to_cart(user_id=user_id, mockup_id=purchased_mockup_id)
        self.assertEqual(already_owned_res["status"], "already_owned")
        self.assertIn("уже приобрели", already_owned_res["message"])
        self.assertEqual(CartService.get_cart(user_id=user_id)["total_items"], 0)

    def test_cart_checkout_atomic_balance(self):
        """
        2. Атомарность чекаута: при недостатке средств транзакция полностью откатывается (Rollback).
           Ни один баланс не списывается/начисляется, корзина остается нетронутой.
        """
        # Покупатель с балансом 50 ₽
        buyer_id = self._create_user("poor_buyer", balance=50.0)

        # Мокап 2 стоит 390 ₽ (> 50 ₽)
        mockup_id = 2
        CartService.add_to_cart(user_id=buyer_id, mockup_id=mockup_id)

        # Фиксируем балансы до транзакции
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = ?", (buyer_id,))
        initial_buyer_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 2")  # Автор Марк
        initial_author_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 1")  # Админ платформы
        initial_admin_bal = cursor.fetchone()["balance"]
        conn.close()

        # Попытка чекаута при недостатке средств
        with self.assertRaises(HTTPException) as ctx:
            CartService.checkout(user_id=buyer_id, payment_method="balance")

        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Недостаточно средств", ctx.exception.detail)

        # Проверка отката (Rollback):
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = ?", (buyer_id,))
        current_buyer_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 2")
        current_author_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 1")
        current_admin_bal = cursor.fetchone()["balance"]

        # Покупки не должны появиться в user_purchases
        cursor.execute("SELECT COUNT(*) FROM user_purchases WHERE user_id = ? AND mockup_id = ?", (buyer_id, mockup_id))
        purchases_cnt = cursor.fetchone()[0]

        # Никаких новых проводок в wallet_ledger от чекаута
        cursor.execute("SELECT COUNT(*) FROM wallet_ledger WHERE user_id = ? AND operation_type = 'purchase'", (buyer_id,))
        ledger_debit_cnt = cursor.fetchone()[0]
        conn.close()

        self.assertEqual(current_buyer_bal, initial_buyer_bal, "Баланс покупателя должен остаться строго неизменным")
        self.assertEqual(current_author_bal, initial_author_bal, "Баланс автора должен остаться строго неизменным")
        self.assertEqual(current_admin_bal, initial_admin_bal, "Баланс админа должен остаться строго неизменным")
        self.assertEqual(purchases_cnt, 0, "Запись о покупке не должна быть создана при ошибке")
        self.assertEqual(ledger_debit_cnt, 0, "Проводка списания не должна создаваться при откате")

        # Корзина НЕ должна быть очищена при откате
        cart = CartService.get_cart(user_id=buyer_id)
        self.assertEqual(cart["total_items"], 1, "Корзина обязана сохраниться в исходном состоянии")

    def test_cart_checkout_ledger_records(self):
        """
        3. Финансовый леджер: при успешном чекауте корзины проводки wallet_ledger
           создаются для покупателя (debit), автора (credit 80%) и платформы (credit 20%).
           Сумма балансов строго согласуется с леджером (двойная запись).
        """
        # Покупатель с балансом 2000 ₽
        buyer_id = self._create_user("rich_buyer", balance=2000.0)

        # Берем платные мокапы: id=2 (390 ₽) и id=6 (320 ₽), оба автора id=2
        # Общая сумма: 710 ₽
        CartService.add_to_cart(user_id=buyer_id, mockup_id=2)
        CartService.add_to_cart(user_id=buyer_id, mockup_id=6)

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = 2")
        author_pre_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 1")
        admin_pre_bal = cursor.fetchone()["balance"]
        conn.close()

        # Чекаут через сервис
        checkout_res = CartService.checkout(user_id=buyer_id, payment_method="balance")
        self.assertEqual(checkout_res["status"], "success")
        self.assertEqual(checkout_res["total_paid"], 710.0)
        self.assertEqual(checkout_res["items_count"], 2)
        self.assertEqual(checkout_res["buyer_new_balance"], 1290.0)

        # Проверка балансов после чекаута
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = ?", (buyer_id,))
        buyer_post_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 2")
        author_post_bal = cursor.fetchone()["balance"]
        cursor.execute("SELECT balance FROM users WHERE id = 1")
        admin_post_bal = cursor.fetchone()["balance"]

        # Расчет комиссий:
        # Mockup 2: 390 ₽ -> fee = 78 ₽, author = 312 ₽
        # Mockup 6: 320 ₽ -> fee = 64 ₽, author = 256 ₽
        # Total fee = 142 ₽, Total author = 568 ₽
        self.assertEqual(buyer_post_bal, 1290.0)
        self.assertEqual(round(author_post_bal - author_pre_bal, 2), 568.0)
        self.assertEqual(round(admin_post_bal - admin_pre_bal, 2), 142.0)

        # Проверка записей в wallet_ledger
        cursor.execute("SELECT * FROM wallet_ledger WHERE user_id = ? AND operation_type = 'purchase'", (buyer_id,))
        buyer_ledger = cursor.fetchone()
        self.assertIsNotNone(buyer_ledger)
        self.assertEqual(buyer_ledger["amount"], -710.0)
        self.assertEqual(buyer_ledger["balance_after"], 1290.0)

        cursor.execute("SELECT * FROM wallet_ledger WHERE user_id = 2 AND operation_type = 'sale_revenue' ORDER BY id DESC LIMIT 2")
        author_entries = cursor.fetchall()
        self.assertEqual(len(author_entries), 2)

        cursor.execute("SELECT * FROM wallet_ledger WHERE user_id = 1 AND operation_type = 'platform_fee' ORDER BY id DESC LIMIT 2")
        admin_entries = cursor.fetchall()
        self.assertEqual(len(admin_entries), 2)
        conn.close()

        # Проверка глобальной целостности леджера (все аккаунты сходятся на 100%)
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], f"Леджер должен быть 100% валиден после чекаута: {audit['discrepancies']}")
        self.assertEqual(len(audit["discrepancies"]), 0)

        # Корзина должна быть очищена
        self.assertEqual(CartService.get_cart(user_id=buyer_id)["total_items"], 0)

    def test_user_purchases_access(self):
        """
        4. Доступ к купленным мокапам: регистрация покупки, проверка статуса покупки (is_mockup_purchased)
           и получение перечня купленных файлов с галереей.
        """
        user_id = self._create_user("purchaser", balance=0.0)
        mockup_id = 7  # Minimalist Cardboard Craft Box (490 ₽)

        # До покупки
        self.assertFalse(PurchaseService.is_mockup_purchased(user_id=user_id, mockup_id=mockup_id))
        self.assertEqual(len(PurchaseService.get_user_purchased_mockups(user_id=user_id)), 0)

        # Регистрация покупки
        record_res = PurchaseService.record_purchase(
            user_id=user_id,
            mockup_id=mockup_id,
            price_paid=490.0,
            payment_method="card"
        )
        self.assertEqual(record_res["status"], "success")

        # После покупки
        self.assertTrue(PurchaseService.is_mockup_purchased(user_id=user_id, mockup_id=mockup_id))
        self.assertFalse(PurchaseService.is_mockup_purchased(user_id=user_id, mockup_id=99999))

        purchases = PurchaseService.get_user_purchased_mockups(user_id=user_id)
        self.assertEqual(len(purchases), 1)
        self.assertEqual(purchases[0]["id"], mockup_id)
        self.assertEqual(purchases[0]["price_paid"], 490.0)
        self.assertEqual(purchases[0]["payment_method"], "card")
        self.assertIn("gallery", purchases[0])
        self.assertIsInstance(purchases[0]["gallery"], list)

        # Проверка через роутер purchases
        check_api = purchases_router.check_purchase(mockup_id=mockup_id, current_user={"id": user_id, "role": "user"})
        self.assertTrue(check_api["purchased"])

        list_api = purchases_router.list_user_purchases(current_user={"id": user_id, "role": "user"})
        self.assertEqual(len(list_api), 1)
        self.assertEqual(list_api[0]["id"], mockup_id)

    def test_review_only_verified_buyer(self):
        """
        5. Защита отзывов: только подтвержденные покупатели (Verified Buyer) могут публиковать отзывы.
           Не-покупатели получают HTTP 403 Forbidden. Также проверяются права на ответ автора.
        """
        user_id = self._create_user("reviewer", balance=0.0)
        target_mockup_id = 3  # 002 TV Wall Alternative Perspective (Paid, Author = 2)

        # 5.1. Попытка оставить отзыв без покупки -> 403 Forbidden
        with self.assertRaises(HTTPException) as ctx:
            ReviewService.add_review(
                mockup_id=target_mockup_id,
                user_id=user_id,
                rating=5,
                comment="Отличный мокап, рекомендую!"
            )
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("Verified Buyer", ctx.exception.detail)

        # 5.2. Покупка мокапа пользователем
        PurchaseService.record_purchase(user_id=user_id, mockup_id=target_mockup_id, price_paid=490.0)

        # 5.3. Повторная отправка отзыва после покупки -> Успех
        review_res = ReviewService.add_review(
            mockup_id=target_mockup_id,
            user_id=user_id,
            rating=5,
            comment="Отличный мокап, все слои аккуратно сгруппированы."
        )
        self.assertEqual(review_res["status"], "success")
        review_id = review_res["review"]["id"]
        self.assertEqual(review_res["review"]["rating"], 5)

        # Отзыв отображается в списке отзывов к мокапу
        reviews_data = ReviewService.list_reviews(mockup_id=target_mockup_id)
        self.assertGreaterEqual(reviews_data["total_reviews"], 1)
        self.assertTrue(any(r["id"] == review_id for r in reviews_data["reviews"]))

        # 5.4. Ответ автора на отзыв:
        # Автор мокапа (author_id = 2) успешно отвечает
        reply_res = ReviewService.add_author_reply(
            review_id=review_id,
            author_id=2,
            reply="Спасибо за отзыв! Рад, что помогло в работе."
        )
        self.assertEqual(reply_res["status"], "success")
        self.assertIn("Спасибо за отзыв", reply_res["author_reply"])

        # Посторонний пользователь (не автор и не админ) пытается ответить -> 403 Forbidden
        with self.assertRaises(HTTPException) as ctx_reply:
            ReviewService.add_author_reply(
                review_id=review_id,
                author_id=user_id,
                reply="Я не автор, но вклинюсь"
            )
        self.assertEqual(ctx_reply.exception.status_code, 403)

        # 5.5. Для бесплатного мокапа: доступ разрешен, если мокап был скачан
        free_mockup_id = 1  # Retro TV Screen Mockup #1 (is_free = 1)
        user_free = self._create_user("free_downloader", balance=0.0)

        # До скачивания -> 403
        with self.assertRaises(HTTPException) as ctx_free:
            ReviewService.add_review(mockup_id=free_mockup_id, user_id=user_free, rating=5, comment="Тест")
        self.assertEqual(ctx_free.exception.status_code, 403)

        # Фиксируем скачивание бесплатного мокапа
        MockupService.record_download(mockup_id=free_mockup_id, user_id=user_free)

        # После скачивания отзыв публикуется успешно
        free_rev = ReviewService.add_review(
            mockup_id=free_mockup_id,
            user_id=user_free,
            rating=5,
            comment="Бесплатный мокап супер качества!"
        )
        self.assertEqual(free_rev["status"], "success")

    def test_review_rating_range_and_xss(self):
        """
        6. Валидация рейтинга (строго целые числа 1-5) и экранирование XSS в отзывах и ответах автора.
        """
        user_id = self._create_user("xss_tester", balance=0.0)
        mockup_id = 9  # Urban Concrete Aesthetic Banner
        mockup_info = MockupService.get_mockup_by_id(mockup_id)
        mockup_author_id = mockup_info["author_id"]
        PurchaseService.record_purchase(user_id=user_id, mockup_id=mockup_id, price_paid=450.0)

        # 6.1. Некорректные значения рейтинга
        invalid_ratings = [0, -1, -5, 6, 10, 100, "not_a_number"]
        for invalid_val in invalid_ratings:
            with self.assertRaises(HTTPException, msg=f"Рейтинг {invalid_val} обязан отклоняться с 400"):
                ReviewService.add_review(mockup_id=mockup_id, user_id=user_id, rating=invalid_val, comment="Валидация")

        # 6.2. Пустой или пробельный комментарий
        for empty_val in ["", "   ", "\n\t"]:
            with self.assertRaises(HTTPException, msg="Пустой комментарий обязан отклоняться с 400"):
                ReviewService.add_review(mockup_id=mockup_id, user_id=user_id, rating=5, comment=empty_val)

        # 6.3. Граничные допустимые значения рейтинга (1 и 5)
        res_min = ReviewService.add_review(mockup_id=mockup_id, user_id=user_id, rating=1, comment="Минимальная оценка")
        self.assertEqual(res_min["review"]["rating"], 1)

        res_max = ReviewService.add_review(mockup_id=mockup_id, user_id=user_id, rating=5, comment="Максимальная оценка")
        self.assertEqual(res_max["review"]["rating"], 5)

        # 6.4. XSS-санитизация в комментарии
        xss_payload = '<script>alert("XSS Attack!")</script><img src=x onerror=alert(document.cookie)>'
        xss_res = ReviewService.add_review(
            mockup_id=mockup_id,
            user_id=user_id,
            rating=5,
            comment=xss_payload
        )
        stored_comment = xss_res["review"]["comment"]

        # Исходные опасные теги не должны присутствовать в сыром виде
        self.assertNotIn("<script>", stored_comment, "Опасный тег <script> обязан быть обезврежен")
        self.assertNotIn("<img", stored_comment, "Опасный тег <img> обязан быть обезврежен")
        self.assertIn("&lt;script&gt;", stored_comment, "Теги должны быть HTML-экранированы")
        self.assertIn("&lt;img", stored_comment, "Теги должны быть HTML-экранированы")

        # 6.5. XSS-санитизация в ответе автора
        review_id = xss_res["review"]["id"]
        xss_reply_payload = '<svg/onload=alert("Author XSS")>'
        reply_res = ReviewService.add_author_reply(
            review_id=review_id,
            author_id=mockup_author_id,
            reply=xss_reply_payload
        )
        stored_reply = reply_res["author_reply"]
        self.assertNotIn("<svg", stored_reply, "Опасный тег <svg> обязан быть обезврежен в ответе автора")
        self.assertIn("&lt;svg", stored_reply, "Ответ автора должен быть HTML-экранирован")

    def test_catalog_sorting_and_filters(self):
        """
        7. Сортировка и фильтрация каталога:
           - Сортировки: price_asc, price_desc, newest, popular
           - Фильтры: style (minimal, retro, studio, urban), angle (front, top, isometric, perspective)
           - Комбинированные запросы
        """
        # 7.1. Сортировка по возрастанию цены (price_asc)
        items_asc = CatalogService.list_catalog(sort="price_asc")
        self.assertGreater(len(items_asc), 0)
        prices_asc = [m["price"] for m in items_asc]
        self.assertEqual(prices_asc, sorted(prices_asc), "Цены должны быть отсортированы по возрастанию")

        # 7.2. Сортировка по убыванию цены (price_desc)
        items_desc = CatalogService.list_catalog(sort="price_desc")
        self.assertGreater(len(items_desc), 0)
        prices_desc = [m["price"] for m in items_desc]
        self.assertEqual(prices_desc, sorted(prices_desc, reverse=True), "Цены должны быть отсортированы по убыванию")

        # 7.3. Сортировка по новизне (newest)
        items_newest = CatalogService.list_catalog(sort="newest")
        self.assertGreater(len(items_newest), 0)

        # 7.4. Фильтрация по стилю
        styles = ["minimal", "retro", "studio", "urban"]
        for st in styles:
            filtered_by_style = CatalogService.list_catalog(style=st)
            self.assertGreater(len(filtered_by_style), 0, f"Каталог должен содержать мокапы стиля {st}")
            for m in filtered_by_style:
                self.assertEqual(m["style"].lower(), st, f"Все элементы обязаны иметь стиль {st}")

        # 7.5. Фильтрация по ракурсу
        angles = ["front", "top", "isometric", "perspective"]
        for ang in angles:
            filtered_by_angle = CatalogService.list_catalog(angle=ang)
            self.assertGreater(len(filtered_by_angle), 0, f"Каталог должен содержать мокапы ракурса {ang}")
            for m in filtered_by_angle:
                self.assertEqual(m["angle"].lower(), ang, f"Все элементы обязаны иметь ракурс {ang}")

        # 7.6. Получение конфигурации фильтров
        filter_options = CatalogService.get_filter_options()
        self.assertIn("styles", filter_options)
        self.assertIn("angles", filter_options)
        self.assertIn("sort_options", filter_options)
        style_ids = [s["id"] for s in filter_options["styles"]]
        self.assertTrue(set(styles).issubset(set(style_ids)))
        angle_ids = [a["id"] for a in filter_options["angles"]]
        self.assertTrue(set(angles).issubset(set(angle_ids)))

        # 7.7. Комбинированный запрос (стиль + ракурс + сортировка)
        combined = CatalogService.list_catalog(style="minimal", angle="isometric", sort="price_asc")
        for m in combined:
            self.assertEqual(m["style"].lower(), "minimal")
            self.assertEqual(m["angle"].lower(), "isometric")
        comb_prices = [m["price"] for m in combined]
        self.assertEqual(comb_prices, sorted(comb_prices))

    def test_mockup_draft_visibility(self):
        """
        8. Видимость черновиков (status = 'draft'):
           - Черновик скрыт из публичного каталога (CatalogService и MockupService)
           - Черновик виден только его автору в личном кабинете (Author Dashboard)
           - Черновик не виден другим авторам
           - При переводе в status = 'active' мокап появляется в каталоге
        """
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO mockups (
            title, slug, description, category_id, category_name, subcategory_name, material_name,
            format, file_size_mb, resolution, layers_type, license, is_free, price, file_path, preview_url,
            author_id, author_name, downloads_count, sales_count, style, angle, status
        ) VALUES (
            'Секретный Черновик Автора Марка', 'secret-draft-mockup', 'Черновой мокап на доработке',
            1, 'Электроника', 'Телевизоры & Экраны', 'Пластик',
            '.PSD', 45.0, '4000x3000', 'Smart Objects', 'Commercial', 0, 490.0,
            'uploads/draft.psd', '/storage/tv wall/preview.jpg',
            2, 'Марк Яцив', 0, 0, 'minimal', 'front', 'draft'
        )
        """)
        draft_id = cursor.lastrowid
        conn.commit()
        conn.close()
        self.created_mockup_ids.append(draft_id)

        # 8.1. Проверка публичного каталога через CatalogService
        catalog_items = CatalogService.list_catalog()
        catalog_ids = [m["id"] for m in catalog_items]
        self.assertNotIn(draft_id, catalog_ids, "Черновик (status='draft') категорически запрещено показывать в публичном каталоге")

        # 8.2. Проверка через MockupService.list_mockups
        service_items = MockupService.list_mockups()
        service_ids = [m["id"] for m in service_items]
        self.assertNotIn(draft_id, service_ids, "Черновик не должен возвращаться в MockupService.list_mockups")

        # 8.3. Проверка панели автора Марка (author_id = 2): черновик ОБЯЗАН быть виден
        author2_dash = AuthorService.get_author_dashboard(author_id=2)
        author2_mockup_ids = [m["id"] for m in author2_dash["mockups"]]
        self.assertIn(draft_id, author2_mockup_ids, "Автор обязан видеть свои черновики в личной панели")
        draft_item = next(m for m in author2_dash["mockups"] if m["id"] == draft_id)
        self.assertEqual(draft_item["status"], "draft")

        # 8.4. Другой пользователь/автор (author_id = 3) НЕ должен видеть чужой черновик
        author3_dash = AuthorService.get_author_dashboard(author_id=3)
        author3_mockup_ids = [m["id"] for m in author3_dash["mockups"]]
        self.assertNotIn(draft_id, author3_mockup_ids, "Чужой автор не должен видеть черновики другого автора")

        # 8.5. Активация черновика (status = 'active')
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE mockups SET status = 'active' WHERE id = ?", (draft_id,))
        conn.commit()
        conn.close()

        # Теперь мокап обязан появиться в публичном каталоге
        catalog_after_activate = CatalogService.list_catalog()
        self.assertIn(draft_id, [m["id"] for m in catalog_after_activate], "После активации мокап должен появиться в каталоге")

    def test_public_author_profile_and_mockups(self):
        """
        9. Публичный профиль автора (GET /api/authors/{id}) и его активные работы:
           - Проверка возврата имени, username, аватара, рейтинга и соцсетей
           - Проверка списка активных мокапов (status = 'active') с прикрепленной галереей
           - Проверка ошибки 404 для несуществующего автора
        """
        # 9.1. Получение профиля автора Марка (id = 2) через сервис
        profile = AuthorService.get_public_author_profile(author_id=2)
        self.assertEqual(profile["author_id"], 2)
        self.assertEqual(profile["author_name"], "Марк Яцив")
        self.assertEqual(profile["author_username"], "Марк Яцив")
        self.assertIn("author_rating", profile)
        self.assertIn("social_telegram", profile)
        self.assertIn("social_behance", profile)
        self.assertIn("social_dribbble", profile)
        self.assertIn("mockups", profile)
        self.assertGreater(len(profile["mockups"]), 0)

        # Все мокапы в публичном профиле строго принадлежат автору и активны
        for m in profile["mockups"]:
            self.assertEqual(m["author_id"], 2)
            self.assertEqual(m["status"], "active")
            self.assertIn("gallery", m)
            self.assertIn("average_rating", m)

        # 9.2. Получение через роутер authors_router.get_author_profile
        router_profile = authors_router.get_author_profile(author_id=2)
        self.assertEqual(router_profile["author_id"], 2)
        self.assertEqual(router_profile["author_name"], "Марк Яцив")

        # 9.3. Проверка детальной карточки мокапа: обогащение данными автора
        mockup_detail = MockupService.get_mockup_by_id(mockup_id=2)
        self.assertEqual(mockup_detail["author_id"], 2)
        self.assertEqual(mockup_detail["author_username"], "Марк Яцив")
        self.assertIn("author_rating", mockup_detail)
        self.assertIn("author", mockup_detail)
        self.assertEqual(mockup_detail["author"]["id"], 2)
        self.assertIn("socials", mockup_detail["author"])

        # 9.4. Несуществующий автор -> 404 Not Found
        with self.assertRaises(HTTPException) as ctx:
            AuthorService.get_public_author_profile(author_id=999999)
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("не найден", ctx.exception.detail)

    def test_author_free_download_own_mockup_balance_unchanged(self):
        """
        10. Бесплатное скачивание собственного мокапа автором:
            - Автор (mockup.author_id == user.id) скачивает свой платный мокап без оплаты
            - Баланс автора остается строго неизменным (0 ₽ списания)
            - Скачивание по user_id и по email успешно разрешается
            - Сторонний пользователь без покупки получает 403 Forbidden
        """
        # Мокап 2 платный (390 ₽), автор — Марк (id = 2)
        mockup_id = 2
        mockup = MockupService.get_mockup_by_id(mockup_id)
        self.assertFalse(mockup["is_free"])
        self.assertEqual(mockup["author_id"], 2)

        # Фиксируем баланс автора до скачивания
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = 2")
        author_balance_before = cursor.fetchone()["balance"]
        cursor.execute("SELECT downloads_count FROM mockups WHERE id = ?", (mockup_id,))
        downloads_before = cursor.fetchone()["downloads_count"]
        conn.close()

        # 10.1. Автор скачивает свой мокап по user_id (ссылка на Google Диск или локальный файл)
        file_path = MockupService.record_download(mockup_id=mockup_id, user_id=2)
        self.assertIsNotNone(file_path)
        self.assertTrue(
            (isinstance(file_path, str) and file_path.startswith("https://drive.google.com/"))
            or file_path.exists(),
            "Должна возвращаться ссылка на Google Диск или файл на диске"
        )

        # Проверка баланса автора: строго не изменился
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = 2")
        author_balance_after_uid = cursor.fetchone()["balance"]
        self.assertEqual(author_balance_after_uid, author_balance_before, "Баланс автора обязан остаться неизменным при скачивании своего мокапа")

        # Счетчик скачиваний увеличился на 1
        cursor.execute("SELECT downloads_count FROM mockups WHERE id = ?", (mockup_id,))
        downloads_after = cursor.fetchone()["downloads_count"]
        self.assertEqual(downloads_after, downloads_before + 1)
        conn.close()

        # 10.2. Автор скачивает свой мокап по email (author@mockuphub.ru)
        file_path_email = MockupService.record_download(mockup_id=mockup_id, user_email="author@mockuphub.ru")
        self.assertTrue(
            (isinstance(file_path_email, str) and file_path_email.startswith("https://drive.google.com/"))
            or file_path_email.exists()
        )

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = 2")
        author_balance_after_email = cursor.fetchone()["balance"]
        conn.close()
        self.assertEqual(author_balance_after_email, author_balance_before, "Баланс автора по email-скачиванию также не должен списываться")

        # 10.3. Не-автор и не-покупатель пытается скачать платный мокап -> 403 Forbidden
        stranger_id = self._create_user("stranger_dl", balance=0.0)
        with self.assertRaises(HTTPException) as ctx:
            MockupService.record_download(mockup_id=mockup_id, user_id=stranger_id)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("платного мокапа", ctx.exception.detail)

        # 10.4. Целостность леджера не нарушена
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], f"Леджер должен оставаться 100% согласован: {audit['discrepancies']}")
        self.assertEqual(len(audit["discrepancies"]), 0)


if __name__ == "__main__":
    unittest.main()
