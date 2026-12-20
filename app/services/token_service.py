from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, NotFound
from app.core.security import generate_nominal_token, hash_token, token_hint
from app.core.sessions import SessionUser, destroy_user_sessions
from app.db.redis_client import get_redis
from app.models.sql import AccessToken, User
from app.repositories.token_repository import TokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import TokenIssueRequest
from app.services.auth_service import token_cache_key
from app.utils.slug import normalize_name


class TokenService:
    """Tokens nominativos: se generan ingresando el nombre de la persona."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)
        self.tokens = TokenRepository(session)

    async def _create_token(self, user: User, label: str | None, created_by: int | None) -> tuple[AccessToken, str]:
        raw = generate_nominal_token(user.full_name)
        row = await self.tokens.add(
            AccessToken(
                user_id=user.id,
                token_hash=hash_token(raw),
                token_hint=token_hint(raw),
                label=label,
                created_by_id=created_by,
            )
        )
        return row, raw

    async def issue_for_new_user(self, admin: SessionUser, data: TokenIssueRequest) -> tuple[User, AccessToken, str]:
        name_key = normalize_name(data.full_name)
        if await self.users.get_by_name_key(name_key):
            raise Conflict(
                "Ya existe un usuario con ese nombre. Para darle otro token usa POST /users/{id}/tokens",
                code="user_exists",
            )
        if data.cedula and await self.users.get_by_cedula(data.cedula):
            raise Conflict("Ya existe un usuario con esa cédula", code="cedula_exists")

        user = User(
            full_name=" ".join(data.full_name.split()),
            name_key=name_key,
            cedula=data.cedula,
            phone=data.phone,
            role=data.role,
            position=data.position,
            position_title=data.position_title,
        )
        try:
            await self.users.add(user)
            token, raw = await self._create_token(user, label=None, created_by=admin.id)
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise Conflict("Conflicto de datos únicos (nombre o cédula)") from None
        return user, token, raw

    async def issue_for_user(self, admin: SessionUser, user_id: int, label: str | None) -> tuple[User, AccessToken, str]:
        user = await self.users.get(user_id)
        if not user:
            raise NotFound("Usuario no encontrado")
        if not user.is_active:
            raise Conflict("El usuario está desactivado")
        token, raw = await self._create_token(user, label, admin.id)
        await self.session.commit()
        return user, token, raw

    async def list_for_user(self, user_id: int) -> list[AccessToken]:
        if not await self.users.get(user_id):
            raise NotFound("Usuario no encontrado")
        return await self.tokens.list_for_user(user_id)

    async def revoke(self, token_id: int) -> None:
        """Revocación inmediata: borra caché de validación y cierra sus sesiones activas."""
        token = await self.tokens.get(token_id)
        if not token:
            raise NotFound("Token no encontrado")
        token.is_active = False
        token.revoked_at = datetime.now(timezone.utc)
        await self.session.commit()
        await get_redis().setex(token_cache_key(token.token_hash), 30, "invalid")
        await destroy_user_sessions(token.user_id, token_id=token.id)
