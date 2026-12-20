from fastapi import Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.analytics import TrackEvent
from app.schemas.comment import CommentCreate, CommentPublic, CommentSubmitted
from app.schemas.common import Page
from app.schemas.note import PublicNote, PublicNoteSummary
from app.schemas.site import PublicConfig
from app.schemas.user import LeadershipOut
from app.services.comment_service import CommentService
from app.services.counter_service import CounterService
from app.services.event_buffer import EventBuffer
from app.services.public_service import PublicService
from app.utils.client_info import build_event
from app.utils.ids import to_object_id


class PublicController:
    @staticmethod
    async def config(session: AsyncSession) -> PublicConfig:
        return PublicConfig(**await PublicService(session).config())

    @staticmethod
    async def leadership(session: AsyncSession) -> list[LeadershipOut]:
        return [LeadershipOut(**row) for row in await PublicService(session).leadership()]

    @staticmethod
    async def section(session: AsyncSession, slug: str, page: int, size: int) -> dict:
        items, total, meta = await PublicService(session).list_section(slug, page, size)
        return {
            "section": meta,
            "notes": Page[PublicNoteSummary](
                items=[PublicNoteSummary(**i) for i in items], total=total, page=page, size=size
            ),
        }

    @staticmethod
    async def note(session: AsyncSession, request: Request, section_slug: str, note_slug: str) -> PublicNote:
        doc, public, _ = await PublicService(session).get_note(section_slug, note_slug)
        note_id = str(doc["_id"])
        # Conteo interno perpetuo (siempre) + evento para analítica; ambos vía Redis, sin latencia extra
        event = build_event(
            request, "page_view", path=f"/{doc['section_slug']}/{doc['slug']}",
            section_slug=doc["section_slug"], note_id=note_id,
            utm_source=request.query_params.get("utm_source"),
            utm_medium=request.query_params.get("utm_medium"),
            utm_campaign=request.query_params.get("utm_campaign"),
        )
        if not event["is_bot"]:
            await CounterService.register_view(note_id, event["visitor"])
            await EventBuffer.push(event)
        return PublicNote(**public)

    @staticmethod
    async def resolve(session: AsyncSession, path: str) -> dict:
        return await PublicService(session).resolve(path)

    @staticmethod
    async def comments(note_id: str, page: int, size: int) -> Page[CommentPublic]:
        to_object_id(note_id, "note_id")
        docs, total = await CommentService().list_public(note_id, page, size)
        items = [
            CommentPublic(id=str(d["_id"]), author_name=d["author_name"], body=d["body"], created_at=d["created_at"])
            for d in docs
        ]
        return Page[CommentPublic](items=items, total=total, page=page, size=size)

    @staticmethod
    async def submit_comment(request: Request, note_id: str, body: CommentCreate) -> CommentSubmitted:
        visitor = build_event(request, "comment")["visitor"]
        result = await CommentService().submit(note_id, body.author_name, body.body, visitor, body.website)
        return CommentSubmitted(**result)

    @staticmethod
    async def track(request: Request, body: TrackEvent) -> None:
        event = build_event(
            request, body.type, path=body.path, section_slug=body.section_slug, note_id=body.note_id,
            referrer=body.referrer, utm_source=body.utm_source, utm_medium=body.utm_medium,
            utm_campaign=body.utm_campaign, value=body.value,
        )
        if event["is_bot"]:
            return
        if body.type == "page_view" and not body.note_id:
            await CounterService.register_view(None, event["visitor"])  # páginas que no son notas
        await EventBuffer.push(event)

    @staticmethod
    async def sitemap(session: AsyncSession) -> Response:
        return Response(await PublicService(session).sitemap_xml(), media_type="application/xml")
