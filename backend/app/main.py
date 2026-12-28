import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import close_mongo_connection, connect_to_mongo, get_db_status
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.security import SecurityHeadersMiddleware
from app.routes import (
    admin_analytics,
    admin_auth,
    admin_customers,
    admin_orders,
    admin_products,
    categories,
    customers,
    orders,
    payments,
    products,
)
from app.services.seed_service import seed_initial_catalog

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await connect_to_mongo()
    try:
        await seed_initial_catalog()
        if settings.USE_MOCK_DB and settings.APP_ENV == "development":
            from app.database import get_database
            from app.models.collections import ADMINS_COLLECTION, utc_now
            from app.utils.security import hash_password

            db = get_database()
            if await db[ADMINS_COLLECTION].count_documents({}) == 0:
                await db[ADMINS_COLLECTION].insert_one(
                    {
                        "username": "admin",
                        "password_hash": hash_password("Admin@12345"),
                        "role": "admin",
                        "is_active": True,
                        "created_at": utc_now(),
                    }
                )
    except Exception:
        # Seeding should never block app startup if DB is temporarily unreachable
        pass
    yield
    await close_mongo_connection()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description="Single-vendor eco-friendly e-commerce platform with Admin Dashboard",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Security & Rate Limiting Middleware
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Idempotency-Key"],
    )

    # Register API Routes
    app.include_router(products.router)
    app.include_router(categories.router)
    app.include_router(orders.router)
    app.include_router(payments.router)
    app.include_router(customers.router)
    app.include_router(admin_auth.router)
    app.include_router(admin_products.router)
    app.include_router(admin_orders.router)
    app.include_router(admin_customers.router)
    app.include_router(admin_analytics.router)

    @app.get("/health", tags=["Health"])
    @app.get("/api/health", tags=["Health"])
    async def health_check():
        db_state = get_db_status()
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "database": "connected" if db_state["connected"] else "disconnected",
        }

    # Serve Static Assets
    assets_dir = FRONTEND_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    # Clean Storefront & Admin HTML Routes
    def _serve_html(rel_path: str):
        file_path = FRONTEND_DIR / rel_path
        if file_path.exists():
            return FileResponse(str(file_path))
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/", include_in_schema=False)
    async def page_home():
        return _serve_html("index.html")

    @app.get("/index.html", include_in_schema=False)
    async def page_home_html():
        return _serve_html("index.html")

    @app.get("/shop", include_in_schema=False)
    @app.get("/shop.html", include_in_schema=False)
    async def page_shop():
        return _serve_html("shop.html")

    @app.get("/product", include_in_schema=False)
    @app.get("/product.html", include_in_schema=False)
    async def page_product():
        return _serve_html("product.html")

    @app.get("/cart", include_in_schema=False)
    @app.get("/cart.html", include_in_schema=False)
    async def page_cart():
        return _serve_html("cart.html")

    @app.get("/checkout", include_in_schema=False)
    @app.get("/checkout.html", include_in_schema=False)
    async def page_checkout():
        return _serve_html("checkout.html")

    @app.get("/profile", include_in_schema=False)
    @app.get("/profile.html", include_in_schema=False)
    async def page_profile():
        return _serve_html("profile.html")

    # Admin Portal Pages
    @app.get("/admin", include_in_schema=False)
    @app.get("/admin/login", include_in_schema=False)
    @app.get("/admin/login.html", include_in_schema=False)
    async def page_admin_login():
        return _serve_html("admin/login.html")

    @app.get("/admin/dashboard", include_in_schema=False)
    @app.get("/admin/dashboard.html", include_in_schema=False)
    async def page_admin_dashboard():
        return _serve_html("admin/dashboard.html")

    @app.get("/admin/products", include_in_schema=False)
    @app.get("/admin/products.html", include_in_schema=False)
    async def page_admin_products():
        return _serve_html("admin/products.html")

    @app.get("/admin/orders", include_in_schema=False)
    @app.get("/admin/orders.html", include_in_schema=False)
    async def page_admin_orders():
        return _serve_html("admin/orders.html")

    @app.get("/admin/customers", include_in_schema=False)
    @app.get("/admin/customers.html", include_in_schema=False)
    async def page_admin_customers():
        return _serve_html("admin/customers.html")

    @app.get("/admin/analytics", include_in_schema=False)
    @app.get("/admin/analytics.html", include_in_schema=False)
    async def page_admin_analytics():
        return _serve_html("admin/analytics.html")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)
