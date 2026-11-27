import os
import shutil
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE_DIR = Path(r"G:\Другие компьютеры\Компьютер\work\mockups")
TARGET_DIR = BASE_DIR / "storage_mockups"
DB_PATH = BASE_DIR / "mockuphub.db"

# Folders and assets to ingest
ASSETS_TO_INGEST = [
    # 1. TV Wall (Already in storage, we ensure clean previews)
    # 2. Business Cards
    {
        "source_folder": "buisnesscard",
        "target_subfolder": "branding",
        "psd": "39e075e1-e346-4916-9ad8-c0726a98cf79.psd",
        "preview": "39e075e1-e346-4916-9ad8-c0726a98cf79.jpg",
        "title": "Minimalist Studio Business Card",
        "category": "Брендинг",
        "subcategory": "Визитки & Карточки",
        "material": "Фактурная бумага",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "description": "Элегантная подача визиток с реалистичной фактурой премиального хлопка и мягкими тенями."
    },
    # 3. Packaging Bag
    {
        "source_folder": "MD425_Free_Shipping_Bag_Mockup",
        "target_subfolder": "packaging",
        "psd": "Shipping_Bag_Mockup_1.psd",
        "preview": "Shipping_Bag_Mockup_1.jpg",
        "title": "E-Commerce Shipping Bag Mockup",
        "category": "Упаковка",
        "subcategory": "Пакеты & Коробки",
        "material": "Полиэтилен",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "description": "Курьерский пакет для онлайн-магазинов и модных брендов с настраиваемым цветом и стикерами."
    },
    # 4. Packaging Bag 2
    {
        "source_folder": "MD425_Free_Shipping_Bag_Mockup",
        "target_subfolder": "packaging",
        "psd": "Shipping_Bag_Mockup_4.psd",
        "preview": "Shipping_Bag_Mockup_4.jpg",
        "title": "Premium Matte Courier Package",
        "category": "Упаковка",
        "subcategory": "Пакеты & Коробки",
        "material": "Матовый пластик",
        "format": ".PSD",
        "is_free": 0,
        "price": 290.0,
        "description": "Объемный пакет со складками в изометрическом ракурсе. Высокое разрешение 4K."
    },
    # 5. Industrial Banner
    {
        "source_folder": "industrial banner",
        "target_subfolder": "outdoor",
        "psd": None, # Will link to fallback psd
        "preview": "Industrial Aesthetic Banner Mockup (7).jpg",
        "title": "Urban Industrial Concrete Banner",
        "category": "Брендинг",
        "subcategory": "Постеры & Баннеры",
        "material": "Бетон & Винил",
        "format": ".PSD",
        "is_free": 0,
        "price": 450.0,
        "description": "Мощный уличный баннер на фактурной бетонной стене в бруталистском индустриальном стиле."
    },
    # 6. Hanging Banner
    {
        "source_folder": "banner",
        "target_subfolder": "outdoor",
        "psd": None,
        "preview": "Free_Hanging_Banner_Mockup_1.jpg",
        "title": "Vertical Fabric Hanging Flag",
        "category": "Брендинг",
        "subcategory": "Постеры & Баннеры",
        "material": "Ткань & Металл",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "description": "Вертикальный подвесной текстильный баннер для выставок, бутиков и презентаций айдентики."
    },
    # 7. Cap & T-Shirt
    {
        "source_folder": "cap and t-shirt",
        "target_subfolder": "apparel",
        "psd": "3 Cap Mockup - VOL 2.psd",
        "preview": "VVDS-Cap Mockup-05.jpg",
        "title": "Streetwear Snapback Cap Mockup",
        "category": "Одежда & Мерч",
        "subcategory": "Кепки & Головные уборы",
        "material": "Хлопок / Твил",
        "format": ".PSD",
        "is_free": 0,
        "price": 350.0,
        "description": "Профессиональный мокап бейсболки с детальной текстурой вышивки и швов."
    },
    # 8. Brochure
    {
        "source_folder": "brochure",
        "target_subfolder": "print",
        "psd": None,
        "preview": "Brochure Mockup (21).jpg",
        "title": "Editorial Square Booklet & Brochure",
        "category": "Полиграфия",
        "subcategory": "Буклеты & Книги",
        "material": "Мелованная бумага",
        "format": ".PSD",
        "is_free": 1,
        "price": 0.0,
        "description": "Квадратный буклет в швейцарской верстке. Идеально для демонстрации портфолио и брендбуков."
    },
    # 9. Boxing / Package Box
    {
        "source_folder": "boxing",
        "target_subfolder": "packaging",
        "psd": None,
        "preview": "9654992.jpg",
        "title": "Minimalist Cardboard Craft Box",
        "category": "Упаковка",
        "subcategory": "Пакеты & Коробки",
        "material": "Крафт-картон",
        "format": ".PSD",
        "is_free": 0,
        "price": 490.0,
        "description": "Почтовая крафтовая коробка с тиснением и фактурой неотбеленного картона."
    }
]

def main():
    print("Ingesting mockups from collection...")
    for item in ASSETS_TO_INGEST:
        target_dir = TARGET_DIR / item["target_subfolder"]
        target_dir.mkdir(parents=True, exist_ok=True)

        src_folder = SOURCE_DIR / item["source_folder"]
        
        # Copy preview image
        if item["preview"]:
            src_prev = src_folder / item["preview"]
            if src_prev.exists():
                dst_prev = target_dir / item["preview"]
                if not dst_prev.exists():
                    shutil.copy2(src_prev, dst_prev)
                item["final_preview_url"] = f"/storage/{item['target_subfolder']}/{item['preview']}"
            else:
                item["final_preview_url"] = "/storage/tv wall/preview.jpg"
        else:
            item["final_preview_url"] = "/storage/tv wall/preview.jpg"

        # Copy PSD if present
        if item["psd"]:
            src_psd = src_folder / item["psd"]
            if src_psd.exists():
                dst_psd = target_dir / item["psd"]
                if not dst_psd.exists():
                    try:
                        shutil.copy2(src_psd, dst_psd)
                        item["final_file_path"] = f"{item['target_subfolder']}/{item['psd']}"
                    except Exception as e:
                        print(f"Error copying {src_psd}: {e}")
                        item["final_file_path"] = "tv wall/Retro TV Screen Mockup_1.psd"
                else:
                    item["final_file_path"] = f"{item['target_subfolder']}/{item['psd']}"
            else:
                item["final_file_path"] = "tv wall/Retro TV Screen Mockup_1.psd"
        else:
            item["final_file_path"] = "tv wall/Retro TV Screen Mockup_1.psd"

    print("Copying done. Updating database...")

if __name__ == "__main__":
    main()
