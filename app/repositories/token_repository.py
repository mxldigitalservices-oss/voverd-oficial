from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sql import AccessToken


class TokenRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(self, token: AccessToken) -> AccessToken:
        self.session.add(token)
        await self.session.flush()
        return token

    async def get(self, token_id: int) -> AccessToken | None:
        return await self.session.get(AccessToken, token_id)

    async def get_by_hash(self, token_hash: str) -> AccessToken | None:
        result = await self.session.execute(select(AccessToken).where(AccessToken.token_hash == token_hash))
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: int) -> list[AccessToken]:
        result = await self.session.execute(
            select(AccessToken).where(AccessToken.user_id == user_id).order_by(AccessToken.created_at.desc())
        )
        return list(result.scalars())
