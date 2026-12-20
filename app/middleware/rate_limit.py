import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import get_settings
from app.db.redis_client import get_redis
from app.utils.client_info import client_ip

logger = logging.getLogger("vove.ratelimit")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Ventana fija por IP y minuto en Redis. Si Redis falla, deja pasar (fail-open)."""

    async def dispatch(self, request: Request, call_next):
        s = get_settings()
        path = request.url.path
        if path.startswith(("/health", s.media_url_prefix)) or request.method == "OPTIONS":
            return await call_next(request)

        is_login = path.endswith("/auth/login")
        limit = s.auth_rate_limit_per_minute if is_login else s.rate_limit_per_minute
        bucket = "login" if is_login else "api"
        try:
            r = get_redis()
            key = f"rl:{bucket}:{client_ip(request)}"
            hits = await r.incr(key)
            if hits == 1:
                await r.expire(key, 60)
            if hits > limit:
                return JSONResponse(
                    status_code=429,
                    content={"error": {"code": "too_many_requests", "message": "Demasiadas peticiones; intenta en un minuto"}},
                    headers={"Retry-After": "60"},
                )
        except Exception:
            logger.warning("Rate limit omitido: Redis no disponible")
        return await call_next(request)
