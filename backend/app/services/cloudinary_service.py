import secrets
from pathlib import Path
from typing import Dict

from fastapi import HTTPException, UploadFile, status

from app.config import get_settings

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

LOCAL_UPLOAD_DIR = (
    Path(__file__).resolve().parents[3] / "frontend" / "assets" / "images" / "uploads"
)


async def upload_product_image(file: UploadFile) -> Dict[str, str]:
    """Upload a product image to Cloudinary (or local static uploads fallback in dev)."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed: JPEG, PNG, WebP, GIF.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image size exceeds 5 MB limit.",
        )

    settings = get_settings()
    if settings.cloudinary_configured:
        try:
            import cloudinary
            import cloudinary.uploader
        except ImportError:
            cloudinary = None

        if cloudinary is not None:
            cloudinary.config(
                cloud_name=settings.CLOUDINARY_CLOUD_NAME,
                api_key=settings.CLOUDINARY_API_KEY,
                api_secret=settings.CLOUDINARY_API_SECRET,
                secure=True,
            )
            try:
                result = cloudinary.uploader.upload(
                    content,
                    folder="ecostore/products",
                    resource_type="image",
                    transformation=[{"quality": "auto", "fetch_format": "auto"}],
                )
                return {
                    "url": result["secure_url"],
                    "public_id": result.get("public_id", ""),
                    "provider": "cloudinary",
                }
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Cloudinary upload failed: {str(exc)}",
                )

    # Local fallback for development before Cloudinary credentials are configured
    LOCAL_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ext = ALLOWED_IMAGE_TYPES[file.content_type]
    filename = f"prod_{secrets.token_hex(8)}{ext}"
    dest = LOCAL_UPLOAD_DIR / filename
    with open(dest, "wb") as f:
        f.write(content)

    return {
        "url": f"/assets/images/uploads/{filename}",
        "public_id": filename,
        "provider": "local",
    }
