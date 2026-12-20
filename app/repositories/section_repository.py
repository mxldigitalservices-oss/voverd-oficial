from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sql import Section, SlugRedirect


class SectionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, section_id: int) -> Section | None:
        return await self.session.get(Section, section_id)

    async def get_by_slug(self, slug: str) -> Section | None:
        result = await self.session.execute(select(Section).where(Section.slug == slug))
        return result.scalar_one_or_none()

    async def list_all(self, active_only: bool = True) -> list[Section]:
        stmt = select(Section).order_by(Section.sort_order, Section.title)
        if active_only:
            stmt = stmt.where(Section.is_active.is_(True))
        return list((await self.session.execute(stmt)).scalars())

    async def add(self, section: Section) -> Section:
        self.session.add(section)
        await self.session.flush()
        return section

    async def find_redirect(self, old_slug: str) -> SlugRedirect | None:
        result = await self.session.execute(select(SlugRedirect).where(SlugRedirect.old_slug == old_slug))
        return result.scalar_one_or_none()

    async def add_redirect(self, old_slug: str, section_id: int) -> None:
        existing = await self.find_redirect(old_slug)
        if existing:
            existing.section_id = section_id
        else:
            self.session.add(SlugRedirect(old_slug=old_slug, section_id=section_id))
        await self.session.flush()

    async def remove_redirect(self, slug: str) -> None:
        await self.session.execute(delete(SlugRedirect).where(SlugRedirect.old_slug == slug))
