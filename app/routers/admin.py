from typing import Any, Dict
from fastapi import APIRouter, Depends

from app.models import BatchMockupStatusRequest, BatchPayoutApproveRequest
from app.security import require_admin
from app.services.admin_service import AdminService

router = APIRouter(prefix="/api/admin", tags=["Admin Panel"])


@router.get("/stats")
def get_stats(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.get_platform_stats(current_admin["id"])


@router.get("/mockups")
def get_mockups(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.get_all_mockups(current_admin["id"])


@router.post("/mockups/{mockup_id}/toggle-status")
def toggle_status(mockup_id: int, current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.toggle_mockup_status(current_admin["id"], mockup_id)


@router.post("/mockups/approve-all")
def approve_all_mockups(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.approve_all_mockups(current_admin["id"])


@router.post("/mockups/batch-status")
def batch_update_mockups_status(
    req: BatchMockupStatusRequest,
    current_admin: Dict[str, Any] = Depends(require_admin),
):
    return AdminService.batch_update_mockups_status(current_admin["id"], req.mockup_ids, req.status)


@router.get("/payouts")
def get_payouts(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.get_all_payouts(current_admin["id"])


@router.post("/payouts/approve-all")
def approve_all_payouts(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.approve_all_pending_payouts(current_admin["id"])


@router.post("/payouts/batch-approve")
def batch_approve_payouts(
    req: BatchPayoutApproveRequest,
    current_admin: Dict[str, Any] = Depends(require_admin),
):
    return AdminService.batch_approve_payouts(current_admin["id"], req.payout_ids)


@router.post("/payouts/{payout_id}/status")
def update_payout_status(
    payout_id: int,
    status: str,
    current_admin: Dict[str, Any] = Depends(require_admin),
):
    return AdminService.update_payout_status(current_admin["id"], payout_id, status)


@router.get("/transactions")
def get_transactions(current_admin: Dict[str, Any] = Depends(require_admin)):
    return AdminService.get_all_transactions(current_admin["id"])
