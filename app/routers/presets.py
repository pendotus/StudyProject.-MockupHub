from typing import Any, Dict
from fastapi import APIRouter, Depends

from app.models import SearchPresetCreateRequest
from app.security import require_user
from app.services.preset_service import PresetService

router = APIRouter(prefix="/api/presets", tags=["Search Presets"])


@router.get("")
@router.get("/")
def list_presets(current_user: Dict[str, Any] = Depends(require_user)):
    """Получить список сохраненных фильтров/пресетов поиска пользователя."""
    return PresetService.list_presets(user_id=current_user["id"])


@router.post("")
@router.post("/")
def create_preset(
    data: SearchPresetCreateRequest,
    current_user: Dict[str, Any] = Depends(require_user),
):
    """Сохранить новый пресет поиска."""
    return PresetService.create_preset(
        user_id=current_user["id"],
        name=data.name,
        query_params=data.query_params,
    )


@router.get("/{preset_id}")
def get_preset(
    preset_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    """Получить параметры пресета по ID."""
    return PresetService.get_preset(preset_id=preset_id, user_id=current_user["id"])


@router.delete("/{preset_id}")
def delete_preset(
    preset_id: int,
    current_user: Dict[str, Any] = Depends(require_user),
):
    """Удалить сохраненный пресет."""
    return PresetService.delete_preset(preset_id=preset_id, user_id=current_user["id"])
