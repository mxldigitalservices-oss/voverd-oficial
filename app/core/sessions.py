"""Sesiones en Redis: validación en tiempo real y revocación inmediata."""
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import new_session_id
from app.db.redis_client import get_redis
from app.models.enums import Role


class SessionUser(BaseModel):
    id: int
    full_name: str
    role: Role
    position: int | None = None
    token_id: int


def _key(session_id: str) -> str:
    return f"session:{session_id}"


def _user_key(user_id: int) -> str:
    return f"user_sessions:{user_id}"


async def create_session(user: SessionUser) -> tuple[str, int]:
    ttl = get_settings().session_ttl_seconds
    session_id = new_session_id()
    pipe = get_redis().pipeline()
    pipe.setex(_key(session_id), ttl, user.model_dump_json())
    pipe.sadd(_user_key(user.id), session_id)
    pipe.expire(_user_key(user.id), ttl)
    await pipe.execute()
    return session_id, ttl


async def load_session(session_id: str) -> SessionUser | None:
    raw = await get_redis().get(_key(session_id))
    return SessionUser.model_validate_json(raw) if raw else None


async def destroy_session(session_id: str) -> None:
    user = await load_session(session_id)
    r = get_redis()
    await r.delete(_key(session_id))
    if user:
        await r.srem(_user_key(user.id), session_id)


async def destroy_user_sessions(user_id: int, token_id: int | None = None) -> int:
    """Cierra las sesiones de un usuario (todas, o solo las abiertas con un token concreto)."""
    r = get_redis()
    closed = 0
    for session_id in await r.smembers(_user_key(user_id)):
        raw = await r.get(_key(session_id))
        if raw is None:
            await r.srem(_user_key(user_id), session_id)
            continue
        if token_id is not None and SessionUser.model_validate_json(raw).token_id != token_id:
            continue
        await r.delete(_key(session_id))
        await r.srem(_user_key(user_id), session_id)
        closed += 1
    return closed
