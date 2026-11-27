import unittest
import sqlite3
import threading
import time
import hashlib
from fastapi import HTTPException
from app.database import get_db, init_db
from app.services.author_service import AuthorService
from app.services.admin_service import AdminService
from app.services.auth_service import AuthService

class TestSecurityAudit(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db(force_reseed=False)

    def test_01_payout_race_condition_double_spending(self):
        """1. Защита от Race Condition (Double Spending при параллельном выводе)"""
        conn = get_db()
        cursor = conn.cursor()
        test_email = f"race_payout_{time.time_ns()}@mockuphub.ru"
        cursor.execute("INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, 'hash', 'Автор Гонщик', 'creator', 2000.0)", (test_email,))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, 2000.0, 2000.0, 'initial_deposit', 'Стартовый баланс')", (user_id,))
        conn.commit()
        conn.close()

        successes = []
        errors = []

        def attempt_payout():
            try:
                res = AuthorService.request_payout(author_id=user_id, amount=2000.0, payment_details="4242 4242 4242 4242")
                successes.append(res)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=attempt_payout) for _ in range(5)]
        for t in threads: t.start()
        for t in threads: t.join()

        self.assertEqual(len(successes), 1, "Ровно 1 параллельная заявка на вывод должна быть одобрена")
        self.assertEqual(len(errors), 4, "Остальные 4 параллельные заявки должны быть отклонены")

        # Verify balance is strictly 0.0
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE id = ?", (user_id,))
        final_balance = cursor.fetchone()['balance']
        cursor.execute("DELETE FROM payouts WHERE author_id = ?", (user_id,))
        cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()
        self.assertEqual(final_balance, 0.0, "Баланс после вывода обязан быть 0.0 ₽, никакого овердрафта")

    def test_02_negative_and_zero_payout(self):
        """2. Попытка вывода отрицательной или нулевой суммы (Amount Tampering)"""
        # Negative amount
        with self.assertRaises(Exception, msg="Вывод отрицательной суммы обязан отклоняться"):
            AuthorService.request_payout(author_id=2, amount=-1000.0, payment_details="4242")

        # Zero amount
        with self.assertRaises(Exception, msg="Вывод нулевой суммы обязан отклоняться"):
            AuthorService.request_payout(author_id=2, amount=0.0, payment_details="4242")

    def test_03_overdraft_payout_protection(self):
        """3. Попытка вывода суммы больше, чем доступно на балансе (Overdraft)"""
        with self.assertRaises(HTTPException) as ctx:
            AuthorService.request_payout(author_id=2, amount=999999.0, payment_details="4242")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_04_rbac_admin_privilege_escalation(self):
        """4. Изоляция ролей: запрет доступа не-админам к админским методам"""
        with self.assertRaises(HTTPException) as ctx:
            AdminService.verify_admin(user_id=3) # Regular buyer
        self.assertEqual(ctx.exception.status_code, 403)

    def test_05_mass_assignment_registration(self):
        """5. Защита от Mass Assignment при регистрации"""
        test_email = f"mass_assign_{time.time_ns()}@mockuphub.ru"
        # Register user
        user = AuthService.register(email=test_email, password="password123", name="Хакер")
        self.assertEqual(user['role'], 'user', "Роль нового пользователя обязана быть 'user', не 'admin'")
        self.assertEqual(user['balance'], 1000.0, "Баланс нового пользователя обязан быть равен стандартному бонусу")
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (user['id'],))
        cursor.execute("DELETE FROM users WHERE id = ?", (user['id'],))
        conn.commit()
        conn.close()

    def test_06_sql_injection_defense(self):
        """6. Защита от SQL-инъекций в логине и выборках"""
        sqli_payload = "' OR '1'='1' --"
        with self.assertRaises(HTTPException) as ctx:
            AuthService.login(email=sqli_payload, password="any")
        self.assertEqual(ctx.exception.status_code, 401, "SQLi инъекция должна безопасно отклоняться как неверный логин")

    def test_07_email_case_normalization(self):
        """7. Защита от спуфинга через регистр Email"""
        with self.assertRaises(HTTPException) as ctx:
            AuthService.register(email="ADMIN@MOCKUPHUB.RU", password="123", name="Fake Admin")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_08_xss_sanitization_payment_details(self):
        """8. Санитайзинг реквизитов платежа против Stored XSS"""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, balance FROM users WHERE balance >= 100 LIMIT 1")
        u = cursor.fetchone()
        conn.close()

        xss_payload = "<script>alert('xss')</script>"
        res = AuthorService.request_payout(author_id=u['id'], amount=10.0, payment_details=xss_payload)
        
        # Verify sanitized in payouts table
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT payment_details FROM payouts WHERE id = ?", (res['payout_id'],))
        stored = cursor.fetchone()['payment_details']
        conn.close()
        
        # Check that script tags are escaped
        self.assertNotIn("<script>", stored, "Опасные теги <script> должны быть обезврежены")

    def test_09_password_hashing(self):
        """9. Криптографическое хэширование паролей (Не plain-text!)"""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE id = 1")
        pwd = cursor.fetchone()['password_hash']
        conn.close()
        # Must not be plain text 'admin123'
        self.assertNotEqual(pwd, "admin123", "Пароль в БД не должен храниться в открытом виде!")

    def test_10_double_entry_ledger_consistency(self):
        """10. Математическая непротиворечивость леджера двойной записи"""
        audit = AuthorService.get_ledger_audit()
        self.assertTrue(audit["is_valid"], f"Леджер должен быть идеально согласован: {audit['discrepancies']}")

if __name__ == '__main__':
    unittest.main()
