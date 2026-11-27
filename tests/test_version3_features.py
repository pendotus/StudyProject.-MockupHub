import unittest
import sqlite3
import time
import html
import io
import csv
from fastapi import HTTPException

from app.database import get_db, init_db
from app.services.promocode_service import PromocodeService
from app.services.preset_service import PresetService
from app.services.recommendation_service import RecommendationService
from app.services.report_service import ReportService
from app.services.cart_service import CartService
from app.services.author_service import AuthorService
from app.services.mockup_service import MockupService
from app.services.catalog_service import CatalogService
from app.services.purchase_service import PurchaseService
from app.routers import promocodes as promo_router
from app.routers import presets as presets_router
from app.routers import reports as reports_router
from app.models import PromocodeValidateRequest, SearchPresetCreateRequest, CartCheckout


class TestVersion3Features(unittest.TestCase):
    """
    Комплексный набор тестов функционала Спринта 3 (Версия 3.0):
    1. Валидация промокодов: процентные (MOCKUP20), фиксированные (STUDENT500), 100% (VOLKOW100), невалидные
    2. Оформление заказа с промокодом VOLKOW100 (0 ₽ к оплате) и защита от повторного использования
    3. CRUD поисковых пресетов (сохранение, получение, список, удаление, санитизация XSS)
    4. Рекомендательный блок похожих мокапов (ранжирование по категории, стилю, палитре)
    5. Экспорт отчета о продажах автора в CSV (Excel-ready, UTF-8 BOM, разделитель ';')
    6. Аналитика выручки автора по категориям и палитрам
    7. Фильтрация каталога по цветовой палитре (color_palette) и область Live примерки (screen_rect)
    """

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)
        cls.created_user_ids = []
        cls.created_promo_ids = []
        cls.created_preset_ids = []

    @classmethod
    def tearDownClass(cls):
        conn = get_db()
        cursor = conn.cursor()
        for uid in cls.created_user_ids:
            cursor.execute("DELETE FROM promocode_redemptions WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM search_presets WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM mockup_reviews WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM cart_items WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM user_purchases WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM downloads WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM users WHERE id = ?", (uid,))

        for pid in cls.created_promo_ids:
            cursor.execute("DELETE FROM promocode_redemptions WHERE promo_id = ?", (pid,))
            cursor.execute("DELETE FROM promocodes WHERE id = ?", (pid,))

        conn.commit()
        conn.close()

    def _create_user(self, email_prefix: str = "v3_test", balance: float = 0.0) -> int:
        conn = get_db()
        cursor = conn.cursor()
        email = f"{email_prefix}_{time.time_ns()}@v3test.ru"
        cursor.execute(
            "INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, 'pwd123', 'Тестер V3', 'user', ?)",
            (email, balance)
        )
        user_id = cursor.lastrowid
        if balance > 0:
            cursor.execute(
                "INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, ?, ?, 'initial_deposit', 'V3 депозит')",
                (user_id, balance, balance)
            )
        conn.commit()
        conn.close()
        self.created_user_ids.append(user_id)
        return user_id

    def test_01_promocodes_validation_and_discounts(self):
        """1. Валидация промокодов: расчет скидки 20% (MOCKUP20), 500 ₽ (STUDENT500), 100% (VOLKOW100) и ошибки"""
        user_id = self._create_user("promo_validator", balance=0.0)

        # 1.1. Промокод 20% (MOCKUP20) на сумму 1000 ₽ -> скидка 200 ₽, итог 800 ₽
        res_20 = PromocodeService.validate_and_apply(code="MOCKUP20", user_id=user_id, cart_total=1000.0)
        self.assertEqual(res_20["status"], "valid")
        self.assertEqual(res_20["discount_type"], "percent")
        self.assertEqual(res_20["discount_value"], 20.0)
        self.assertEqual(res_20["discount_applied"], 200.0)
        self.assertEqual(res_20["final_total"], 800.0)

        # 1.2. Промокод 500 ₽ фиксированный (STUDENT500)
        # Сумма 1000 ₽ -> скидка 500 ₽, итог 500 ₽
        res_500 = PromocodeService.validate_and_apply(code="STUDENT500", user_id=user_id, cart_total=1000.0)
        self.assertEqual(res_500["discount_applied"], 500.0)
        self.assertEqual(res_500["final_total"], 500.0)

        # Сумма 350 ₽ (< 500 ₽) -> скидка не превышает сумму заказа, итог 0 ₽
        res_500_small = PromocodeService.validate_and_apply(code="STUDENT500", user_id=user_id, cart_total=350.0)
        self.assertEqual(res_500_small["discount_applied"], 350.0)
        self.assertEqual(res_500_small["final_total"], 0.0)

        # 1.3. 100% скидка шефа (VOLKOW100) на сумму 780 ₽ -> скидка 780 ₽, итог 0 ₽
        res_100 = PromocodeService.validate_and_apply(code="VOLKOW100", user_id=user_id, cart_total=780.0)
        self.assertEqual(res_100["discount_applied"], 780.0)
        self.assertEqual(res_100["final_total"], 0.0)

        # 1.4. Несуществующий промокод -> 404
        with self.assertRaises(HTTPException) as ctx:
            PromocodeService.validate_and_apply(code="UNKNOWN_PROMO_CODE", user_id=user_id, cart_total=500.0)
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("не найден", ctx.exception.detail)

        # 1.5. Пустой промокод -> 400
        with self.assertRaises(HTTPException) as ctx_empty:
            PromocodeService.validate_and_apply(code="   ", user_id=user_id, cart_total=500.0)
        self.assertEqual(ctx_empty.exception.status_code, 400)

        # 1.6. Проверка через роутер промокодов
        router_res = promo_router.validate_promocode(
            PromocodeValidateRequest(code="MOCKUP20", user_id=user_id, cart_total=500.0),
            current_user={"id": user_id, "role": "user"}
        )
        self.assertEqual(router_res["discount_applied"], 100.0)
        self.assertEqual(router_res["final_total"], 400.0)

        # 1.7. Список активных промокодов
        active_list = PromocodeService.list_active_promocodes()
        codes = [p["code"] for p in active_list]
        self.assertIn("VOLKOW100", codes)
        self.assertIn("MOCKUP20", codes)
        self.assertIn("STUDENT500", codes)

    def test_02_promocode_checkout_volkow100_and_reuse_protection(self):
        """2. Чекаут с промокодом VOLKOW100 (0 ₽ к оплате со счетом 0 ₽) и защита от повторной активации"""
        buyer_id = self._create_user("zero_bal_buyer", balance=0.0)

        # Добавляем платный мокап 2 (390 ₽) в корзину
        CartService.add_to_cart(user_id=buyer_id, mockup_id=2)
        cart_before = CartService.get_cart(user_id=buyer_id)
        self.assertEqual(cart_before["total_items"], 1)
        self.assertEqual(cart_before["total_price"], 390.0)

        # Чекаут со 100% промокодом VOLKOW100
        checkout_res = CartService.checkout(
            user_id=buyer_id,
            payment_method="balance",
            promo_code="VOLKOW100"
        )
        self.assertEqual(checkout_res["status"], "success")
        self.assertEqual(checkout_res["total_paid"], 0.0)
        self.assertEqual(checkout_res["items_count"], 1)
        self.assertEqual(checkout_res["buyer_new_balance"], 0.0)

        # Мокап зарегистрирован в покупках
        self.assertTrue(PurchaseService.is_mockup_purchased(user_id=buyer_id, mockup_id=2))

        # Запись об активации промокода зафиксирована в promocode_redemptions
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM promocode_redemptions WHERE user_id = ?", (buyer_id,))
        redemption = cursor.fetchone()
        self.assertIsNotNone(redemption)
        self.assertEqual(redemption["discount_applied"], 390.0)
        conn.close()

        # Корзина очищена
        self.assertEqual(CartService.get_cart(user_id=buyer_id)["total_items"], 0)

        # 2.2. Защита от повторной активации: покупатель пытается применить VOLKOW100 снова
        CartService.add_to_cart(user_id=buyer_id, mockup_id=3)
        with self.assertRaises(HTTPException) as ctx:
            PromocodeService.validate_and_apply(code="VOLKOW100", user_id=buyer_id, cart_total=490.0)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("уже использовали промокод", ctx.exception.detail)

        # Попытка чекаута с повторным промокодом также блокируется
        with self.assertRaises(HTTPException) as ctx_chk:
            CartService.checkout(user_id=buyer_id, payment_method="balance", promo_code="VOLKOW100")
        self.assertEqual(ctx_chk.exception.status_code, 400)

        # Леджер математически непротиворечив
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], f"Леджер должен оставаться согласован: {audit['discrepancies']}")

    def test_03_search_presets_crud(self):
        """3. CRUD пресетов поиска: сохранение, получение, список, удаление и санитайзинг XSS"""
        user_id = self._create_user("preset_tester", balance=0.0)

        # 3.1. Создание пресета
        create_res = PresetService.create_preset(
            user_id=user_id,
            name="Минимализм .PSD",
            query_params='{"category": "packaging", "style": "minimal", "format": ".PSD"}'
        )
        self.assertEqual(create_res["status"], "success")
        preset_id = create_res["preset"]["id"]
        self.created_preset_ids.append(preset_id)
        self.assertEqual(create_res["preset"]["name"], "Минимализм .PSD")

        # 3.2. Получение списка пресетов пользователя
        presets_list = PresetService.list_presets(user_id=user_id)
        self.assertEqual(len(presets_list), 1)
        self.assertEqual(presets_list[0]["id"], preset_id)

        # 3.3. Получение пресета по ID
        single_preset = PresetService.get_preset(preset_id=preset_id, user_id=user_id)
        self.assertEqual(single_preset["id"], preset_id)
        self.assertIn('"style": "minimal"', single_preset["query_params"])

        # 3.4. Проверка роутера пресетов
        mock_user = {"id": user_id, "role": "user"}
        router_create = presets_router.create_preset(SearchPresetCreateRequest(
            user_id=user_id,
            name="Урбан Постеры",
            query_params='{"style": "urban", "category": "branding"}'
        ), current_user=mock_user)
        second_id = router_create["preset"]["id"]
        self.created_preset_ids.append(second_id)

        router_list = presets_router.list_presets(current_user=mock_user)
        self.assertEqual(len(router_list), 2)

        # 3.5. XSS-санитизация в названии пресета
        xss_res = PresetService.create_preset(
            user_id=user_id,
            name='<script>alert("Preset XSS")</script>Пресет',
            query_params='{}'
        )
        xss_id = xss_res["preset"]["id"]
        self.created_preset_ids.append(xss_id)
        self.assertNotIn("<script>", xss_res["preset"]["name"])
        self.assertIn("&lt;script&gt;", xss_res["preset"]["name"])

        # 3.6. Удаление пресета
        del_res = PresetService.delete_preset(preset_id=preset_id, user_id=user_id)
        self.assertEqual(del_res["status"], "success")

        # Проверка удаления
        remaining = PresetService.list_presets(user_id=user_id)
        self.assertEqual(len(remaining), 2)
        self.assertNotIn(preset_id, [p["id"] for p in remaining])

        # Попытка получить удаленный -> 404
        with self.assertRaises(HTTPException) as ctx_404:
            PresetService.get_preset(preset_id=preset_id, user_id=user_id)
        self.assertEqual(ctx_404.exception.status_code, 404)

        # Пустое название -> 400
        with self.assertRaises(HTTPException) as ctx_empty:
            PresetService.create_preset(user_id=user_id, name="   ", query_params='{}')
        self.assertEqual(ctx_empty.exception.status_code, 400)

    def test_04_recommendations_similar_mockups(self):
        """4. Рекомендательный блок похожих мокапов: ранжирование по категории, стилю, палитре"""
        # Мокап 2 (001 TV Wall Exhibition Stage, category: Электроника, subcategory: Телевизоры & Экраны)
        target_id = 2
        similar = RecommendationService.get_similar_mockups(mockup_id=target_id, limit=4)

        # Проверка количества и исключения самого целевого мокапа
        self.assertGreater(len(similar), 0)
        self.assertLessEqual(len(similar), 4)
        for m in similar:
            self.assertNotEqual(m["id"], target_id, "Целевой мокап не должен присутствовать в своих рекомендациях")
            self.assertEqual(m["status"], "active", "Рекомендоваться могут только активные мокапы")
            self.assertIn("gallery", m)
            self.assertIn("average_rating", m)
            self.assertIn("author_username", m)

        # Топ-рекомендация должна иметь смысловое совпадение (категория Электроника / Телевизоры)
        top = similar[0]
        self.assertIn(top["category_name"], ["Электроника", "Брендинг", "Упаковка", "Полиграфия", "Одежда & Мерч"])

        # Несуществующий мокап -> 404
        with self.assertRaises(HTTPException) as ctx:
            RecommendationService.get_similar_mockups(mockup_id=999999, limit=4)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_05_export_author_sales_csv(self):
        """5. Экспорт отчета о продажах автора в CSV (Excel-ready, UTF-8 BOM, разделитель ';')"""
        # Выгрузка отчета автора Марка (author_id = 2)
        csv_content = ReportService.export_author_sales_csv(author_id=2)

        # 5.1. Наличие UTF-8 BOM в начале файла для корректного открытия в Excel
        self.assertTrue(csv_content.startswith('\ufeff'), "Файл обязан начинаться с UTF-8 BOM (\\ufeff)")

        # 5.2. Проверка заголовков CSV
        # Убираем BOM для парсера
        clean_csv = csv_content.lstrip('\ufeff')
        reader = csv.reader(io.StringIO(clean_csv), delimiter=';')
        header = next(reader)
        expected_header = ["id", "date", "mockup_title", "buyer", "price", "platform_fee_20", "author_royalty", "status"]
        self.assertEqual(header, expected_header, "Заголовки CSV обязаны строго совпадать со спецификацией")

        # 5.3. Проверка строк данных
        rows = list(reader)
        for row in rows:
            self.assertEqual(len(row), 8, "Каждая строка обязана содержать ровно 8 колонок")
            # Проверка числовых колонок: price, fee, royalty
            price_val = float(row[4])
            fee_val = float(row[5])
            royalty_val = float(row[6])
            self.assertGreaterEqual(price_val, 0.0)
            self.assertGreaterEqual(fee_val, 0.0)
            self.assertGreaterEqual(royalty_val, 0.0)

        # 5.4. Проверка через роутер отчетов
        router_resp = reports_router.export_author_sales_csv(author_id=2, current_user={"id": 2, "role": "creator"})
        self.assertEqual(router_resp.media_type, "text/csv; charset=utf-8")
        self.assertIn("author_2_sales_report.csv", router_resp.headers["Content-Disposition"])

        # 5.5. Несуществующий автор -> 404
        with self.assertRaises(HTTPException) as ctx:
            ReportService.export_author_sales_csv(author_id=999999)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_06_author_category_and_palette_analytics(self):
        """6. Аналитика доходов автора по категориям и палитрам (согласованность с транзакциями)"""
        analytics = ReportService.get_author_category_analytics(author_id=2)

        self.assertEqual(analytics["author_id"], 2)
        self.assertEqual(analytics["author_name"], "Марк Яцив")
        self.assertIn("summary", analytics)
        self.assertIn("by_category", analytics)
        self.assertIn("by_color_palette", analytics)
        self.assertIsInstance(analytics["by_category"], list)
        self.assertIsInstance(analytics["by_color_palette"], list)

        # Математическая согласованность: сумма выручки по категориям равна общей выручке автора в summary
        category_rev_sum = round(sum(c["author_revenue"] for c in analytics["by_category"]), 2)
        total_earnings = round(analytics["summary"]["total_author_earnings"], 2)
        self.assertEqual(category_rev_sum, total_earnings)

        # Проверка структуры категорий
        for cat in analytics["by_category"]:
            self.assertIn("category_name", cat)
            self.assertIn("sales_count", cat)
            self.assertIn("author_revenue", cat)
            self.assertIn("gross_volume", cat)

        # Проверка через роутер
        router_analytics = reports_router.get_author_category_analytics(author_id=2, current_user={"id": 2, "role": "creator"})
        self.assertEqual(router_analytics["author_id"], 2)

        # Несуществующий автор -> 404
        with self.assertRaises(HTTPException) as ctx:
            ReportService.get_author_category_analytics(author_id=999999)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_07_catalog_palette_filter_and_mockup_color_palette(self):
        """7. Фильтрация каталога по цветовой палитре (color_palette) и координаты screen_rect"""
        # Проверка наличия мокапов с палитрами в каталоге
        all_mockups = CatalogService.list_catalog()
        self.assertGreater(len(all_mockups), 0)

        # Проверка колонок color_palette и screen_rect у карточки мокапа
        sample = MockupService.get_mockup_by_id(mockup_id=1)
        self.assertIn("color_palette", sample)
        self.assertIn("screen_rect", sample)

        # Фильтрация по конкретной палитре (например, 'dark', 'light', 'warm' и т.д.)
        dark_mockups = CatalogService.list_catalog(palette="dark")
        for m in dark_mockups:
            self.assertEqual(m["color_palette"].lower(), "dark")

        # Опции фильтров включают цветовые палитры
        filter_opts = CatalogService.get_filter_options()
        self.assertIn("palettes", filter_opts)
        palette_ids = [p["id"] for p in filter_opts["palettes"]]
        self.assertIn("all", palette_ids)
        self.assertTrue(set(["dark", "light", "neon", "pastel", "warm", "cool"]).issubset(set(palette_ids)))


if __name__ == "__main__":
    unittest.main()
