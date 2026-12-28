import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window rate limiter protecting sensitive endpoints."""

    def __init__(self, app):
        super().__init__(app)
        self._buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def _get_limit_for_path(self, path: str) -> Tuple[str, int]:
        settings = get_settings()
        if path.startswith("/api/admin/login"):
            return ("admin_login", settings.RATE_LIMIT_LOGIN_PER_MIN)
        if path.startswith("/api/orders") or path.startswith("/api/payments"):
            return ("checkout", settings.RATE_LIMIT_CHECKOUT_PER_MIN)
        if path.startswith("/api/customers/profile"):
            return ("profile", settings.RATE_LIMIT_LOGIN_PER_MIN)
        if path.startswith("/api/"):
            return ("general", settings.RATE_LIMIT_GENERAL_PER_MIN)
        return ("", 0)

    async def dispatch(self, request: Request, call_next) -> Response:
        bucket_name, limit = self._get_limit_for_path(request.url.path)
        if limit <= 0 or request.method == "OPTIONS":
            return await call_next(request)

        client_ip = (
            request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "unknown")
        )
        key = (client_ip, bucket_name)
        now = time.monotonic()
        window = 60.0

        dq = self._buckets[key]
        while dq and now - dq[0] > window:
            dq.popleft()

        if len(dq) >= limit:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests. Please wait a moment and try again."
                },
            )

        dq.append(now)
        return await call_next(request)
