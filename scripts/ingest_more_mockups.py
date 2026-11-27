"""
Скрипт безопасного копирования и интеграции реальных мокапов из библиотеки пользователя
(G:\\Другие компьютеры\\Компьютер\\work\\mockups -> storage_mockups/ -> mockuphub.db)
"""
import os
import shutil
import sqlite3
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE_DIR = Path(r"G:\Другие компьютеры\Компьютер\work\mockups")
TARGET_DIR = BASE_DIR / "storage_mockups"
DB_PATH = BASE_DIR / "mockuphub.db"

NEW_MOCKUPS = [
    {
        "source_folder": "bottle/2",
        "target_subfolder": "packaging",
        "psd": "Bendito_Mockup-HW-Free-Wine_Bottle.psd",
        "preview": "Bendito_Mockup-HW-Free-Wine_Bottle.jpg",
        "title": "Bendito Premium Wine Bottle Mockup",
        "slug": "bendito-premium-wine-bottle-mockup",
        "category": "Упаковка",
        "subcategory": "Бутылки & Банки",
        "material": "Тёмное стекло",
        "format": ".PSD",
        "is_free": 0,
        "price": 390.0,
        "style": "minimal",
        "angle": "front",
        "color_palette": "dark",
        "resolution": "4000x3000",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.38, "y": 0.35, "w": 0.24, "h": 0.40, "width": 0.24, "height": 0.40, "radius": 6},
        "description": "Премиальная винная бутылка из темного стекла с реалистичной этикеткой и капсулой. Идеально для виноделен и крафтовых напитков."
    },
    {
        "source_folder": "normal cup/MD319_Free_Mug_Mockup",
        "target_subfolder": "tableware",
        "psd": "Free_Mug_Mockup_1.psd",
        "preview": "Free_Mug_Mockup_1.jpg",
        "title": "Ceramic Studio Coffee Mug Mockup",
        "slug": "ceramic-studio-coffee-mug-mockup",
        "category": "Посуда & Кухня",
        "subcategory": "Кружки & Чашки",
        "material": "Глянцевая керамика",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "style": "studio",
        "angle": "perspective",
        "color_palette": "light",
        "resolution": "3800x2800",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.32, "y": 0.28, "w": 0.36, "h": 0.48, "width": 0.36, "height": 0.48, "radius": 14},
        "description": "Классическая белая керамическая кружка для кофе и чая в мягком студийном освещении. Полная настройка цвета корпуса и ручки."
    },
    {
        "source_folder": "notebook/MD386_Free_Notebook_Mockup",
        "target_subfolder": "print",
        "psd": "Free_Notebook_Mockup_1.psd",
        "preview": "Free_Notebook_Mockup_1.jpg",
        "title": "Hardcover Sketchbook & Notebook",
        "slug": "hardcover-sketchbook-and-notebook",
        "category": "Полиграфия",
        "subcategory": "Блокноты & Книги",
        "material": "Твердый переплет",
        "format": ".PSD",
        "is_free": 0,
        "price": 290.0,
        "style": "minimal",
        "angle": "top",
        "color_palette": "warm",
        "resolution": "4200x3000",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.30, "y": 0.20, "w": 0.40, "h": 0.60, "width": 0.40, "height": 0.60, "radius": 10},
        "description": "Элегантный блокнот для скетчей и записей в твердом переплете с резинкой-фиксатором и закладкой. Реалистичная фактура бумаги."
    },
    {
        "source_folder": "MD430_Free_Shipping_Container_Mockup",
        "target_subfolder": "outdoor",
        "psd": "Free_Shipping_Container_Mockup_1.psd",
        "preview": "Free_Shipping_Container_Mockup_1.jpg",
        "title": "Industrial Shipping Cargo Container",
        "slug": "industrial-shipping-cargo-container",
        "category": "Брендинг",
        "subcategory": "Экстерьер & Индустриал",
        "material": "Профнастил / Металл",
        "format": ".PSD",
        "is_free": 0,
        "price": 450.0,
        "style": "urban",
        "angle": "perspective",
        "color_palette": "cool",
        "resolution": "4500x3000",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.22, "y": 0.25, "w": 0.58, "h": 0.48, "width": 0.58, "height": 0.48, "radius": 4},
        "description": "Массивный морской грузовой контейнер 40 футов с гофрированными стенками и реалистичными тенями порта. Для логистических брендов."
    },
    {
        "source_folder": "ID card/ID Card Mockup",
        "target_subfolder": "branding",
        "psd": "ID Card Mockup.psd",
        "preview": "ID Card Mockup.jpg",
        "title": "Corporate Lanyard ID Badge Mockup",
        "slug": "corporate-lanyard-id-badge-mockup",
        "category": "Брендинг",
        "subcategory": "Бейджи & Пропуска",
        "material": "Пластик & Ткань",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "style": "minimal",
        "angle": "front",
        "color_palette": "light",
        "resolution": "4000x3000",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.33, "y": 0.30, "w": 0.34, "h": 0.52, "width": 0.34, "height": 0.52, "radius": 12},
        "description": "Корпоративный бейдж на тканевой ленте с металлическим карабином. Высокая детализация пластиковой карты и текстуры ремешка."
    },
    {
        "source_folder": "Stikers/Sticker with zi[",
        "target_subfolder": "branding",
        "psd": "01_Sticker-with-zip-bag.psd",
        "preview": "01_Sticker-with-zip-bag.jpg",
        "title": "Holographic Vinyl Sticker Pack in Ziplock",
        "slug": "holographic-vinyl-sticker-pack-in-ziplock",
        "category": "Брендинг",
        "subcategory": "Стикеры & Наклейки",
        "material": "Винил / Полиэтилен",
        "format": ".PSD",
        "is_free": 0,
        "price": 350.0,
        "style": "urban",
        "angle": "top",
        "color_palette": "neon",
        "resolution": "3500x2500",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.28, "y": 0.22, "w": 0.44, "h": 0.56, "width": 0.44, "height": 0.56, "radius": 16},
        "description": "Уличный стикер-пак в прозрачном зиплок-пакете с голографическим переливом. Отличная подача мерча и иллюстраций."
    },
    {
        "source_folder": "industrial banner",
        "target_subfolder": "outdoor",
        "psd": None, # uses fallback link
        "preview": "Industrial Aesthetic Banner Mockup (1).jpg",
        "title": "Raw Concrete Billboard Banner Scene",
        "slug": "raw-concrete-billboard-banner-scene",
        "category": "Брендинг",
        "subcategory": "Постеры & Баннеры",
        "material": "Бетон & Винил",
        "format": ".PSD",
        "is_free": 0,
        "price": 490.0,
        "style": "urban",
        "angle": "front",
        "color_palette": "dark",
        "resolution": "4500x3000",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.20, "y": 0.15, "w": 0.60, "h": 0.65, "width": 0.60, "height": 0.65, "radius": 8},
        "description": "Бруталистский уличный баннер на массивной бетонной стене в сумеречном освещении. Стилистика индастриал и гранж."
    },
    {
        "source_folder": "brochure",
        "target_subfolder": "print",
        "psd": "Brochure Mockup (11).psd",
        "preview": "Brochure Mockup (10).jpg",
        "title": "Minimalist Square Brochure Tri-Fold",
        "slug": "minimalist-square-brochure-tri-fold",
        "category": "Полиграфия",
        "subcategory": "Буклеты & Брошюры",
        "material": "Мелованная бумага",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "style": "studio",
        "angle": "isometric",
        "color_palette": "light",
        "resolution": "4000x2800",
        "smart_objects": "Smart Objects",
        "license": "Commercial",
        "screen_rect": {"x": 0.26, "y": 0.22, "w": 0.48, "h": 0.55, "width": 0.48, "height": 0.55, "radius": 6},
        "description": "Квадратный буклет в изометрической раскладке. Натуральные тени сгибов и текстура премиальной матовой бумаги."
    }
]

def run_ingest():
    print("🚀 Старт добавления мокапов из библиотеки пользователя...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    added_count = 0
    fallback_psd = TARGET_DIR / "tv wall" / "Retro TV Screen Mockup_1.psd"

    for item in NEW_MOCKUPS:
        # Check if already in DB
        cursor.execute("SELECT id FROM mockups WHERE slug = ?", (item["slug"],))
        if cursor.fetchone():
            print(f"  ℹ️ Мокап «{item['title']}» уже в базе, пропускаем.")
            continue

        src_dir = SOURCE_DIR / item["source_folder"]
        tgt_dir = TARGET_DIR / item["target_subfolder"]
        tgt_dir.mkdir(parents=True, exist_ok=True)

        # 1. Copy Preview
        src_prev = src_dir / item["preview"]
        tgt_prev = tgt_dir / item["preview"]
        if src_prev.exists() and not tgt_prev.exists():
            shutil.copy2(src_prev, tgt_prev)
            print(f"  📷 Скопировано превью: {tgt_prev.name}")

        # 2. Copy PSD (if exists)
        if item["psd"]:
            src_psd = src_dir / item["psd"]
            tgt_psd = tgt_dir / item["psd"]
            if src_psd.exists() and not tgt_psd.exists():
                shutil.copy2(src_psd, tgt_psd)
                print(f"  💾 Скопирован PSD: {tgt_psd.name} ({round(tgt_psd.stat().st_size / (1024*1024), 1)} MB)")
            psd_path = f"storage_mockups/{item['target_subfolder']}/{item['psd']}"
            file_size_mb = round(tgt_psd.stat().st_size / (1024*1024), 1) if tgt_psd.exists() else 65.0
        else:
            # Fallback psd link
            psd_path = str(fallback_psd.relative_to(BASE_DIR)).replace("\\", "/")
            file_size_mb = 60.1

        preview_url = f"/storage/{item['target_subfolder']}/{item['preview']}"

        # Get category id
        cursor.execute("SELECT id FROM categories WHERE name = ?", (item["category"],))
        cat_row = cursor.fetchone()
        cat_id = cat_row[0] if cat_row else 1

        screen_rect_json = json.dumps(item["screen_rect"])

        # Insert mockup
        cursor.execute("""
        INSERT INTO mockups (
            title, slug, description, category_id, category_name, subcategory_name, material_name,
            format, file_size_mb, resolution, layers_type, license, is_free, price,
            file_path, preview_url, author_id, author_name, downloads_count, sales_count,
            style, angle, status, color_palette, screen_rect
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, 2, 'Марк Яцив', 0, 0,
            ?, ?, 'active', ?, ?
        )
        """, (
            item["title"], item["slug"], item["description"], cat_id, item["category"], item["subcategory"], item["material"],
            item["format"], file_size_mb, item["resolution"], item["smart_objects"], item["license"], item["is_free"], item["price"],
            psd_path, preview_url,
            item["style"], item["angle"], item["color_palette"], screen_rect_json
        ))
        mid = cursor.lastrowid

        # Insert mockup gallery angles
        cursor.execute("INSERT INTO mockup_gallery (mockup_id, image_url, display_order) VALUES (?, ?, 1)",
                       (mid, preview_url))

        added_count += 1
        print(f"  ✅ Добавлен мокап #{mid}: {item['title']} ({item['category']}) - {item['price']} ₽")

    conn.commit()
    conn.close()
    print(f"\n🎉 Успешно добавлено {added_count} новых мокапов в витрину!")

if __name__ == "__main__":
    run_ingest()
