from fastapi import APIRouter, Depends

from app.services.analytics_service import get_dashboard_analytics
from app.services.auth_service import get_current_admin

router = APIRouter(prefix="/api/admin/analytics", tags=["Admin Analytics"])


@router.get("")
async def admin_analytics(current_admin=Depends(get_current_admin)):
    return await get_dashboard_analytics()
