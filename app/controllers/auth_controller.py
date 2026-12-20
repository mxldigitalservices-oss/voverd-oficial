from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sessions import SessionUser
from app.schemas.auth import LoginRequest, LoginResponse, SessionInfo
from app.services.auth_service import AuthService


class AuthController:
    @staticmethod
    async def login(session: AsyncSession, body: LoginRequest) -> LoginResponse:
        session_id, ttl, user = await AuthService(session).login(body.token.strip())
        return LoginResponse(
            access_token=session_id,
            expires_in=ttl,
            user=SessionInfo(id=user.id, full_name=user.full_name, role=user.role, position=user.position),
        )

    @staticmethod
    async def logout(session: AsyncSession, session_id: str) -> None:
        await AuthService(session).logout(session_id)

    @staticmethod
    def me(user: SessionUser) -> SessionInfo:
        return SessionInfo(id=user.id, full_name=user.full_name, role=user.role, position=user.position)
