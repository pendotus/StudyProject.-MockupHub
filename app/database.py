import json
import sqlite3
from typing import Any, Dict, List

from app.config import DB_PATH
from app.crypto import hash_password


# Verified Google Drive direct download mapping for all 20 official mockups
OFFICIAL_GDRIVE_MOCKUPS = [
    {
        "title": "Retro TV Screen Mockup #1",
        "slug": "retro-tv-screen-mockup-1",
        "description": "Оригинальный винтажный экран телевизора с аутентичной кинескопной сеткой, эффектом выпуклого стекла и смарт-слоями для мгновенной подстановки артов.",
        "category": "Электроника",
        "subcategory": "Телевизоры & Экраны",
        "material": "Пластик / Кинескоп",
        "format": ".PSD",
        "size_mb": 57.3,
        "resolution": "4000 × 3000 px (300 DPI)",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 1,
        "price": 0.0,
        "file_path": "tv wall/Retro TV Screen Mockup_1.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1oeGwKia4kfIVpVOt1nXFoEmRm_FgYbvd",
        "preview_url": "/storage/tv wall/preview.jpg",
        "author": "mark",
        "downloads": 124,
        "sales": 0,
        "style": "retro",
        "angle": "front",
        "palette": "retro",
        "screen_rect": {"x": 0.28, "y": 0.25, "w": 0.44, "h": 0.46, "width": 0.44, "height": 0.46, "radius": 10},
    },
    {
        "title": "001 TV Wall Exhibition Stage",
        "slug": "001-tv-wall-exhibition-stage",
        "description": "Мультиэкранная видеостена в галерейном минималистичном пространстве. Идеально для демонстрации медиа-арта, презентации брендинга и масштабных инсталляций.",
        "category": "Электроника",
        "subcategory": "Телевизоры & Экраны",
        "material": "Алюминий & Стекло",
        "format": ".PSD",
        "size_mb": 126.5,
        "resolution": "3840 × 2160 px (4K UHD)",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 390.0,
        "file_path": "tv wall/001.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=16wghjd1RnY74DVISBtI6MNkQQb0gad96",
        "preview_url": "/storage/tv wall/preview_001.jpg",
        "author": "mark",
        "downloads": 58,
        "sales": 14,
        "style": "studio",
        "angle": "front",
        "palette": "dark",
        "screen_rect": {"x": 0.22, "y": 0.20, "w": 0.56, "h": 0.52, "width": 0.56, "height": 0.52, "radius": 8},
    },
    {
        "title": "002 TV Wall Alternative Perspective",
        "slug": "002-tv-wall-alternative-perspective",
        "description": "Динамичный ракурс выставочной видеостены с глубокой перспективой и кинематографичным светом.",
        "category": "Электроника",
        "subcategory": "Телевизоры & Экраны",
        "material": "Алюминий & Стекло",
        "format": ".PSD",
        "size_mb": 150.3,
        "resolution": "3840 × 2160 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 490.0,
        "file_path": "tv wall/002.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1XBM2_Np7cGstA7cuM_l8sbmlXOf7hWhs",
        "preview_url": "/storage/tv wall/preview_002.jpg",
        "author": "mark",
        "downloads": 36,
        "sales": 9,
        "style": "studio",
        "angle": "perspective",
        "palette": "dark",
        "screen_rect": {"x": 0.24, "y": 0.22, "w": 0.52, "h": 0.50, "width": 0.52, "height": 0.50, "radius": 8},
    },
    {
        "title": "003 TV Wall Panoramic Master Scene",
        "slug": "003-tv-wall-panoramic-master-scene",
        "description": "Широкоугольный панорамный ракурс ТВ-стены сверхвысокой детализации с реалистичной физикой отражений.",
        "category": "Электроника",
        "subcategory": "Телевизоры & Экраны",
        "material": "Алюминий & Стекло",
        "format": ".PSD",
        "size_mb": 255.7,
        "resolution": "5000 × 3500 px (300 DPI)",
        "layers_type": "Smart Objects High-Res",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 590.0,
        "file_path": "tv wall/003.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1p3mpFBeds84RvXioLCDJoQp7BEIX7rsw",
        "preview_url": "/storage/tv wall/preview_003.jpg",
        "author": "mark",
        "downloads": 27,
        "sales": 6,
        "style": "studio",
        "angle": "perspective",
        "palette": "dark",
        "screen_rect": {"x": 0.20, "y": 0.18, "w": 0.60, "h": 0.55, "width": 0.60, "height": 0.55, "radius": 8},
    },
    {
        "title": "E-Commerce Courier Shipping Bag",
        "slug": "ecommerce-courier-shipping-bag",
        "description": "Курьерский упаковочный пакет для модных брендов и интернет-магазинов с реалистичными складками и смарт-слоем.",
        "category": "Упаковка",
        "subcategory": "Пакеты & Коробки",
        "material": "Полиэтилен",
        "format": ".PSD",
        "size_mb": 58.3,
        "resolution": "4000 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 1,
        "price": 0.0,
        "file_path": "packaging/Shipping_Bag_Mockup_1.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1L-1D6Jb2zOvNUOJQ6wTqDc9e4JwnMXET",
        "preview_url": "/storage/packaging/Shipping_Bag_Mockup_1.jpg",
        "author": "mark",
        "downloads": 92,
        "sales": 0,
        "style": "minimal",
        "angle": "front",
        "palette": "light",
        "screen_rect": {"x": 0.28, "y": 0.25, "w": 0.44, "h": 0.50, "width": 0.44, "height": 0.50, "radius": 14},
    },
    {
        "title": "Premium Matte Courier Package #4",
        "slug": "premium-matte-courier-package-4",
        "description": "Объемный курьерский пакет в изометрии с матовой текстурой и реалистичным пластиковым клапаном.",
        "category": "Упаковка",
        "subcategory": "Пакеты & Коробки",
        "material": "Полиэтилен",
        "format": ".PSD",
        "size_mb": 131.6,
        "resolution": "4500 × 3500 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 320.0,
        "file_path": "packaging/Shipping_Bag_Mockup_4.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1XjCaJg2hboz6Qkw9pLafF51XahAPL6VV",
        "preview_url": "/storage/packaging/Shipping_Bag_Mockup_4.jpg",
        "author": "mark",
        "downloads": 44,
        "sales": 11,
        "style": "minimal",
        "angle": "isometric",
        "palette": "light",
        "screen_rect": {"x": 0.26, "y": 0.24, "w": 0.48, "h": 0.52, "width": 0.48, "height": 0.52, "radius": 12},
    },
    {
        "title": "Minimalist Cardboard Craft Box",
        "slug": "minimalist-cardboard-craft-box",
        "description": "Почтовая крафтовая коробка с тиснением и фактурой неотбеленного картона.",
        "category": "Упаковка",
        "subcategory": "Пакеты & Коробки",
        "material": "Картон",
        "format": ".PSD",
        "size_mb": 556.2,
        "resolution": "3800 × 2800 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 490.0,
        "file_path": "packaging/Cardboard_Craft_Box_9654990.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1dii5klc-ckn9vif-tXGq1kzmpAHjERZ0",
        "preview_url": "/storage/packaging/9654992.jpg",
        "author": "admin",
        "downloads": 31,
        "sales": 7,
        "style": "minimal",
        "angle": "top",
        "palette": "warm",
        "screen_rect": {"x": 0.28, "y": 0.25, "w": 0.44, "h": 0.48, "width": 0.44, "height": 0.48, "radius": 8},
    },
    {
        "title": "Minimalist Studio Business Card",
        "slug": "minimalist-studio-business-card",
        "description": "Элегантная подача визиток с фактурой премиального хлопкового картона, двойным тиснением и мягкими тенями.",
        "category": "Брендинг",
        "subcategory": "Визитки & Карточки",
        "material": "Хлопковая бумага",
        "format": ".PSD",
        "size_mb": 153.7,
        "resolution": "4000 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 1,
        "price": 0.0,
        "file_path": "branding/39e075e1-e346-4916-9ad8-c0726a98cf79.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1__ac_OKdh0Von6TixsV0AzL7Jkr_3eEY",
        "preview_url": "/storage/branding/39e075e1-e346-4916-9ad8-c0726a98cf79.jpg",
        "author": "mark",
        "downloads": 115,
        "sales": 0,
        "style": "minimal",
        "angle": "top",
        "palette": "light",
        "screen_rect": {"x": 0.25, "y": 0.28, "w": 0.50, "h": 0.44, "width": 0.50, "height": 0.44, "radius": 6},
    },
    {
        "title": "Urban Concrete Aesthetic Banner",
        "slug": "urban-concrete-aesthetic-banner",
        "description": "Мощный уличный баннер на фактурной бетонной стене в бруталистском швейцарском стиле.",
        "category": "Брендинг",
        "subcategory": "Постеры & Баннеры",
        "material": "Бетон & Винил",
        "format": ".PSD",
        "size_mb": 222.5,
        "resolution": "4500 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 450.0,
        "file_path": "outdoor/Industrial Aesthetic Banner Mockup (7).psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1_JvS7jaGuanZ3zJNejc1UQA_pgNO7bap",
        "preview_url": "/storage/outdoor/Industrial Aesthetic Banner Mockup (7).jpg",
        "author": "admin",
        "downloads": 41,
        "sales": 10,
        "style": "urban",
        "angle": "front",
        "palette": "dark",
        "screen_rect": {"x": 0.22, "y": 0.18, "w": 0.56, "h": 0.62, "width": 0.56, "height": 0.62, "radius": 8},
    },
    {
        "title": "Vertical Fabric Hanging Flag",
        "slug": "vertical-fabric-hanging-flag",
        "description": "Вертикальный подвесной текстильный баннер для выставок, бутиков и презентаций айдентики.",
        "category": "Брендинг",
        "subcategory": "Постеры & Баннеры",
        "material": "Ткань & Металл",
        "format": ".PSD",
        "size_mb": 60.6,
        "resolution": "3600 × 2700 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 1,
        "price": 0.0,
        "file_path": "outdoor/Free_Hanging_Banner_Mockup_1.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1VZcpSRF54fWFxpBuhxuSOTKPEM6hla1y",
        "preview_url": "/storage/outdoor/Free_Hanging_Banner_Mockup_1.jpg",
        "author": "mark",
        "downloads": 78,
        "sales": 0,
        "style": "urban",
        "angle": "front",
        "palette": "warm",
        "screen_rect": {"x": 0.32, "y": 0.15, "w": 0.36, "h": 0.68, "width": 0.36, "height": 0.68, "radius": 6},
    },
    {
        "title": "Streetwear Snapback Cap Mockup",
        "slug": "streetwear-snapback-cap-mockup",
        "description": "Профессиональный мокап бейсболки с детальной текстурой вышивки, козырька и швов.",
        "category": "Одежда & Мерч",
        "subcategory": "Кепки & Головные уборы",
        "material": "Хлопок / Твил",
        "format": ".PSD",
        "size_mb": 148.2,
        "resolution": "4000 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 0,
        "price": 350.0,
        "file_path": "apparel/3 Cap Mockup - VOL 2.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1Z2nQD_pygalSM33Jd4VDbVoNf1mJyVDq",
        "preview_url": "/storage/apparel/VVDS-Cap Mockup-05.jpg",
        "author": "mark",
        "downloads": 53,
        "sales": 12,
        "style": "urban",
        "angle": "perspective",
        "palette": "neon",
        "screen_rect": {"x": 0.32, "y": 0.28, "w": 0.36, "h": 0.40, "width": 0.36, "height": 0.40, "radius": 12},
    },
    {
        "title": "Editorial Square Booklet & Brochure",
        "slug": "editorial-square-booklet-brochure",
        "description": "Квадратный буклет в классической швейцарской верстке. Идеально для демонстрации брендбуков.",
        "category": "Полиграфия",
        "subcategory": "Буклеты & Книги",
        "material": "Мелованная бумага",
        "format": ".PSD",
        "size_mb": 34.6,
        "resolution": "3500 × 2500 px",
        "layers_type": "Smart Objects",
        "license": "Commercial & Personal",
        "is_free": 1,
        "price": 0.0,
        "file_path": "print/Brochure Mockup (21).psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1571NNBlEJqUFJdUzWcOxp_k9C_snuL8O",
        "preview_url": "/storage/print/Brochure Mockup (21).jpg",
        "author": "mark",
        "downloads": 67,
        "sales": 0,
        "style": "minimal",
        "angle": "isometric",
        "palette": "pastel",
        "screen_rect": {"x": 0.28, "y": 0.20, "w": 0.44, "h": 0.58, "width": 0.44, "height": 0.58, "radius": 8},
    },
    {
        "title": "Bendito Premium Wine Bottle Mockup",
        "slug": "bendito-premium-wine-bottle-mockup",
        "description": "Премиальная винная бутылка из темного стекла с реалистичной этикеткой и капсулой. Идеально для виноделен и крафтовых напитков.",
        "category": "Упаковка",
        "subcategory": "Бутылки & Банки",
        "material": "Стекло",
        "format": ".PSD",
        "size_mb": 91.0,
        "resolution": "4000 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 0,
        "price": 390.0,
        "file_path": "packaging/Bendito_Mockup-HW-Free-Wine_Bottle.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1hufH4RbSgTJaVJR_Wh6K4i76vcogGhuL",
        "preview_url": "/storage/packaging/Bendito_Mockup-HW-Free-Wine_Bottle.jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "minimal",
        "angle": "front",
        "palette": "dark",
        "screen_rect": {"x": 0.38, "y": 0.35, "w": 0.24, "h": 0.40, "width": 0.24, "height": 0.40, "radius": 6},
    },
    {
        "title": "Ceramic Studio Coffee Mug Mockup",
        "slug": "ceramic-studio-coffee-mug-mockup",
        "description": "Классическая белая керамическая кружка для кофе и чая в мягком студийном освещении. Полная настройка цвета корпуса и ручки.",
        "category": "Посуда & Кухня",
        "subcategory": "Кружки & Чашки",
        "material": "Глянцевая керамика",
        "format": ".PSD",
        "size_mb": 56.3,
        "resolution": "3800 × 2800 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 1,
        "price": 0.0,
        "file_path": "tableware/Free_Mug_Mockup_1.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1EpdyQgvejmf5pj9yyQBGTJFCDAjQMnii",
        "preview_url": "/storage/tableware/Free_Mug_Mockup_1.jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "studio",
        "angle": "perspective",
        "palette": "light",
        "screen_rect": {"x": 0.32, "y": 0.28, "w": 0.36, "h": 0.48, "width": 0.36, "height": 0.48, "radius": 14},
    },
    {
        "title": "Hardcover Sketchbook & Notebook",
        "slug": "hardcover-sketchbook-and-notebook",
        "description": "Элегантный блокнот для скетчей и записей в твердом переплете с резинкой-фиксатором и закладкой. Реалистичная фактура бумаги.",
        "category": "Полиграфия",
        "subcategory": "Блокноты & Книги",
        "material": "Твердый переплет",
        "format": ".PSD",
        "size_mb": 69.1,
        "resolution": "4200 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 0,
        "price": 290.0,
        "file_path": "print/Free_Notebook_Mockup_1.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1wFhe444LLmc-brDGAsFOqke6RinzQIFp",
        "preview_url": "/storage/print/Free_Notebook_Mockup_1.jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "minimal",
        "angle": "top",
        "palette": "warm",
        "screen_rect": {"x": 0.30, "y": 0.20, "w": 0.40, "h": 0.60, "width": 0.40, "height": 0.60, "radius": 10},
    },
    {
        "title": "Industrial Shipping Cargo Container",
        "slug": "industrial-shipping-cargo-container",
        "description": "Массивный морской грузовой контейнер 40 футов с гофрированными стенками и реалистичными тенями порта. Для логистических брендов.",
        "category": "Брендинг",
        "subcategory": "Экстерьер & Индустриал",
        "material": "Профнастил / Металл",
        "format": ".PSD",
        "size_mb": 59.5,
        "resolution": "4500 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 0,
        "price": 450.0,
        "file_path": "outdoor/Free_Shipping_Container_Mockup_1.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1-qFe8_vytmr51ihukgmRgdgW7HQFr1OC",
        "preview_url": "/storage/outdoor/Free_Shipping_Container_Mockup_1.jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "urban",
        "angle": "perspective",
        "palette": "cool",
        "screen_rect": {"x": 0.22, "y": 0.25, "w": 0.58, "h": 0.48, "width": 0.58, "height": 0.48, "radius": 4},
    },
    {
        "title": "Corporate Lanyard ID Badge Mockup",
        "slug": "corporate-lanyard-id-badge-mockup",
        "description": "Корпоративный бейдж на тканевой ленте с металлическим карабином. Высокая детализация пластиковой карты и текстуры ремешка.",
        "category": "Брендинг",
        "subcategory": "Бейджи & Пропуска",
        "material": "Пластик & Ткань",
        "format": ".PSD",
        "size_mb": 181.0,
        "resolution": "4000 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 1,
        "price": 0.0,
        "file_path": "branding/ID Card Mockup.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1C8Gdvu_Ri5IRlqZr339tw7fh0nXG7dY7",
        "preview_url": "/storage/branding/ID Card Mockup.jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "minimal",
        "angle": "front",
        "palette": "light",
        "screen_rect": {"x": 0.33, "y": 0.30, "w": 0.34, "h": 0.52, "width": 0.34, "height": 0.52, "radius": 12},
    },
    {
        "title": "Holographic Vinyl Sticker Pack in Ziplock",
        "slug": "holographic-vinyl-sticker-pack-in-ziplock",
        "description": "Уличный стикер-пак в прозрачном зиплок-пакете с голографическим переливом. Отличная подача мерча и иллюстраций.",
        "category": "Брендинг",
        "subcategory": "Стикеры & Наклейки",
        "material": "Винил / Полиэтилен",
        "format": ".PSD",
        "size_mb": 61.7,
        "resolution": "3500 × 2500 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 0,
        "price": 350.0,
        "file_path": "branding/01_Sticker-with-zip-bag.psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1JnkNMQxtTNelyilRWGYlMw-jDuCRI6PT",
        "preview_url": "/storage/branding/01_Sticker-with-zip-bag.jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "urban",
        "angle": "top",
        "palette": "neon",
        "screen_rect": {"x": 0.28, "y": 0.22, "w": 0.44, "h": 0.56, "width": 0.44, "height": 0.56, "radius": 16},
    },
    {
        "title": "Raw Concrete Billboard Banner Scene",
        "slug": "raw-concrete-billboard-banner-scene",
        "description": "Бруталистский уличный баннер на массивной бетонной стене в сумеречном освещении. Стилистика индастриал и гранж.",
        "category": "Брендинг",
        "subcategory": "Постеры & Баннеры",
        "material": "Бетон & Винил",
        "format": ".PSD",
        "size_mb": 147.6,
        "resolution": "4500 × 3000 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 0,
        "price": 490.0,
        "file_path": "outdoor/Industrial Aesthetic Banner Mockup (1).psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1p2V5YzkhxV097EA8XRgxk8kgLNYDwSaF",
        "preview_url": "/storage/outdoor/Industrial Aesthetic Banner Mockup (1).jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "urban",
        "angle": "front",
        "palette": "dark",
        "screen_rect": {"x": 0.20, "y": 0.15, "w": 0.60, "h": 0.65, "width": 0.60, "height": 0.65, "radius": 8},
    },
    {
        "title": "Minimalist Square Brochure Tri-Fold",
        "slug": "minimalist-square-brochure-tri-fold",
        "description": "Квадратный буклет в изометрической раскладке. Натуральные тени сгибов и текстура премиальной матовой бумаги.",
        "category": "Полиграфия",
        "subcategory": "Буклеты & Брошюры",
        "material": "Мелованная бумага",
        "format": ".PSD",
        "size_mb": 166.2,
        "resolution": "4000 × 2800 px",
        "layers_type": "Smart Objects",
        "license": "Commercial",
        "is_free": 1,
        "price": 0.0,
        "file_path": "print/Brochure Mockup (11).psd",
        "external_download_url": "https://drive.google.com/uc?export=download&id=1cO8cwua0fghrm3BKnd8o2_rDx6tF3HFt",
        "preview_url": "/storage/print/Brochure Mockup (10).jpg",
        "author": "mark",
        "downloads": 0,
        "sales": 0,
        "style": "studio",
        "angle": "isometric",
        "palette": "light",
        "screen_rect": {"x": 0.26, "y": 0.22, "w": 0.48, "h": 0.55, "width": 0.48, "height": 0.55, "radius": 6},
    },
]


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = DELETE;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    return conn


def init_db(force_reseed: bool = False):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    cursor = conn.cursor()

    if force_reseed:
        cursor.execute("PRAGMA foreign_keys = OFF;")
        cursor.execute("DROP TABLE IF EXISTS search_presets")
        cursor.execute("DROP TABLE IF EXISTS promocode_redemptions")
        cursor.execute("DROP TABLE IF EXISTS promocodes")
        cursor.execute("DROP TABLE IF EXISTS mockup_gallery")
        cursor.execute("DROP TABLE IF EXISTS mockup_reviews")
        cursor.execute("DROP TABLE IF EXISTS user_purchases")
        cursor.execute("DROP TABLE IF EXISTS cart_items")
        cursor.execute("DROP TABLE IF EXISTS wallet_ledger")
        cursor.execute("DROP TABLE IF EXISTS downloads")
        cursor.execute("DROP TABLE IF EXISTS transactions")
        cursor.execute("DROP TABLE IF EXISTS payouts")
        cursor.execute("DROP TABLE IF EXISTS mockups")
        cursor.execute("DROP TABLE IF EXISTS categories")
        cursor.execute("DROP TABLE IF EXISTS users")
        cursor.execute("PRAGMA foreign_keys = ON;")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        balance REAL NOT NULL DEFAULT 0.0 CHECK (balance >= 0.0),
        avatar_url TEXT,
        social_telegram TEXT,
        social_behance TEXT,
        social_dribbble TEXT,
        banner_url TEXT,
        bio TEXT,
        featured_mockup_ids TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        slug TEXT NOT NULL,
        parent_id INTEGER,
        level INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY (parent_id) REFERENCES categories (id) ON DELETE RESTRICT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mockups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        slug TEXT NOT NULL,
        description TEXT NOT NULL,
        category_id INTEGER NOT NULL,
        category_name TEXT NOT NULL,
        subcategory_name TEXT NOT NULL,
        material_name TEXT NOT NULL,
        format TEXT NOT NULL,
        file_size_mb REAL NOT NULL,
        resolution TEXT NOT NULL,
        layers_type TEXT NOT NULL,
        license TEXT NOT NULL,
        is_free INTEGER NOT NULL DEFAULT 1,
        price REAL NOT NULL DEFAULT 0.0,
        file_path TEXT NOT NULL,
        external_download_url TEXT,
        preview_url TEXT NOT NULL,
        author_id INTEGER NOT NULL,
        author_name TEXT NOT NULL,
        downloads_count INTEGER NOT NULL DEFAULT 0,
        sales_count INTEGER NOT NULL DEFAULT 0,
        style TEXT NOT NULL DEFAULT 'minimal',
        angle TEXT NOT NULL DEFAULT 'front',
        color_palette TEXT NOT NULL DEFAULT 'dark',
        screen_rect TEXT,
        status TEXT NOT NULL DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE RESTRICT,
        FOREIGN KEY (author_id) REFERENCES users (id) ON DELETE RESTRICT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS downloads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        mockup_id INTEGER NOT NULL,
        user_email TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (mockup_id) REFERENCES mockups (id) ON DELETE RESTRICT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        mockup_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        platform_fee REAL NOT NULL,
        author_amount REAL NOT NULL,
        payment_method TEXT DEFAULT 'card',
        status TEXT NOT NULL DEFAULT 'completed',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (mockup_id) REFERENCES mockups (id) ON DELETE RESTRICT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS payouts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        author_id INTEGER NOT NULL,
        amount REAL NOT NULL CHECK (amount > 0),
        payment_details TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (author_id) REFERENCES users (id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wallet_ledger (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        balance_after REAL NOT NULL,
        operation_type TEXT NOT NULL,
        reference_id INTEGER,
        description TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        mockup_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, mockup_id),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (mockup_id) REFERENCES mockups (id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_purchases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        mockup_id INTEGER NOT NULL,
        price_paid REAL NOT NULL DEFAULT 0.0,
        payment_method TEXT DEFAULT 'balance',
        transaction_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, mockup_id),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (mockup_id) REFERENCES mockups (id) ON DELETE CASCADE,
        FOREIGN KEY (transaction_id) REFERENCES transactions (id) ON DELETE SET NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mockup_reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mockup_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        user_name TEXT NOT NULL,
        rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
        comment TEXT NOT NULL,
        author_reply TEXT,
        author_reply_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (mockup_id) REFERENCES mockups (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mockup_gallery (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mockup_id INTEGER NOT NULL,
        image_url TEXT NOT NULL,
        display_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (mockup_id) REFERENCES mockups (id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS promocodes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        discount_type TEXT NOT NULL CHECK(discount_type IN ('percent', 'fixed')),
        discount_value REAL NOT NULL CHECK(discount_value >= 0),
        max_uses INTEGER NOT NULL DEFAULT 1000,
        current_uses INTEGER NOT NULL DEFAULT 0,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS promocode_redemptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        promo_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        discount_applied REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (promo_id) REFERENCES promocodes(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS search_presets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        query_params TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    initial_promocodes = [
        ("VOLKOW100", "percent", 100.0, 1000),
        ("MOCKUP20", "percent", 20.0, 500),
        ("STUDENT500", "fixed", 500.0, 200),
    ]
    cursor.executemany(
        """
        INSERT OR IGNORE INTO promocodes (code, discount_type, discount_value, max_uses, current_uses, is_active)
        VALUES (?, ?, ?, ?, 0, 1)
        """,
        initial_promocodes,
    )

    # Migrations for existing instances
    cursor.execute("PRAGMA table_info(mockups);")
    mockup_cols = [r[1] for r in cursor.fetchall()]
    if "style" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN style TEXT DEFAULT 'minimal';")
    if "angle" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN angle TEXT DEFAULT 'front';")
    if "status" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN status TEXT NOT NULL DEFAULT 'active';")
    if "color_palette" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN color_palette TEXT DEFAULT 'dark';")
    if "screen_rect" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN screen_rect TEXT;")
    if "external_download_url" not in mockup_cols:
        cursor.execute("ALTER TABLE mockups ADD COLUMN external_download_url TEXT;")

    cursor.execute("PRAGMA table_info(users);")
    user_cols = [r[1] for r in cursor.fetchall()]
    if "social_telegram" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN social_telegram TEXT;")
    if "social_behance" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN social_behance TEXT;")
    if "social_dribbble" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN social_dribbble TEXT;")
    if "banner_url" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN banner_url TEXT;")
    if "bio" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN bio TEXT;")
    if "featured_mockup_ids" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN featured_mockup_ids TEXT;")

    conn.commit()

    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        seed_full_catalog(cursor, conn)

    conn.close()


def seed_full_catalog(cursor: sqlite3.Cursor, conn: sqlite3.Connection):
    # 1. Seed initial demo accounts with strong PBKDF2-HMAC-SHA256 hashes (NEVER plain text)
    users_data = [
        ("admin@mockuphub.ru", hash_password("admin123"), "Главный Администратор", "admin", 50000.0),
        ("author@mockuphub.ru", hash_password("demo123"), "Марк Яцив", "creator", 5000.0),
        ("designer@example.com", hash_password("demo123"), "Артём Дизайнер", "user", 1500.0),
    ]
    cursor.executemany(
        """
        INSERT INTO users (email, password_hash, name, role, balance)
        VALUES (?, ?, ?, ?, ?)
        """,
        users_data,
    )
    admin_id, mark_id, designer_id = 1, 2, 3

    cursor.execute(
        "INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, ?, ?, 'initial_deposit', 'Стартовый баланс администратора')",
        (admin_id, 50000.0, 50000.0),
    )
    cursor.execute(
        "INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, ?, ?, 'initial_deposit', 'Стартовый баланс автора Марка')",
        (mark_id, 5000.0, 5000.0),
    )
    cursor.execute(
        "INSERT INTO wallet_ledger (user_id, amount, balance_after, operation_type, description) VALUES (?, ?, ?, 'initial_deposit', 'Стартовый баланс покупателя Артёма')",
        (designer_id, 1500.0, 1500.0),
    )

    # 2. Strict 3-level Categories Tree
    categories_spec = [
        ("Электроника", "electronics", [
            ("Телевизоры & Экраны", "tv-screens", ["Пластик / Кинескоп", "Алюминий & Стекло", "OLED"]),
            ("Ноутбуки", "laptops", ["Алюминий", "Матовый пластик", "Стекло"]),
            ("Смартфоны", "smartphones", ["Алюминий", "Керамика", "Стекло"]),
        ]),
        ("Упаковка", "packaging", [
            ("Пакеты & Коробки", "bags-boxes", ["Крафт-бумага", "Полиэтилен", "Картон"]),
            ("Бутылки & Банки", "bottles-cans", ["Стекло", "Алюминий", "Пластик"]),
        ]),
        ("Брендинг", "branding", [
            ("Визитки & Карточки", "business-cards", ["Хлопковая бумага", "Крафт", "Тиснение"]),
            ("Постеры & Баннеры", "posters", ["Бетон & Винил", "Ткань & Металл", "Постерная бумага"]),
            ("Бейджи & Пропуска", "badges", ["Пластик & Ткань"]),
            ("Стикеры & Наклейки", "stickers", ["Винил / Полиэтилен"]),
            ("Экстерьер & Индустриал", "industrial", ["Профнастил / Металл"]),
        ]),
        ("Одежда & Мерч", "apparel", [
            ("Кепки & Головные уборы", "caps", ["Хлопок / Твил", "Полиэстер"]),
            ("Футболки & Худи", "apparel-items", ["Органический хлопок", "Флис"]),
        ]),
        ("Полиграфия", "print", [
            ("Буклеты & Книги", "booklets", ["Мелованная бумага", "Твердый переплет", "Soft Touch"]),
            ("Блокноты & Книги", "notebooks", ["Твердый переплет"]),
            ("Буклеты & Брошюры", "brochures", ["Мелованная бумага"]),
        ]),
        ("Посуда & Кухня", "tableware", [
            ("Кружки & Чашки", "mugs", ["Глянцевая керамика", "Матовая керамика"]),
        ]),
    ]

    cat_id_map: Dict[str, int] = {}
    for cat_name, cat_slug, subcats in categories_spec:
        cursor.execute("INSERT INTO categories (name, slug, parent_id, level) VALUES (?, ?, NULL, 1)", (cat_name, cat_slug))
        c_id = cursor.lastrowid
        cat_id_map[cat_name] = c_id

        for sub_name, sub_slug, materials in subcats:
            cursor.execute("INSERT INTO categories (name, slug, parent_id, level) VALUES (?, ?, ?, 2)", (sub_name, sub_slug, c_id))
            sub_id = cursor.lastrowid
            cat_id_map[sub_name] = sub_id

            for mat_name in materials:
                mat_slug = mat_name.lower().replace(" ", "-").replace("/", "-")
                cursor.execute("INSERT INTO categories (name, slug, parent_id, level) VALUES (?, ?, ?, 3)", (mat_name, mat_slug, sub_id))

    # 3. Seed all 20 Mockups with Google Drive Download Links & Normalized Live Canvas Rects
    for item in OFFICIAL_GDRIVE_MOCKUPS:
        a_id = admin_id if item["author"] == "admin" else mark_id
        a_name = "Главный Администратор" if item["author"] == "admin" else "Марк Яцив"
        cursor.execute(
            """
            INSERT INTO mockups (
                title, slug, description, category_id, category_name, subcategory_name, material_name,
                format, file_size_mb, resolution, layers_type, license, is_free, price,
                file_path, external_download_url, preview_url, author_id, author_name,
                downloads_count, sales_count, style, angle, status, color_palette, screen_rect
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                item["title"],
                item["slug"],
                item["description"],
                cat_id_map.get(item["category"], 1),
                item["category"],
                item["subcategory"],
                item["material"],
                item["format"],
                item["size_mb"],
                item["resolution"],
                item["layers_type"],
                item["license"],
                item["is_free"],
                item["price"],
                item["file_path"],
                item["external_download_url"],
                item["preview_url"],
                a_id,
                a_name,
                item["downloads"],
                item["sales"],
                item["style"],
                item["angle"],
                item["palette"],
                json.dumps(item["screen_rect"]),
            ),
        )
        m_id = cursor.lastrowid
        cursor.execute(
            "INSERT INTO mockup_gallery (mockup_id, image_url, display_order) VALUES (?, ?, 1)",
            (m_id, item["preview_url"]),
        )

    conn.commit()
