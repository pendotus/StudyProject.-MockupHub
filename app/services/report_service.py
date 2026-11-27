import io
import csv
import sqlite3
from typing import Dict, Any, List, Optional
from fastapi import HTTPException
from fastapi.responses import Response
from app.database import get_db

class ReportService:

    @staticmethod
    def export_author_sales_csv(author_id: int) -> str:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name FROM users WHERE id = ?", (author_id,))
        author = cursor.fetchone()
        if not author:
            conn.close()
            raise HTTPException(status_code=404, detail="Автор не найден")

        cursor.execute("""
        SELECT 
            t.id,
            t.created_at as date,
            m.title as mockup_title,
            COALESCE(u.name, u.email, 'Покупатель') as buyer,
            t.amount as price,
            t.platform_fee as platform_fee_20,
            t.author_amount as author_royalty,
            t.status
        FROM transactions t
        JOIN mockups m ON t.mockup_id = m.id
        LEFT JOIN users u ON t.user_id = u.id
        WHERE m.author_id = ?
        ORDER BY t.created_at DESC, t.id DESC
        """, (author_id,))
        rows = cursor.fetchall()
        conn.close()

        # Build CSV with UTF-8 BOM (\ufeff)
        output = io.StringIO()
        output.write('\ufeff')
        writer = csv.writer(output, delimiter=';', lineterminator='\r\n')

        # Header row as requested: id, date, mockup_title, buyer, price, platform_fee_20, author_royalty, status
        writer.writerow(["id", "date", "mockup_title", "buyer", "price", "platform_fee_20", "author_royalty", "status"])

        for r in rows:
            writer.writerow([
                r["id"],
                r["date"],
                r["mockup_title"],
                r["buyer"],
                f"{r['price']:.2f}",
                f"{r['platform_fee_20']:.2f}",
                f"{r['author_royalty']:.2f}",
                r["status"]
            ])

        return output.getvalue()

    @staticmethod
    def get_author_category_analytics(author_id: int) -> Dict[str, Any]:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name FROM users WHERE id = ?", (author_id,))
        author = cursor.fetchone()
        if not author:
            conn.close()
            raise HTTPException(status_code=404, detail="Автор не найден")

        # 1. Category performance
        cursor.execute("""
        SELECT 
            m.category_name,
            COUNT(t.id) as sales_count,
            ROUND(COALESCE(SUM(t.author_amount), 0.0), 2) as author_revenue,
            ROUND(COALESCE(SUM(t.amount), 0.0), 2) as gross_volume
        FROM transactions t
        JOIN mockups m ON t.mockup_id = m.id
        WHERE m.author_id = ? AND t.status = 'completed'
        GROUP BY m.category_name
        ORDER BY author_revenue DESC
        """, (author_id,))
        categories = [dict(c) for c in cursor.fetchall()]

        # 2. Subcategory performance
        cursor.execute("""
        SELECT 
            m.category_name,
            m.subcategory_name,
            COUNT(t.id) as sales_count,
            ROUND(COALESCE(SUM(t.author_amount), 0.0), 2) as author_revenue
        FROM transactions t
        JOIN mockups m ON t.mockup_id = m.id
        WHERE m.author_id = ? AND t.status = 'completed'
        GROUP BY m.subcategory_name
        ORDER BY sales_count DESC
        """, (author_id,))
        subcategories = [dict(s) for s in cursor.fetchall()]

        # 3. Palette performance
        cursor.execute("""
        SELECT 
            COALESCE(m.color_palette, 'default') as palette,
            COUNT(t.id) as sales_count,
            ROUND(COALESCE(SUM(t.author_amount), 0.0), 2) as author_revenue
        FROM transactions t
        JOIN mockups m ON t.mockup_id = m.id
        WHERE m.author_id = ? AND t.status = 'completed'
        GROUP BY m.color_palette
        ORDER BY sales_count DESC
        """, (author_id,))
        palettes = [dict(p) for p in cursor.fetchall()]

        # 4. Totals summary
        cursor.execute("""
        SELECT 
            COUNT(t.id) as total_sales,
            ROUND(COALESCE(SUM(t.author_amount), 0.0), 2) as total_author_earnings,
            ROUND(COALESCE(SUM(t.amount), 0.0), 2) as total_gross_volume
        FROM transactions t
        JOIN mockups m ON t.mockup_id = m.id
        WHERE m.author_id = ? AND t.status = 'completed'
        """, (author_id,))
        totals = cursor.fetchone()

        total_sales = totals['total_sales'] or 0
        total_earnings = totals['total_author_earnings'] or 0.0
        total_gross = totals['total_gross_volume'] or 0.0
        aov = round(total_gross / total_sales, 2) if total_sales > 0 else 0.0

        conn.close()

        return {
            "author_id": author_id,
            "author_name": author['name'],
            "summary": {
                "total_sales_count": total_sales,
                "total_author_earnings": total_earnings,
                "total_gross_volume": total_gross,
                "average_order_value": aov
            },
            "by_category": categories,
            "by_subcategory": subcategories,
            "by_color_palette": palettes
        }
