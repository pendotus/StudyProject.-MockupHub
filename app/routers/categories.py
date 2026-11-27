from fastapi import APIRouter
from app.database import get_db

router = APIRouter(prefix="/api/categories", tags=["Categories"])

@router.get("")
def get_categories_tree():
    conn = get_db()
    cursor = conn.cursor()

    # Get mockup counts grouped by category and subcategory
    cursor.execute("""
    SELECT category_name, subcategory_name, COUNT(*) as count 
    FROM mockups 
    WHERE status = 'active' 
    GROUP BY category_name, subcategory_name
    """)
    subcat_counts = {}
    cat_counts = {}
    for r in cursor.fetchall():
        c_name = r['category_name']
        s_name = r['subcategory_name']
        cnt = r['count']
        subcat_counts[s_name] = cnt
        cat_counts[c_name] = cat_counts.get(c_name, 0) + cnt

    cursor.execute("SELECT * FROM categories ORDER BY level, id")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    tree = []
    category_map = {}

    for row in rows:
        if row['level'] == 1:
            row['subcategories'] = []
            row['mockups_count'] = cat_counts.get(row['name'], 0)
            category_map[row['id']] = row
            tree.append(row)
        elif row['level'] == 2:
            row['materials'] = []
            row['mockups_count'] = subcat_counts.get(row['name'], 0)
            category_map[row['id']] = row
            parent = category_map.get(row['parent_id'])
            if parent:
                parent['subcategories'].append(row)
        elif row['level'] == 3:
            parent = category_map.get(row['parent_id'])
            if parent:
                parent['materials'].append(row)

    return {
        "tree": tree,
        "total_mockups": sum(cat_counts.values()),
        "counts": {
            "categories": cat_counts,
            "subcategories": subcat_counts
        }
    }
