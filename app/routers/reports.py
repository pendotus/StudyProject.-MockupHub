from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Response

from app.security import require_user
from app.services.report_service import ReportService

router = APIRouter(prefix="/api/reports", tags=["Reports & Analytics"])


def _verify_author_or_admin(current_user: Dict[str, Any], author_id: int) -> None:
    if current_user["id"] != author_id and current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Доступ к финансовым отчетам другого автора запрещен")


@router.get("/author/{author_id}/sales/csv")
def export_author_sales_csv(
    author_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    """Выгрузка финансового отчета автора в формате CSV (Excel-ready, UTF-8 BOM, разделитель ';')."""
    _verify_author_or_admin(current_user, author_id)
    csv_content = ReportService.export_author_sales_csv(author_id=author_id)
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="author_{author_id}_sales_report.csv"'
        },
    )


@router.get("/author/{author_id}/analytics")
def get_author_category_analytics(
    author_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    """Получить детальную аналитику продаж автора по категориям, подкатегориям и палитрам."""
    _verify_author_or_admin(current_user, author_id)
    return ReportService.get_author_category_analytics(author_id=author_id)
