from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, Forbidden, NotFound
from app.core.sessions import SessionUser, destroy_user_sessions
from app.db.redis_client import get_redis
from app.models.enums import Role
from app.models.sql import User
from app.repositories.token_repository import TokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserUpdate
from app.services.auth_service import token_cache_key
from app.utils.slug import normalize_name


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)
        self.tokens = TokenRepository(session)

    async def list_all(self) -> list[User]:
        return await self.users.list_all()

    async def get(self, user_id: int) -> User:
        user = await self.users.get(user_id)
        if not user:
            raise NotFound("Usuario no encontrado")
        return user

    async def update(self, admin: SessionUser, user_id: int, data: UserUpdate) -> User:
        user = await self.get(user_id)
        changes = data.model_dump(exclude_unset=True)

        # Un admin no puede quitarse a sí mismo el acceso por accidente
        if user.id == admin.id and (changes.get("is_active") is False or changes.get("role", user.role) != user.role):
            raise Forbidden("No puedes desactivarte ni cambiar tu propio rol")

        if "cedula" in changes and changes["cedula"]:
            other = await self.users.get_by_cedula(changes["cedula"])
            if other and other.id != user.id:
                raise Conflict("Ya existe un usuario con esa cédula", code="cedula_exists")
        if "full_name" in changes and changes["full_name"]:
            changes["full_name"] = " ".join(changes["full_name"].split())
            user.name_key = normalize_name(changes["full_name"])

        for field, value in changes.items():
            setattr(user, field, value)

        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise Conflict("Conflicto de datos únicos") from None

        # Rol o estado cambian permisos: se invalidan sesiones y caché de tokens para aplicar al instante
        if {"role", "is_active", "full_name", "position"} & changes.keys():
            r = get_redis()
            for token in await self.tokens.list_for_user(user.id):
                await r.delete(token_cache_key(token.token_hash))
            await destroy_user_sessions(user.id)
        return user

    async def ensure_not_last_admin(self, user: User) -> None:
        if user.role == Role.ADMIN_GENERAL and await self.users.count_by_role(Role.ADMIN_GENERAL) <= 1:
            raise Forbidden("Debe existir al menos un Administrador General")
