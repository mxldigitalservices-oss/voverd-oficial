from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sessions import SessionUser
from app.schemas.site import PublicCounterToggle, SectionCreate, SectionUpdate, SocialLinkCreate
from app.services.counter_service import CounterService
from app.services.section_service import SectionService
from app.services.settings_service import SettingsService
from app.services.social_service import SocialLinkService


class SiteController:
    # --- secciones / slugs ---
    @staticmethod
    async def list_sections(session: AsyncSession):
        return await SectionService(session).list_all(active_only=False)

    @staticmethod
    async def create_section(session: AsyncSession, body: SectionCreate):
        return await SectionService(session).create(body)

    @staticmethod
    async def update_section(session: AsyncSession, section_id: int, body: SectionUpdate):
        return await SectionService(session).update(section_id, body)

    # --- enlaces sociales fijos ---
    @staticmethod
    async def list_links(session: AsyncSession):
        return await SocialLinkService(session).list_all()

    @staticmethod
    async def create_link(session: AsyncSession, body: SocialLinkCreate):
        return await SocialLinkService(session).create(body)

    @staticmethod
    async def delete_link(session: AsyncSession, link_id: int) -> None:
        await SocialLinkService(session).delete(link_id)

    # --- interruptor del contador público ---
    @staticmethod
    async def get_counter_state(session: AsyncSession) -> dict:
        return {
            "public_counter_enabled": await SettingsService(session).is_public_counter_enabled(),
            "internal_views_total": await CounterService.site_total(),
        }

    @staticmethod
    async def set_counter(session: AsyncSession, user: SessionUser, body: PublicCounterToggle) -> dict:
        await SettingsService(session).set_public_counter(body.enabled, user.id)
        return await SiteController.get_counter_state(session)
