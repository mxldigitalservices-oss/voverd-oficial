import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.config import get_settings
from app.db.redis_client import get_redis
from app.utils.clock import utcnow


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    """Latencia y códigos de estado por ruta (plantilla, no URL) para el panel de ingeniería."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            path = request.url.path
            if not path.startswith(("/health", get_settings().media_url_prefix)):
                route = request.scope.get("route")
                template = f"{request.method} {getattr(route, 'path', 'unmatched')}"
                elapsed_ms = (time.perf_counter() - start) * 1000
                try:
                    r = get_redis()
                    day = utcnow().date().isoformat()
                    pipe = r.pipeline()
                    pipe.lpush(f"metrics:lat:{template}", f"{elapsed_ms:.2f}")
                    pipe.ltrim(f"metrics:lat:{template}", 0, 999)
                    pipe.hincrby(f"metrics:status:{day}", f"{template}|{status // 100}xx", 1)
                    pipe.expire(f"metrics:status:{day}", 8 * 86400)
                    await pipe.execute()
                except Exception:
                    pass  # las métricas nunca deben tumbar una petición
