import re

from app.core.config import get_settings
from app.core.exceptions import NotFound
from app.db.mongo import get_mongo_db
from app.models.enums import CommentStatus, NoteStatus
from app.models.mongo.documents import new_comment_document
from app.repositories.comment_repository import CommentRepository
from app.repositories.note_repository import NoteRepository
from app.utils.clock import utcnow
from app.utils.ids import to_object_id

_TAGS = re.compile(r"<[^>]*>")


def clean_text(value: str) -> str:
    """Texto plano: sin HTML y con espacios colapsados (el frontend además escapa al pintar)."""
    return re.sub(r"\s+", " ", _TAGS.sub("", value)).strip()


class CommentService:
    def __init__(self) -> None:
        db = get_mongo_db()
        self.comments = CommentRepository(db)
        self.notes = NoteRepository(db)

    async def submit(self, note_id: str, author_name: str, body: str, visitor: str, honeypot: str | None) -> dict:
        oid = to_object_id(note_id, "note_id")
        note = await self.notes.get(oid)
        if not note or note["status"] != NoteStatus.PUBLISHED.value:
            raise NotFound("Nota no encontrada")
        if honeypot:  # bot: se responde como si hubiera funcionado, sin guardar nada
            return {"id": None, "status": CommentStatus.PENDING, "message": "Comentario recibido."}

        moderated = get_settings().comments_require_moderation
        status = CommentStatus.PENDING if moderated else CommentStatus.APPROVED
        doc = await self.comments.insert(
            new_comment_document(
                note_id=note_id, author_name=clean_text(author_name), body=clean_text(body),
                status=status, visitor=visitor, now=utcnow(),
            )
        )
        if status == CommentStatus.APPROVED:
            await self.notes.inc_comments(oid, 1)
        message = "Comentario recibido; será visible cuando la directiva lo apruebe." if moderated else "Comentario publicado."
        return {"id": str(doc["_id"]), "status": status, "message": message}

    async def list_public(self, note_id: str, page: int, size: int):
        return await self.comments.list_approved(note_id, (page - 1) * size, size)

    async def list_for_moderation(self, status: str, page: int, size: int):
        return await self.comments.list_by_status(status, (page - 1) * size, size)

    async def moderate(self, comment_id: str, approve: bool) -> dict:
        oid = to_object_id(comment_id, "comment_id")
        new_status = CommentStatus.APPROVED if approve else CommentStatus.HIDDEN
        before = await self.comments.set_status(oid, new_status.value)
        if not before:
            raise NotFound("Comentario no encontrado")
        was_approved = before["status"] == CommentStatus.APPROVED.value
        if approve and not was_approved:
            await self.notes.inc_comments(to_object_id(before["note_id"]), 1)
        elif not approve and was_approved:
            await self.notes.inc_comments(to_object_id(before["note_id"]), -1)
        return {**before, "status": new_status.value}
