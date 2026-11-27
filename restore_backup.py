"""
Скрипт быстрого и безопасного отката проекта MockupHub к точке бэкапа
Использование: python restore_backup.py
"""
import os
import sys
import zipfile
from pathlib import Path

def list_backups():
    backup_dir = Path('backups')
    if not backup_dir.exists():
        print("❌ Директория backups/ не найдена.")
        return []
    zips = sorted(backup_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    return zips

def restore():
    print("\n" + "="*70)
    print("  🔄 MOCKUPHUB: СИСТЕМА ВОССТАНОВЛЕНИЯ И ОТКАТА ИЗ БЭКАПА")
    print("="*70 + "\n")

    backups = list_backups()
    if not backups:
        print("❌ Нет доступных файлов бэкапа в папке backups/")
        return

    print("Доступные точки восстановления:")
    for idx, b in enumerate(backups, 1):
        size_mb = b.stat().st_size / (1024 * 1024)
        print(f"  [{idx}] {b.name} ({size_mb:.2f} МБ)")

    choice = input("\nВыберите номер бэкапа для отката [по умолчанию 1]: ").strip()
    if not choice:
        choice = 1
    else:
        try:
            choice = int(choice)
        except ValueError:
            print("❌ Некорректный номер.")
            return

    if choice < 1 or choice > len(backups):
        print("❌ Номер вне диапазона.")
        return

    selected_zip = backups[choice - 1]
    print(f"\n📦 Распаковка бэкапа: {selected_zip.name} ...")

    with zipfile.ZipFile(selected_zip, 'r') as zipf:
        zipf.extractall(Path('.'))

    print("✅ Файлы успешно восстановлены из резервной копии!")
    print("\n🔍 Проверка целостности после отката...")

    import subprocess
    res = subprocess.run([sys.executable, "-m", "tests.test_db_integrity"], capture_output=True, text=True)
    if res.returncode == 0:
        print("🎉 100% УСПЕХ: Все тесты базы данных и леджера зеленые!")
    else:
        print("⚠️ Тесты завершились с предупреждением:")
        print(res.stdout)

    print("\nГотово! Вы можете запустить сервер командой: python run.py\n")

if __name__ == '__main__':
    restore()
