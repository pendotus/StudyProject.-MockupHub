from typing import Optional, List
from fastapi import APIRouter, Query
from app.services.catalog_service import CatalogService
from app.services.mockup_service import MockupService
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/api/catalog", tags=["Catalog"])

@router.get("")
@router.get("/")
def list_catalog(
    query: Optional[str] = Query(None, description="Поисковый запрос"),
    category: Optional[str] = Query(None, description="Категория или подкатегория"),
    format: Optional[str] = Query(None, description="Формат (.PSD, .FIG)"),
    price_type: Optional[str] = Query("all", description="free, paid, all"),
    style: Optional[str] = Query(None, description="Стиль: minimal, retro, studio, urban"),
    angle: Optional[str] = Query(None, description="Ракурс: front, top, isometric, perspective"),
    palette: Optional[str] = Query(None, description="Цветовая палитра: dark, light, neon, pastel, warm, cool"),
    sort: Optional[str] = Query("popular", description="Сортировка: popular, newest, price_asc, price_desc")
):
    return CatalogService.list_catalog(
        query=query if isinstance(query, str) else None,
        category=category if isinstance(category, str) else None,
        format_filter=format if isinstance(format, str) else None,
        price_type=price_type if isinstance(price_type, str) else "all",
        style=style if isinstance(style, str) else None,
        angle=angle if isinstance(angle, str) else None,
        palette=palette if isinstance(palette, str) else None,
        sort=sort if isinstance(sort, str) else "popular"
    )

@router.get("/filters")
def get_filter_options():
    return CatalogService.get_filter_options()

@router.get("/{mockup_id}")
def get_catalog_item(mockup_id: int):
    return MockupService.get_mockup_by_id(mockup_id)

@router.get("/{mockup_id}/similar")
def get_similar_catalog_items(mockup_id: int, limit: int = Query(4, ge=1, le=20, description="Количество похожих мокапов")):
    lim = limit if isinstance(limit, int) else 4
    return RecommendationService.get_similar_mockups(mockup_id=mockup_id, limit=lim)
