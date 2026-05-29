"""
Custom middleware:
  - Request/response logging with timing
  - In-memory rate limiting (per IP, per minute)
"""
import time
import logging
from collections import defaultdict
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

logger = logging.getLogger(__name__)

# In-memory rate limit store: {ip: [timestamp, ...]}
_rate_store: dict[str, list[float]] = defaultdict(list)
_WINDOW = 60.0  # seconds


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log every request with method, path, status, and timing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        logger.info(
            f"{request.method} {request.url.path} "
            f"→ {response.status_code} ({elapsed_ms:.1f}ms)"
        )
        response.headers["X-Process-Time"] = f"{elapsed_ms:.1f}ms"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Simple sliding-window rate limiter per client IP.
    Limit: settings.rate_limit_per_minute requests/minute.
    Only applied to /api/ routes.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Only rate-limit API routes
        if not request.url.path.startswith("/api/"):
            return await call_next(request)

        ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - _WINDOW

        # Prune old timestamps
        _rate_store[ip] = [t for t in _rate_store[ip] if t > window_start]

        if len(_rate_store[ip]) >= settings.rate_limit_per_minute:
            logger.warning(f"Rate limit exceeded for IP {ip}")
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Rate limit exceeded. Max {settings.rate_limit_per_minute} requests/minute."
                },
            )

        _rate_store[ip].append(now)
        return await call_next(request)
