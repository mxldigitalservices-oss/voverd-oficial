from app.schemas.comment import CommentAdmin
from app.schemas.common import Page
from app.services.comment_service import CommentService


def _admin(d: dict) -> CommentAdmin:
    return CommentAdmin(
        id=str(d["_id"]), note_id=d["note_id"], author_name=d["author_name"], body=d["body"],
        created_at=d["created_at"], status=d["status"],
    )


class CommentController:
    @staticmethod
    async def list(status: str, page: int, size: int) -> Page[CommentAdmin]:
        docs, total = await CommentService().list_for_moderation(status, page, size)
        return Page[CommentAdmin](items=[_admin(d) for d in docs], total=total, page=page, size=size)

    @staticmethod
    async def moderate(comment_id: str, approve: bool) -> CommentAdmin:
        return _admin(await CommentService().moderate(comment_id, approve))
