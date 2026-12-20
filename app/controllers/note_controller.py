from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sessions import SessionUser
from app.schemas.common import Message, Page
from app.schemas.note import NoteCreate, NoteOut, NoteReject, NoteSummary, NoteUpdate
from app.services.note_service import NoteService
from app.utils.serializers import note_private, note_summary


def _page(items: list[dict], total: int, page: int, size: int) -> Page[NoteSummary]:
    return Page[NoteSummary](items=[NoteSummary(**note_summary(d)) for d in items], total=total, page=page, size=size)


class NoteController:
    @staticmethod
    async def create(session: AsyncSession, user: SessionUser, body: NoteCreate) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).create(user, body)))

    @staticmethod
    async def get(session: AsyncSession, user: SessionUser, note_id: str) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).get_for_user(user, note_id)))

    @staticmethod
    async def update(session: AsyncSession, user: SessionUser, note_id: str, body: NoteUpdate) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).update(user, note_id, body)))

    @staticmethod
    async def list_mine(session: AsyncSession, user: SessionUser, status: str | None, page: int, size: int):
        items, total = await NoteService(session).list_mine(user, status, page, size)
        return _page(items, total, page, size)

    @staticmethod
    async def list_all(session: AsyncSession, status: str | None, section: str | None, page: int, size: int):
        items, total = await NoteService(session).list_all(status, section, page, size)
        return _page(items, total, page, size)

    @staticmethod
    async def pending(session: AsyncSession, page: int, size: int):
        items, total = await NoteService(session).pending_queue(page, size)
        return _page(items, total, page, size)

    @staticmethod
    async def submit(session: AsyncSession, user: SessionUser, note_id: str) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).submit(user, note_id)))

    @staticmethod
    async def approve(session: AsyncSession, admin: SessionUser, note_id: str) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).approve(admin, note_id)))

    @staticmethod
    async def reject(session: AsyncSession, admin: SessionUser, note_id: str, body: NoteReject) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).reject(admin, note_id, body.reason)))

    @staticmethod
    async def publish(session: AsyncSession, admin: SessionUser, note_id: str) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).publish(admin, note_id)))

    @staticmethod
    async def unpublish(session: AsyncSession, admin: SessionUser, note_id: str) -> NoteOut:
        return NoteOut(**note_private(await NoteService(session).unpublish(admin, note_id)))

    @staticmethod
    async def delete(session: AsyncSession, user: SessionUser, note_id: str) -> Message:
        await NoteService(session).delete(user, note_id)
        return Message(message="Nota eliminada")
