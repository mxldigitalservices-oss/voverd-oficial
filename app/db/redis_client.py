import redis.asyncio as aioredis

from app.core.config import get_settings

_redis: aioredis.Redis | None = None


def init_redis() -> None:
    global _redis
    s = get_settings()
    _redis = aioredis.from_url(
        s.redis_url,
        decode_responses=True,
        max_connections=s.redis_max_connections,
        socket_timeout=5,
        health_check_interval=30,
    )


def get_redis() -> aioredis.Redis:
    if _redis is None:
        raise RuntimeError("Redis no inicializado")
    return _redis


async def close_redis() -> None:
    if _redis is not None:
        await _redis.aclose()
