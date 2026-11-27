from typing import Any, Dict, Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse, RedirectResponse

from app.security import require_user
from app.services.author_service import AuthorService
from app.services.mockup_service import MockupService
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/api/mockups", tags=["Mockups"])


class BuyRequest(BaseModel):
    buyer_id: Optional[int] = None
    buyer_email: Optional[str] = None
    payment_method: str = "card"
    card_last4: str = "4242"


@router.get("")
def list_mockups(
    query: Optional[str] = Query(None, description="Поисковый запрос"),
    category: Optional[str] = Query(None, description="Категория или подкатегория"),
    format: Optional[str] = Query(None, description="Формат (.PSD, .FIG)"),
    price_type: Optional[str] = Query("all", description="free, paid, all"),
    style: Optional[str] = Query(None, description="Стиль: minimal, retro, studio, urban"),
    angle: Optional[str] = Query(None, description="Ракурс: front, top, isometric, perspective"),
    sort: Optional[str] = Query(None, description="Сортировка: popular, newest, price_asc, price_desc"),
):
    return MockupService.list_mockups(
        query=query,
        category=category,
        format_filter=format,
        price_type=price_type,
        style=style,
        angle=angle,
        sort=sort,
    )


@router.get("/{mockup_id}")
def get_mockup(mockup_id: int):
    return MockupService.get_mockup_by_id(mockup_id)


@router.get("/{mockup_id}/similar")
def get_similar_mockups(
    mockup_id: int,
    limit: int = Query(4, ge=1, le=20, description="Количество похожих мокапов"),
):
    lim = limit if isinstance(limit, int) else 4
    return RecommendationService.get_similar_mockups(mockup_id=mockup_id, limit=lim)


@router.get("/{mockup_id}/download")
def download_mockup(
    mockup_id: int,
    redirect: bool = Query(True, description="Перенаправить сразу на Google Диск или вернуть JSON"),
    current_user: Dict[str, Any] = Depends(require_user),
):
    target = MockupService.resolve_download_target(
        mockup_id=mockup_id,
        user_id=current_user["id"],
        user_email=current_user.get("email"),
    )
    if target.get("external_url"):
        if not redirect:
            return {
                "status": "success",
                "mockup_id": mockup_id,
                "download_url": target["external_url"],
                "filename": target.get("filename"),
            }
        return RedirectResponse(url=target["external_url"], status_code=302)

    local_path = target["local_path"]
    return FileResponse(
        path=str(local_path),
        filename=local_path.name,
        media_type="application/octet-stream",
    )


@router.post("/{mockup_id}/buy")
def buy_mockup(
    mockup_id: int,
    req: Optional[BuyRequest] = None,
    current_user: Dict[str, Any] = Depends(require_user),
):
    payment_method = req.payment_method if req else "card"
    card_last4 = req.card_last4 if req else "4242"
    return AuthorService.buy_mockup(
        mockup_id=mockup_id,
        buyer_id=current_user["id"],
        buyer_email=current_user.get("email"),
        payment_method=payment_method,
        card_last4=card_last4,
    )


@router.post("/upload")
async def upload_mockup(
    title: str = Form(...),
    category_name: str = Form(...),
    subcategory_name: str = Form(...),
    material_name: str = Form(...),
    format_type: str = Form(...),
    resolution: str = Form("4000 × 3000 px"),
    is_free: bool = Form(True),
    price: float = Form(0.0),
    description: str = Form(""),
    style: str = Form("minimal"),
    angle: str = Form("front"),
    status: str = Form("active"),
    external_download_url: Optional[str] = Form(None),
    file_size_mb: Optional[float] = Form(None),
    archive_file: Optional[UploadFile] = File(None),
    preview_file: Optional[UploadFile] = File(None),
    current_user: Dict[str, Any] = Depends(require_user),
):
    return await MockupService.create_mockup(
        title=title,
        category_name=category_name,
        subcategory_name=subcategory_name,
        material_name=material_name,
        format_type=format_type,
        resolution=resolution,
        is_free=is_free,
        price=price,
        description=description,
        author_id=current_user["id"],
        external_download_url=external_download_url,
        file_size_mb=file_size_mb,
        style=style,
        angle=angle,
        status=status,
        archive_file=archive_file,
        preview_file=preview_file,
    )
