from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFound
from app.models.sql import SocialLink
from app.repositories.social_repository import SocialLinkRepository
from app.repositories.user_repository import UserRepository
from app.schemas.site import SocialLinkCreate


class SocialLinkService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.links = SocialLinkRepository(session)

    async def list_all(self, active_only: bool = False) -> list[SocialLink]:
        return await self.links.list_all(active_only=active_only)

    async def create(self, data: SocialLinkCreate) -> SocialLink:
        if data.user_id is not None and not await UserRepository(self.session).get(data.user_id):
            raise NotFound("Usuario no encontrado")
        link = await self.links.add(SocialLink(**data.model_dump()))
        await self.session.commit()
        return link

    async def delete(self, link_id: int) -> None:
        link = await self.links.get(link_id)
        if not link:
            raise NotFound("Enlace no encontrado")
        await self.links.delete(link)
        await self.session.commit()
