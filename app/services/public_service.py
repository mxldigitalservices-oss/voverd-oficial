"""Lectura pública: secciones, notas, directiva, resolución de rutas limpias y sitemap."""
from xml.sax.saxutils import escape

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFound
from app.db.mongo import get_mongo_db
from app.models.enums import NoteStatus
from app.repositories.note_repository import NoteRepository
from app.repositories.social_repository import SocialLinkRepository
from app.repositories.user_repository import UserRepository
from app.services.counter_service import CounterService
from app.services.section_service import SectionService
from app.services.settings_service import SettingsService
from app.utils.serializers import note_public, note_public_summary


class PublicService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.notes = NoteRepository(get_mongo_db())
        self.sections = SectionService(session)
        self.settings = SettingsService(session)

    async def config(self) -> dict:
        sections = await self.sections.list_all(active_only=True)
        links = await SocialLinkRepository(self.session).list_all(active_only=True, institutional_only=True)
        return {
            "public_counter_enabled": await self.settings.is_public_counter_enabled(),
            "sections": [{"slug": s.slug, "title": s.title, "description": s.description, "path": f"/{s.slug}"} for s in sections],
            "social_links": links,
            "base_url": get_settings().public_base_url,
        }

    async def list_section(self, section_slug: str, page: int, size: int) -> tuple[list[dict], int, dict]:
        section, redirected = await self.sections.resolve_slug(section_slug)
        docs, total = await self.notes.find(
            {"section_slug": section.slug, "status": NoteStatus.PUBLISHED.value},
            skip=(page - 1) * size,
            limit=size,
            sort=[("published_at", -1)],
            projection={"body": 0},
        )
        show = await self.settings.is_public_counter_enabled()
        views = await CounterService.public_views(docs) if show else {}
        items = [note_public_summary(d, views.get(str(d["_id"]))) for d in docs]
        meta = {"slug": section.slug, "title": section.title, "description": section.description,
                "path": f"/{section.slug}", "redirected": redirected}
        return items, total, meta

    async def get_note(self, section_slug: str, note_slug: str) -> tuple[dict, dict, bool]:
        """Devuelve (documento, nota pública, vino_de_redirección). Las vistas las registra el controlador."""
        section, redirected = await self.sections.resolve_slug(section_slug)
        doc = await self.notes.get_published(section.slug, note_slug)
        if not doc:
            doc = await self.notes.find_by_old_slug(section.slug, note_slug)  # slug anterior = redirección
            redirected = redirected or doc is not None
        if not doc:
            raise NotFound("Nota no encontrada")
        views = None
        if await self.settings.is_public_counter_enabled():
            views = (await CounterService.public_views([doc]))[str(doc["_id"])]
        return doc, note_public(doc, views), redirected

    async def resolve(self, path: str) -> dict:
        """Resuelve una ruta limpia del dominio único: '/', '/noticias', '/noticias/mi-nota'."""
        parts = [p for p in path.strip("/").split("/") if p]
        if not parts:
            return {"type": "home", "canonical_path": "/", "redirect": False}
        section, redirected = await self.sections.resolve_slug(parts[0])
        if len(parts) == 1:
            return {"type": "section", "section_slug": section.slug, "canonical_path": f"/{section.slug}", "redirect": redirected}
        if len(parts) == 2:
            doc = await self.notes.get_published(section.slug, parts[1]) or await self.notes.find_by_old_slug(section.slug, parts[1])
            if doc:
                return {
                    "type": "note",
                    "section_slug": section.slug,
                    "note_id": str(doc["_id"]),
                    "canonical_path": f"/{section.slug}/{doc['slug']}",
                    "redirect": redirected or doc["slug"] != parts[1],
                }
        raise NotFound("Ruta no encontrada")

    async def leadership(self) -> list[dict]:
        """Directiva por posición. Nunca expone cédula ni teléfono."""
        links_repo = SocialLinkRepository(self.session)
        out = []
        for user in await UserRepository(self.session).list_leadership():
            links = await links_repo.list_all(active_only=True, user_id=user.id)
            out.append({
                "full_name": user.full_name,
                "position": user.position,
                "position_title": user.position_title,
                "social_links": links,
            })
        return out

    async def sitemap_xml(self) -> str:
        base = get_settings().public_base_url.rstrip("/")
        urls = [f"{base}/"]
        for section in await self.sections.list_all(active_only=True):
            urls.append(f"{base}/{section.slug}")
        docs, _ = await self.notes.find(
            {"status": NoteStatus.PUBLISHED.value}, skip=0, limit=5000, sort=[("published_at", -1)],
            projection={"section_slug": 1, "slug": 1, "updated_at": 1},
        )
        entries = [f"<url><loc>{escape(u)}</loc></url>" for u in urls]
        for d in docs:
            lastmod = d["updated_at"].date().isoformat()
            entries.append(f"<url><loc>{escape(base)}/{d['section_slug']}/{d['slug']}</loc><lastmod>{lastmod}</lastmod></url>")
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(entries) + "</urlset>"
        )
