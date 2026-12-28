from typing import Any, Dict

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_database
from app.models.collections import ADMINS_COLLECTION, serialize_doc, to_object_id, utc_now
from app.utils.security import create_access_token, decode_access_token, verify_password

bearer_scheme = HTTPBearer(auto_error=False)


async def authenticate_admin(username: str, password: str) -> Dict[str, Any]:
    db = get_database()
    admin = await db[ADMINS_COLLECTION].find_one(
        {"username": username.strip().lower(), "is_active": True}
    )
    if not admin or not verify_password(password, admin.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin username or password.",
        )

    await db[ADMINS_COLLECTION].update_one(
        {"_id": admin["_id"]},
        {"$set": {"last_login": utc_now()}},
    )

    token = create_access_token(
        {"sub": str(admin["_id"]), "username": admin["username"], "role": admin.get("role", "admin")}
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": admin["username"],
        "role": admin.get("role", "admin"),
    }


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> Dict[str, Any]:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
        )

    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired admin session. Please log in again.",
        )

    db = get_database()
    try:
        admin_oid = to_object_id(payload["sub"])
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin token subject.",
        )

    admin = await db[ADMINS_COLLECTION].find_one({"_id": admin_oid, "is_active": True})
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin account not found or inactive.",
        )

    return serialize_doc(admin)
