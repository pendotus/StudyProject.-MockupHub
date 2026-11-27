import unittest
import sqlite3
import time
import html
from fastapi import HTTPException

from app.database import get_db, init_db
from app.services.promocode_service import PromocodeService
from app.services.preset_service import PresetService
from app.services.recommendation_service import RecommendationService
from app.services.report_service import ReportService
from app.services.cart_service import CartService
from app.services.catalog_service import CatalogService
from app.services.author_service import AuthorService
from app.services.auth_service import AuthService
from app.models import (
    PromocodeValidateRequest,
    PromocodeCreateRequest,
    SearchPresetCreateRequest,
    CartItemAdd,
    CartCheckout,
    UserProfileUpdate
)
from app.routers import promocodes as promo_router
from app.routers import presets as preset_router
from app.routers import reports as report_router
from app.routers import catalog as catalog_router
from app.routers import mockups as mockup_router


class TestVersion3Backend(unittest.TestCase):
    """
    Тестовый набор для бэкенда Версии 3.0:
    1. Валидация промокодов (процентные VOLKOW100, MOCKUP20 и фиксированные STUDENT500)
    2. Защита от повторного использования промокода одним и тем же пользователем
    3. Чекаут корзины с промокодом и сохранение финансовой целостности леджера
    4. CRUD сохраненных пресетов поиска (Search Presets)
    5. Рекомендательная система похожих мокапов (Recommendation Service)
    6. Выгрузка CSV отчета продаж автора с UTF-8 BOM и разделителем ';'
    7. Аналитика продаж автора по категориям, подкатегориям и палитрам
    8. Фильтрация каталога по цветовой палитре (Color Palette)
    9. Расширенные поля профиля автора (banner_url, bio, featured_mockup_ids)
    10. Проверка работы FastAPI роутеров V3
    """

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)
        cls.created_user_ids = []
        cls.created_mockup_ids = []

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
            cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
            cursor.execute("DELETE FROM users WHERE id = ?", (uid,))

        for mid in cls.created_mockup_ids:
            cursor.execute("DELETE FROM mockup_gallery WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM mockup_reviews WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM cart_items WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM user_purchases WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM transactions WHERE mockup_id = ?", (mid,))
            cursor.execute("DELETE FROM mockups WHERE id = ?", (mid,))

        conn.commit()
        conn.close()

    def _create_test_user(self, name_prefix: str, balance: float = 1000.0) -> int:
        conn = get_db()
        cursor = conn.cursor()
        ts = int(time.time() * 1000)
        cursor.execute("""
        INSERT INTO users (email, password_hash, name, role, balance, created_at)
        VALUES (?, 'hashed_test_pass', ?, 'user', ?, datetime('now'))
        """, (f"{name_prefix}_{ts}@test.ru", f"Пользователь {name_prefix}_{ts}", balance))
        uid = cursor.lastrowid

        if balance > 0:
            cursor.execute("""
            INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, reference_id, description)
            VALUES (?, ?, ?, 'initial_deposit', ?, 'Тестовый депозит')
            """, (uid, balance, balance, f"setup_{ts}"))

        conn.commit()
        conn.close()
        self.created_user_ids.append(uid)
        return uid

    def test_01_promocode_validation_percent(self):
        """Проверка процентных промокодов VOLKOW100 (100%) и MOCKUP20 (20%)."""
        uid = self._create_test_user("promo_pct", balance=500.0)

        # VOLKOW100 - 100% скидка
        res_100 = PromocodeService.validate_and_apply("volkow100", uid, cart_total=1200.0)
        self.assertEqual(res_100["status"], "valid")
        self.assertEqual(res_100["discount_applied"], 1200.0)
        self.assertEqual(res_100["final_total"], 0.0)

        # MOCKUP20 - 20% скидка
        res_20 = PromocodeService.validate_and_apply("MOCKUP20", uid, cart_total=1000.0)
        self.assertEqual(res_20["status"], "valid")
        self.assertEqual(res_20["discount_applied"], 200.0)
        self.assertEqual(res_20["final_total"], 800.0)

    def test_02_promocode_validation_fixed(self):
        """Проверка фиксированного промокода STUDENT500 (500 ₽)."""
        uid = self._create_test_user("promo_fix", balance=500.0)

        # Сумма корзины больше номинала
        res = PromocodeService.validate_and_apply("STUDENT500", uid, cart_total=1200.0)
        self.assertEqual(res["status"], "valid")
        self.assertEqual(res["discount_applied"], 500.0)
        self.assertEqual(res["final_total"], 700.0)

        # Сумма корзины меньше номинала скидки (скидка не может превышать сумму корзины)
        res_small = PromocodeService.validate_and_apply("STUDENT500", uid, cart_total=300.0)
        self.assertEqual(res_small["status"], "valid")
        self.assertEqual(res_small["discount_applied"], 300.0)
        self.assertEqual(res_small["final_total"], 0.0)

    def test_03_promocode_invalid_and_inactive(self):
        """Проверка обработки некорректных и несуществующих промокодов."""
        uid = self._create_test_user("promo_inv", balance=100.0)

        # Пустой промокод
        with self.assertRaises(HTTPException) as ctx:
            PromocodeService.validate_and_apply("", uid, 100.0)
        self.assertEqual(ctx.exception.status_code, 400)

        # Несуществующий промокод
        with self.assertRaises(HTTPException) as ctx2:
            PromocodeService.validate_and_apply("NONEXISTENT999", uid, 100.0)
        self.assertEqual(ctx2.exception.status_code, 404)

    def test_04_cart_checkout_with_promocode_volkow100(self):
        """
        Чекаут корзины с промокодом VOLKOW100 (100% скидка):
        - Покупатель с 0 баланса может оформить бесплатный заказ
        - Баланс покупателя остается 0 (не уходит в минус)
        - Покупка фиксируется в user_purchases
        - Финансовый леджер остается математически сбалансированным
        """
        buyer_id = self._create_test_user("zero_buyer", balance=0.0)

        # Добавляем платный мокап в корзину (например, id=1, цена 500 ₽)
        CartService.add_to_cart(buyer_id, 1)

        # Оформляем заказ со 100% скидкой VOLKOW100
        checkout_res = CartService.checkout(
            user_id=buyer_id,
            payment_method="balance",
            promo_code="VOLKOW100"
        )

        self.assertEqual(checkout_res["status"], "success")
        self.assertEqual(checkout_res["total_paid"], 0.0)
        self.assertIn("VOLKOW100", checkout_res.get("promo_code", ""))

        # Проверяем баланс покупателя
        user = AuthService.get_user_by_id(buyer_id)
        self.assertEqual(user["balance"], 0.0)

        # Проверяем, что мокап теперь в покупках
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM user_purchases WHERE user_id = ? AND mockup_id = 1", (buyer_id,))
        self.assertIsNotNone(cursor.fetchone())

        # Проверяем запись в погашениях промокода
        cursor.execute("""
        SELECT pr.id, p.code, pr.discount_applied 
        FROM promocode_redemptions pr 
        JOIN promocodes p ON pr.promo_id = p.id 
        WHERE pr.user_id = ?
        """, (buyer_id,))
        redemption = cursor.fetchone()
        self.assertIsNotNone(redemption)
        self.assertEqual(redemption["code"], "VOLKOW100")
        conn.close()

        # Проверяем аудит леджера
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], "Леджер должен оставаться математически согласованным")

    def test_05_cart_checkout_with_promocode_double_use_forbidden(self):
        """Повторное использование одного и того же промокода тем же пользователем запрещено (400)."""
        buyer_id = self._create_test_user("repeat_buyer", balance=1000.0)

        # Первое применение - успешно
        CartService.add_to_cart(buyer_id, 1)
        res1 = CartService.checkout(buyer_id, promo_code="MOCKUP20")
        self.assertEqual(res1["status"], "success")

        # Второе применение того же промокода - ошибка 400
        CartService.add_to_cart(buyer_id, 2)
        with self.assertRaises(HTTPException) as ctx:
            CartService.checkout(buyer_id, promo_code="MOCKUP20")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("уже использовали", ctx.exception.detail)

    def test_06_search_presets_crud(self):
        """Полный жизненный цикл сохраненных поисковых фильтров (Presets CRUD)."""
        uid = self._create_test_user("preset_user", balance=0.0)

        # 1. Create preset
        create_res = PresetService.create_preset(
            user_id=uid,
            name="<script>Мой айфон</script>",
            query_params='{"category": "smartphones", "style": "minimal", "palette": "dark"}'
        )
        self.assertEqual(create_res["status"], "success")
        preset_id = create_res["preset"]["id"]
        # Проверяем экранирование названия
        self.assertNotIn("<script>", create_res["preset"]["name"])
        self.assertIn("&lt;script&gt;", create_res["preset"]["name"])

        # 2. List presets
        presets = PresetService.list_presets(uid)
        self.assertEqual(len(presets), 1)
        self.assertEqual(presets[0]["id"], preset_id)

        # 3. Get single preset
        preset = PresetService.get_preset(preset_id, uid)
        self.assertEqual(preset["id"], preset_id)
        self.assertIn("smartphones", preset["query_params"])

        # 4. Delete preset
        del_res = PresetService.delete_preset(preset_id, uid)
        self.assertEqual(del_res["status"], "success")

        # Проверяем, что список пуст
        self.assertEqual(len(PresetService.list_presets(uid)), 0)

    def test_07_recommendations_similar_mockups(self):
        """Проверка рекомендаций похожих мокапов: релевантность, обогащенные поля и исключение себя."""
        # Мокап 1 - iPhone 16 Pro (Смартфоны, dark, minimal)
        similar = RecommendationService.get_similar_mockups(mockup_id=1, limit=4)
        self.assertTrue(len(similar) > 0)
        self.assertLessEqual(len(similar), 4)

        # Ни один из рекомендуемых мокапов не должен быть самим собой
        for m in similar:
            self.assertNotEqual(m["id"], 1)
            # Проверяем наличие всех необходимых фронтенду полей
            self.assertIn("gallery", m)
            self.assertIn("average_rating", m)
            self.assertIn("reviews_count", m)
            self.assertIn("author_username", m)

    def test_08_author_sales_csv_export(self):
        """Выгрузка отчета продаж автора в CSV: UTF-8 BOM, точка с запятой, корректные колонки."""
        # Автор 2 (Студия Артемия)
        csv_text = ReportService.export_author_sales_csv(author_id=2)

        # Проверяем UTF-8 BOM
        self.assertTrue(csv_text.startswith('\ufeff'), "CSV должен начинаться с UTF-8 BOM для корректного открытия в Excel")

        lines = csv_text.strip().split("\r\n")
        header = lines[0].replace('\ufeff', '')
        columns = header.split(";")
        expected_cols = ["id", "date", "mockup_title", "buyer", "price", "platform_fee_20", "author_royalty", "status"]
        self.assertEqual(columns, expected_cols)

    def test_09_author_category_analytics(self):
        """Получение детальной аналитики продаж автора по категориям, подкатегориям и палитрам."""
        analytics = ReportService.get_author_category_analytics(author_id=2)

        self.assertEqual(analytics["author_id"], 2)
        self.assertIn("summary", analytics)
        summary = analytics["summary"]
        self.assertIn("total_sales_count", summary)
        self.assertIn("total_author_earnings", summary)
        self.assertIn("total_gross_volume", summary)
        self.assertIn("average_order_value", summary)

        self.assertIn("by_category", analytics)
        self.assertIn("by_subcategory", analytics)
        self.assertIn("by_color_palette", analytics)

    def test_10_catalog_color_palette_filtering(self):
        """Фильтрация каталога по цветовой палитре (dark, light, neon, pastel, warm, cool)."""
        options = CatalogService.get_filter_options()
        self.assertIn("palettes", options)
        palette_ids = [p["id"] for p in options["palettes"]]
        self.assertIn("dark", palette_ids)
        self.assertIn("neon", palette_ids)

        # Выбираем мокапы с палитрой dark
        dark_items = CatalogService.list_catalog(palette="dark")
        self.assertTrue(len(dark_items) > 0)
        for item in dark_items:
            self.assertEqual(item.get("color_palette"), "dark")

    def test_11_user_v3_profile_fields(self):
        """Проверка расширенных полей профиля автора: banner_url, bio, featured_mockup_ids."""
        uid = self._create_test_user("v3_profile", balance=0.0)

        # Обновляем профиль с новыми полями
        updated = AuthService.update_profile(
            user_id=uid,
            bio="Дизайнер мокапов высокого разрешения",
            banner_url="https://images.unsplash.com/photo-banner.jpg",
            featured_mockup_ids="[1, 2, 3]",
            social_telegram="@v3author"
        )

        self.assertEqual(updated["bio"], "Дизайнер мокапов высокого разрешения")
        self.assertEqual(updated["banner_url"], "https://images.unsplash.com/photo-banner.jpg")
        self.assertEqual(updated["featured_mockup_ids"], "[1, 2, 3]")

        # Проверяем публичный профиль автора
        public_prof = AuthorService.get_public_author_profile(uid)
        self.assertEqual(public_prof["author"]["bio"], "Дизайнер мокапов высокого разрешения")
        self.assertEqual(public_prof["author"]["banner_url"], "https://images.unsplash.com/photo-banner.jpg")
        self.assertEqual(public_prof["author"]["featured_mockup_ids"], "[1, 2, 3]")

    def test_12_fastapi_endpoints_v3(self):
        """Прямой вызов обработчиков роутеров V3 для проверки сигнатур и валидации."""
        uid = self._create_test_user("router_test", balance=200.0)

        # 1. Promocodes Router
        mock_user = {"id": uid, "role": "user"}
        valid_res = promo_router.validate_promocode(
            PromocodeValidateRequest(code="VOLKOW100", user_id=uid, cart_total=500.0),
            current_user=mock_user
        )
        self.assertEqual(valid_res["status"], "valid")

        all_promos = promo_router.list_promocodes()
        self.assertTrue(len(all_promos) >= 3)

        # 2. Presets Router
        preset = preset_router.create_preset(
            SearchPresetCreateRequest(user_id=uid, name="Роутер Тест", query_params='{"style": "retro"}'),
            current_user=mock_user
        )
        pid = preset["preset"]["id"]
        p_list = preset_router.list_presets(current_user=mock_user)
        self.assertTrue(len(p_list) >= 1)

        p_get = preset_router.get_preset(preset_id=pid, current_user=mock_user)
        self.assertEqual(p_get["id"], pid)

        p_del = preset_router.delete_preset(preset_id=pid, current_user=mock_user)
        self.assertEqual(p_del["status"], "success")

        # 3. Reports Router
        mock_author = {"id": 2, "role": "creator"}
        csv_resp = report_router.export_author_sales_csv(author_id=2, current_user=mock_author)
        self.assertEqual(csv_resp.media_type, "text/csv; charset=utf-8")
        self.assertIn("author_2_sales_report.csv", csv_resp.headers["Content-Disposition"])

        analytics_resp = report_router.get_author_category_analytics(author_id=2, current_user=mock_author)
        self.assertEqual(analytics_resp["author_id"], 2)


if __name__ == '__main__':
    unittest.main()
