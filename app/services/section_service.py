from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, NotFound
from app.db.mongo import get_mongo_db
from app.models.sql import Section
from app.repositories.note_repository import NoteRepository
from app.repositories.section_repository import SectionRepository
from app.schemas.site import SectionCreate, SectionUpdate


class SectionService:
    """Slugs activos y persistentes: renombrar una sección deja una redirección permanente."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.sections = SectionRepository(session)

    async def list_all(self, active_only: bool = False) -> list[Section]:
        return await self.sections.list_all(active_only=active_only)

    async def create(self, data: SectionCreate) -> Section:
        if await self.sections.get_by_slug(data.slug) or await self.sections.find_redirect(data.slug):
            raise Conflict("Ese slug ya está en uso (o fue usado antes por otra sección)")
        section = await self.sections.add(
            Section(slug=data.slug, title=data.title, description=data.description, sort_order=data.sort_order)
        )
        await self.session.commit()
        return section

    async def update(self, section_id: int, data: SectionUpdate) -> Section:
        section = await self.sections.get(section_id)
        if not section:
            raise NotFound("Sección no encontrada")
        changes = data.model_dump(exclude_unset=True)
        new_slug = changes.pop("slug", None)

        if new_slug and new_slug != section.slug:
            if section.is_system:
                raise Conflict("Las secciones del sistema no pueden cambiar de slug")
            other_redirect = await self.sections.find_redirect(new_slug)
            if await self.sections.get_by_slug(new_slug) or (other_redirect and other_redirect.section_id != section.id):
                raise Conflict("Ese slug ya está en uso")
            old_slug = section.slug
            await self.sections.remove_redirect(new_slug)       # volver a un slug anterior propio
            await self.sections.add_redirect(old_slug, section.id)
            section.slug = new_slug
            await NoteRepository(get_mongo_db()).rename_section(old_slug, new_slug)

        for field, value in changes.items():
            setattr(section, field, value)
        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise Conflict("Conflicto de slug") from None
        return section

    async def resolve_slug(self, slug: str) -> tuple[Section, bool]:
        """Devuelve (sección, vino_de_redirección). 404 si no existe o está inactiva."""
        section = await self.sections.get_by_slug(slug)
        redirected = False
        if not section:
            redirect = await self.sections.find_redirect(slug)
            section = await self.sections.get(redirect.section_id) if redirect else None
            redirected = section is not None
        if not section or not section.is_active:
            raise NotFound("Sección no encontrada")
        return section, redirected
