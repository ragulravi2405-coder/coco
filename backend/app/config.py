from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
_BACKEND_ENV = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    APP_NAME: str = "TerraLeaf EcoStore"
    APP_ENV: str = "development"
    DEBUG: bool = False

    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "ecostore_db"
    USE_MOCK_DB: bool = False

    JWT_SECRET_KEY: str = "dev-insecure-change-in-production-ecostore-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    CORS_ORIGINS: str = "http://localhost:8000,http://127.0.0.1:8000"

    WHATSAPP_BUSINESS_NUMBER: str = "919514701296"
    FREE_SHIPPING_THRESHOLD: float = 499.0
    FLAT_SHIPPING_CHARGE: float = 49.0
    CURRENCY: str = "INR"

    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_ME_URL: str = "https://razorpay.me/@ravirahul601"

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""

    RATE_LIMIT_LOGIN_PER_MIN: int = 10
    RATE_LIMIT_CHECKOUT_PER_MIN: int = 20
    RATE_LIMIT_GENERAL_PER_MIN: int = 120

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), str(_BACKEND_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_SECRET)

    @property
    def razorpay_me_configured(self) -> bool:
        return bool(self.RAZORPAY_ME_URL and self.RAZORPAY_ME_URL.strip())

    @property
    def cloudinary_configured(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME
            and self.CLOUDINARY_API_KEY
            and self.CLOUDINARY_API_SECRET
        )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
