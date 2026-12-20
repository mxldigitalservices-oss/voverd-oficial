from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sessions import SessionUser
from app.schemas.user import ExtraTokenRequest, TokenIssued, TokenIssueRequest, UserUpdate
from app.services.token_service import TokenService
from app.services.user_service import UserService


class UserController:
    @staticmethod
    async def issue(session: AsyncSession, admin: SessionUser, body: TokenIssueRequest) -> TokenIssued:
        user, token, raw = await TokenService(session).issue_for_new_user(admin, body)
        return TokenIssued(user=user, token_id=token.id, token=raw)  # type: ignore[arg-type]

    @staticmethod
    async def issue_extra(session: AsyncSession, admin: SessionUser, user_id: int, body: ExtraTokenRequest) -> TokenIssued:
        user, token, raw = await TokenService(session).issue_for_user(admin, user_id, body.label)
        return TokenIssued(user=user, token_id=token.id, token=raw)  # type: ignore[arg-type]

    @staticmethod
    async def list_users(session: AsyncSession):
        return await UserService(session).list_all()

    @staticmethod
    async def get_user(session: AsyncSession, user_id: int):
        return await UserService(session).get(user_id)

    @staticmethod
    async def update(session: AsyncSession, admin: SessionUser, user_id: int, body: UserUpdate):
        return await UserService(session).update(admin, user_id, body)

    @staticmethod
    async def list_tokens(session: AsyncSession, user_id: int):
        return await TokenService(session).list_for_user(user_id)

    @staticmethod
    async def revoke_token(session: AsyncSession, token_id: int) -> None:
        await TokenService(session).revoke(token_id)
