import json
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import Unauthorized
from app.core.security import hash_token
from app.core.sessions import SessionUser, create_session, destroy_session
from app.db.redis_client import get_redis
from app.repositories.token_repository import TokenRepository
from app.repositories.user_repository import UserRepository

_INVALID = "invalid"
_NEGATIVE_TTL = 30


def token_cache_key(token_hash: str) -> str:
    return f"token:{token_hash}"


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.tokens = TokenRepository(session)
        self.users = UserRepository(session)

    async def login(self, raw_token: str) -> tuple[str, int, SessionUser]:
        """Valida el token nominativo (Redis primero, PostgreSQL si no está en caché)."""
        settings = get_settings()
        r = get_redis()
        key = token_cache_key(hash_token(raw_token))

        cached = await r.get(key)
        if cached == _INVALID:
            raise Unauthorized("Token inválido o revocado")

        if cached:
            payload = json.loads(cached)
        else:
            token = await self.tokens.get_by_hash(hash_token(raw_token))
            user = await self.users.get(token.user_id) if token else None
            if not token or not token.is_active or not user or not user.is_active:
                await r.setex(key, _NEGATIVE_TTL, _INVALID)  # frena fuerza bruta contra PostgreSQL
                raise Unauthorized("Token inválido o revocado")
            payload = {
                "token_id": token.id,
                "user_id": user.id,
                "full_name": user.full_name,
                "role": user.role.value,
                "position": user.position,
            }
            await r.setex(key, settings.token_cache_ttl_seconds, json.dumps(payload))

        session_user = SessionUser(
            id=payload["user_id"],
            full_name=payload["full_name"],
            role=payload["role"],
            position=payload["position"],
            token_id=payload["token_id"],
        )
        session_id, ttl = await create_session(session_user)

        token_row = await self.tokens.get(payload["token_id"])
        if token_row:
            token_row.last_used_at = datetime.now(timezone.utc)
            await self.session.commit()
        return session_id, ttl, session_user

    async def logout(self, session_id: str) -> None:
        await destroy_session(session_id)
