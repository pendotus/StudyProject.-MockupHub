import unittest
import sqlite3
import threading
import time
from pathlib import Path

from app.config import DB_PATH
from app.database import get_db, init_db
from app.services.author_service import AuthorService

class TestDatabaseIntegrity(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Ensure clean initialized DB with ledger
        init_db(force_reseed=False)

    def test_01_persistence_across_connections(self):
        """Проверка персистентности: данные сохраняются на диске после закрытия коннекта"""
        conn1 = get_db()
        cursor1 = conn1.cursor()
        cursor1.execute("SELECT id, name, balance FROM users WHERE id = 1")
        admin = cursor1.fetchone()
        conn1.close() # Explicitly close

        # Open completely fresh connection
        conn2 = get_db()
        cursor2 = conn2.cursor()
        cursor2.execute("SELECT id, name, balance FROM users WHERE id = 1")
        admin_reopened = cursor2.fetchone()
        conn2.close()

        self.assertIsNotNone(admin)
        self.assertIsNotNone(admin_reopened)
        self.assertEqual(admin['balance'], admin_reopened['balance'], "Баланс должен точно сохраняться между подключениями")

    def test_02_negative_balance_check_constraint(self):
        """Проверка CHECK (balance >= 0): база данных на уровне ядра блокирует отрицательный баланс"""
        conn = get_db()
        cursor = conn.cursor()
        
        # Create temp user with 100 ₽
        cursor.execute("INSERT INTO users (email, password_hash, name, role, balance) VALUES ('test_chk@test.ru', '123', 'Тест Чек', 'user', 100.0)")
        user_id = cursor.lastrowid
        conn.commit()

        # Try to directly set negative balance
        with self.assertRaises(sqlite3.IntegrityError, msg="СУБД обязана выбросить IntegrityError при попытке увести баланс в минус"):
            cursor.execute("UPDATE users SET balance = -50.0 WHERE id = ?", (user_id,))
            conn.commit()

        # Clean up temporary test user so ledger balance stays 100% pure
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()

    def test_03_foreign_key_enforcement(self):
        """Проверка PRAGMA foreign_keys = ON: запрет сиротских записей в БД"""
        conn = get_db()
        cursor = conn.cursor()

        # Try to insert mockup with non-existent author_id = 99999
        with self.assertRaises(sqlite3.IntegrityError, msg="СУБД обязана заблокировать мокап с несуществующим автором"):
            cursor.execute("""
            INSERT INTO mockups (title, slug, description, category_id, category_name, subcategory_name, material_name,
                                format, file_size_mb, resolution, layers_type, license, is_free, price, file_path, preview_url,
                                author_id, author_name)
            VALUES ('Invalid Mock', 'inv', 'desc', 1, 'Cat', 'Sub', 'Mat', '.PSD', 10, 'res', 'layers', 'lic', 1, 0, 'f', 'p', 99999, 'Ghost')
            """)
            conn.commit()

        conn.close()

    def test_04_double_entry_ledger_consistency(self):
        """Проверка леджера: сумма всех проводок в wallet_ledger в точности равна балансу пользователей"""
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], f"Леджер должен быть математически согласован. Ошибки: {audit['discrepancies']}")
        self.assertEqual(len(audit["discrepancies"]), 0, "Не должно быть расхождений между леджером и балансом")

    def test_05_concurrent_race_condition_protection(self):
        """Проверка защиты от Double Spending: параллельные списания не уводят баланс в минус"""
        conn = get_db()
        cursor = conn.cursor()
        
        # User with 500 ₽ + corresponding ledger entry
        test_email = f"race_user_{time.time_ns()}@test.ru"
        cursor.execute("INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, '123', 'Гонщик', 'user', 500.0)", (test_email,))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, 500.0, 500.0, 'initial_deposit', 'Депозит для гонки')", (user_id,))
        conn.commit()
        conn.close()

        # Run 2 concurrent threads trying to spend 490 ₽ simultaneously
        successes = []
        errors = []

        def attempt_purchase():
            try:
                res = AuthorService.buy_mockup(mockup_id=3, buyer_id=user_id, payment_method="balance")
                successes.append(res)
            except Exception as e:
                errors.append(str(e))

        t1 = threading.Thread(target=attempt_purchase)
        t2 = threading.Thread(target=attempt_purchase)

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly 1 must succeed, and 1 must fail due to insufficient funds!
        self.assertEqual(len(successes), 1, "Ровно одна параллельная покупка должна пройти успешно")
        self.assertEqual(len(errors), 1, "Вторая параллельная покупка должна быть отклонена")

        # Verify balance is 10 ₽ (500 - 490), never negative!
        conn_check = get_db()
        cursor_check = conn_check.cursor()
        cursor_check.execute("SELECT balance FROM users WHERE id = ?", (user_id,))
        final_balance = cursor_check.fetchone()['balance']
        conn_check.close()

        self.assertAlmostEqual(final_balance, 10.0, places=2, msg="Итоговый остаток должен быть 10 ₽, баланс не может уйти в минус")

    def test_06_admin_access_control(self):
        """Проверка изоляции прав: админ-панель и аудит доступны только пользователям с role='admin'"""
        from fastapi import HTTPException
        from app.services.admin_service import AdminService

        # 1. Администратор (ID=1) - доступ разрешен
        try:
            AdminService.verify_admin(user_id=1)
        except Exception as e:
            self.fail(f"Администратор обязан иметь доступ к админ-панели: {e}")

        # 2. Автор / Студия (ID=2) - доступ строго запрещен (403 Forbidden)
        with self.assertRaises(HTTPException, msg="Обычный автор не имеет доступа к админке") as ctx:
            AdminService.verify_admin(user_id=2)
        self.assertEqual(ctx.exception.status_code, 403, "Код ошибки для не-админа должен быть 403")

        # 3. Покупатель (ID=3) - доступ строго запрещен (403 Forbidden)
        with self.assertRaises(HTTPException, msg="Покупатель не имеет доступа к админке") as ctx:
            AdminService.verify_admin(user_id=3)
        self.assertEqual(ctx.exception.status_code, 403, "Код ошибки для покупателя должен быть 403")

def run_tests():
    print("\n" + "="*70)
    print("  🧪 ЗАПУСК ТЕСТОВОГО СТЕНДА БАЗЫ ДАННЫХ MOCKUPHUB (СТРПО)")
    print("  📚 Преподаватель: Волков А.И. | Студент: Яцив Марк (1-МГ-2)")
    print("="*70 + "\n")

    suite = unittest.TestLoader().loadTestsFromTestCase(TestDatabaseIntegrity)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "-"*70)
    if result.wasSuccessful():
        print("  🎉 ВСЕ ТЕСТЫ ЦЕЛОСТНОСТИ БД И ЛЕДЖЕРА УСПЕШНО ПРОЙДЕНЫ! (100% OK)")
    else:
        print(f"  ❌ ОШИБКИ: {len(result.failures)} падений, {len(result.errors)} сбоев")
    print("-" * 70 + "\n")
    return result.wasSuccessful()

if __name__ == '__main__':
    run_tests()
