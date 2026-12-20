from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sql import SocialLink


class SocialLinkRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, link_id: int) -> SocialLink | None:
        return await self.session.get(SocialLink, link_id)

    async def list_all(self, active_only: bool = True, user_id: int | None = None, institutional_only: bool = False):
        stmt = select(SocialLink).order_by(SocialLink.sort_order, SocialLink.id)
        if active_only:
            stmt = stmt.where(SocialLink.is_active.is_(True))
        if institutional_only:
            stmt = stmt.where(SocialLink.user_id.is_(None))
        if user_id is not None:
            stmt = stmt.where(SocialLink.user_id == user_id)
        return list((await self.session.execute(stmt)).scalars())

    async def add(self, link: SocialLink) -> SocialLink:
        self.session.add(link)
        await self.session.flush()
        return link

    async def delete(self, link: SocialLink) -> None:
        await self.session.delete(link)
        await self.session.flush()
