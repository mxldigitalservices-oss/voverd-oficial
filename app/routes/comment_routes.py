from fastapi import APIRouter, Depends, Query

from app.controllers.comment_controller import CommentController
from app.core.dependencies import require_roles
from app.core.sessions import SessionUser
from app.models.enums import MODERATOR_ROLES, CommentStatus
from app.schemas.comment import CommentAdmin
from app.schemas.common import Page

router = APIRouter(prefix="/comments", tags=["Moderación de comentarios"])
moderator = require_roles(*MODERATOR_ROLES)


@router.get("", response_model=Page[CommentAdmin])
async def list_comments(status: CommentStatus = CommentStatus.PENDING, page: int = Query(1, ge=1),
                        size: int = Query(30, ge=1, le=100), _: SessionUser = Depends(moderator)):
    return await CommentController.list(status.value, page, size)


@router.post("/{comment_id}/approve", response_model=CommentAdmin)
async def approve(comment_id: str, _: SessionUser = Depends(moderator)):
    return await CommentController.moderate(comment_id, True)


@router.post("/{comment_id}/hide", response_model=CommentAdmin)
async def hide(comment_id: str, _: SessionUser = Depends(moderator)):
    return await CommentController.moderate(comment_id, False)
