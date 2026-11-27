import unittest
import json
from pathlib import Path
from app.database import get_db
from app.config import BASE_DIR

class TestMockupsExtended(unittest.TestCase):

    def test_01_mockup_count(self):
        """Проверка общего количества мокапов в каталоге (минимум 20)"""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM mockups WHERE status = 'active'")
        count = cursor.fetchone()[0]
        conn.close()
        self.assertGreaterEqual(count, 20, "В каталоге должно быть как минимум 20 активных мокапов")

    def test_02_screen_rect_integrity(self):
        """Проверка валидности структуры screen_rect для Live Canvas примерки у всех мокапов"""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, screen_rect FROM mockups")
        rows = cursor.fetchall()
        conn.close()

        for row in rows:
            mid = row['id']
            title = row['title']
            rect_raw = row['screen_rect']
            self.assertIsNotNone(rect_raw, f"У мокапа #{mid} ({title}) отсутствует screen_rect")
            
            rect = json.loads(rect_raw)
            self.assertIn('x', rect, f"В screen_rect мокапа #{mid} отсутствует x")
            self.assertIn('y', rect, f"В screen_rect мокапа #{mid} отсутствует y")
            has_w = ('width' in rect) or ('w' in rect)
            has_h = ('height' in rect) or ('h' in rect)
            self.assertTrue(has_w, f"В screen_rect мокапа #{mid} отсутствует width/w")
            self.assertTrue(has_h, f"В screen_rect мокапа #{mid} отсутствует height/h")

    def test_03_preview_files_exist(self):
        """Проверка физического наличия файлов превью на диске"""
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, preview_url FROM mockups")
        rows = cursor.fetchall()
        conn.close()

        for row in rows:
            purl = row['preview_url']
            if purl.startswith('/storage/'):
                rel_path = purl.replace('/storage/', 'storage_mockups/')
                full_path = BASE_DIR / rel_path
                self.assertTrue(full_path.exists(), f"Файл превью {full_path} не существует для мокапа #{row['id']}")

if __name__ == '__main__':
    unittest.main()
