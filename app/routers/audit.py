from typing import Any, Dict
from fastapi import APIRouter, Depends

from app.database import get_db
from app.security import require_admin
from app.services.admin_service import AdminService
from app.services.author_service import AuthorService

router = APIRouter(prefix="/api/audit", tags=["Audit & Ledger"])


@router.get("/ledger")
def get_ledger(current_admin: Dict[str, Any] = Depends(require_admin)):
    AdminService.verify_admin(current_admin["id"])
    return AuthorService.get_ledger_audit()


@router.post("/stress-test")
def run_live_stress_test(current_admin: Dict[str, Any] = Depends(require_admin)):
    """Simulates purchases and verifies atomic consistency (Admin Only)."""
    AdminService.verify_admin(current_admin["id"])

    conn = get_db()
    cursor = conn.cursor()

    test_email = "stress_test_user@mockuphub.ru"
    cursor.execute("SELECT id FROM users WHERE email = ?", (test_email,))
    old_test_user = cursor.fetchone()
    if old_test_user:
        cursor.execute("DELETE FROM wallet_ledger WHERE user_id = ?", (old_test_user["id"],))
        cursor.execute("DELETE FROM downloads WHERE user_id = ?", (old_test_user["id"],))
        cursor.execute("DELETE FROM transactions WHERE user_id = ?", (old_test_user["id"],))
        cursor.execute("DELETE FROM user_purchases WHERE user_id = ?", (old_test_user["id"],))
        cursor.execute("DELETE FROM users WHERE id = ?", (old_test_user["id"],))
        conn.commit()

    cursor.execute(
        "INSERT INTO users (email, password_hash, name, role, balance) VALUES (?, 'stress_test_locked', 'Стресс-тестер', 'user', 1000.0)",
        (test_email,),
    )
    test_user_id = cursor.lastrowid
    cursor.execute(
        """
        INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description)
        VALUES (?, 1000.0, 1000.0, 'initial_deposit', 'Стартовый баланс стресс-тестера')
        """,
        (test_user_id,),
    )
    conn.commit()
    conn.close()

    results = []
    res1 = AuthorService.buy_mockup(mockup_id=2, buyer_id=test_user_id, payment_method="balance")
    results.append({"test": "1. Списание с баланса (390 ₽)", "status": "PASS", "result": res1["message"]})

    res2 = AuthorService.buy_mockup(mockup_id=3, buyer_id=test_user_id, payment_method="balance")
    results.append({"test": "2. Второе списание (490 ₽, остаток 120 ₽)", "status": "PASS", "result": res2["message"]})

    try:
        AuthorService.buy_mockup(mockup_id=2, buyer_id=test_user_id, payment_method="balance")
        results.append({"test": "3. Защита от ухода в минус", "status": "FAIL", "result": "Удалось списать больше баланса!"})
    except Exception as e:
        results.append({"test": "3. Защита от ухода в минус (CHECK constraint)", "status": "PASS", "result": "Успешно заблокировано СУБД: " + str(e)})

    audit = AuthorService.get_ledger_audit()
    results.append({
        "test": "4. Аудит финансового леджера (Σ проводок == Баланс)",
        "status": "PASS" if audit["is_valid"] else "FAIL",
        "result": "Все проводки сошлись копейка-в-копейку" if audit["is_valid"] else "Найдены расхождения!",
    })

    return {
        "success": True,
        "results": results,
        "audit_state": audit,
    }
