from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import Forbidden, Unauthorized
from app.core.sessions import SessionUser, load_session
from app.models.enums import Role

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="ID de sesión obtenido en POST /auth/login con el token nominativo.",
)


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> SessionUser:
    if creds is None or not creds.credentials:
        raise Unauthorized("Falta la credencial de sesión")
    user = await load_session(creds.credentials)
    if user is None:
        raise Unauthorized("Sesión inválida, expirada o revocada")
    return user


def require_roles(*roles: Role):
    async def checker(user: SessionUser = Depends(get_current_user)) -> SessionUser:
        if user.role not in roles:
            raise Forbidden("Tu rol no tiene permiso para esta operación")
        return user

    return checker
