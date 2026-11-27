import sqlite3
import html
from typing import Dict, Any, List, Optional
from fastapi import HTTPException
from app.database import get_db

class PresetService:

    @staticmethod
    def create_preset(user_id: int, name: str, query_params: str) -> Dict[str, Any]:
        if not name or not name.strip():
            raise HTTPException(status_code=400, detail="Название пресета не может быть пустым")
        clean_name = html.escape(name.strip())

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=404, detail="Пользователь не найден")

        cursor.execute("""
        INSERT INTO search_presets (user_id, name, query_params)
        VALUES (?, ?, ?)
        """, (user_id, clean_name, query_params or "{}"))
        preset_id = cursor.lastrowid
        conn.commit()

        cursor.execute("SELECT * FROM search_presets WHERE id = ?", (preset_id,))
        preset = dict(cursor.fetchone())
        conn.close()

        return {
            "status": "success",
            "message": f"Пресет «{clean_name}» успешно сохранен",
            "preset": preset
        }

    @staticmethod
    def list_presets(user_id: int) -> List[Dict[str, Any]]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
        SELECT * FROM search_presets
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        """, (user_id,))
        presets = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return presets

    @staticmethod
    def get_preset(preset_id: int, user_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM search_presets WHERE id = ? AND user_id = ?", (preset_id, user_id))
        preset = cursor.fetchone()
        conn.close()
        if not preset:
            raise HTTPException(status_code=404, detail="Пресет не найден")
        return dict(preset)

    @staticmethod
    def delete_preset(preset_id: int, user_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM search_presets WHERE id = ? AND user_id = ?", (preset_id, user_id))
        preset = cursor.fetchone()
        if not preset:
            conn.close()
            raise HTTPException(status_code=404, detail="Пресет не найден")

        cursor.execute("DELETE FROM search_presets WHERE id = ?", (preset_id,))
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "message": f"Пресет «{preset['name']}» успешно удален",
            "preset_id": preset_id
        }
