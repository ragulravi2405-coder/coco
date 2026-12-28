from fastapi import APIRouter, Depends

from app.schemas.admin import AdminLoginRequest, AdminProfileResponse, AdminTokenResponse
from app.services.auth_service import authenticate_admin, get_current_admin

router = APIRouter(prefix="/api/admin", tags=["Admin Auth"])


@router.post("/login", response_model=AdminTokenResponse)
async def admin_login(payload: AdminLoginRequest):
    """Authenticate an administrator and return a signed JWT bearer token.
    Note: Public admin registration is intentionally disabled.
    """
    return await authenticate_admin(payload.username, payload.password)


@router.get("/me", response_model=AdminProfileResponse)
async def admin_me(current_admin=Depends(get_current_admin)):
    return {
        "id": current_admin["id"],
        "username": current_admin["username"],
        "role": current_admin.get("role", "admin"),
        "is_active": current_admin.get("is_active", True),
    }
