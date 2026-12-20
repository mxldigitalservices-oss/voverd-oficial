from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers.note_controller import NoteController
from app.core.dependencies import require_roles
from app.core.sessions import SessionUser
from app.db.postgres import get_session
from app.models.enums import AUTHOR_ROLES, MODERATOR_ROLES, NoteStatus, Role
from app.schemas.common import Message, Page
from app.schemas.note import NoteCreate, NoteOut, NoteReject, NoteSummary, NoteUpdate

router = APIRouter(prefix="/notes", tags=["Notas y publicación"])
author = require_roles(*AUTHOR_ROLES)
admin_only = require_roles(Role.ADMIN_GENERAL)
moderator = require_roles(*MODERATOR_ROLES)


@router.post("", response_model=NoteOut, status_code=201,
             summary="Crear nota (Administrador General publica directo; colaboradores quedan pendientes)")
async def create_note(body: NoteCreate, user: SessionUser = Depends(author), session: AsyncSession = Depends(get_session)):
    return await NoteController.create(session, user, body)


@router.get("/mine", response_model=Page[NoteSummary], summary="Mis notas")
async def my_notes(status: NoteStatus | None = None, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                   user: SessionUser = Depends(author), session: AsyncSession = Depends(get_session)):
    return await NoteController.list_mine(session, user, status.value if status else None, page, size)


@router.get("/pending", response_model=Page[NoteSummary], summary="Cola de aprobación (la más antigua primero)")
async def pending_notes(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                        _: SessionUser = Depends(moderator), session: AsyncSession = Depends(get_session)):
    return await NoteController.pending(session, page, size)


@router.get("", response_model=Page[NoteSummary], summary="Todas las notas (con conteo interno)")
async def all_notes(status: NoteStatus | None = None, section: str | None = None,
                    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                    _: SessionUser = Depends(moderator), session: AsyncSession = Depends(get_session)):
    return await NoteController.list_all(session, status.value if status else None, section, page, size)


@router.get("/{note_id}", response_model=NoteOut)
async def get_note(note_id: str, user: SessionUser = Depends(author), session: AsyncSession = Depends(get_session)):
    return await NoteController.get(session, user, note_id)


@router.patch("/{note_id}", response_model=NoteOut)
async def update_note(note_id: str, body: NoteUpdate, user: SessionUser = Depends(author),
                      session: AsyncSession = Depends(get_session)):
    return await NoteController.update(session, user, note_id, body)


@router.delete("/{note_id}", response_model=Message)
async def delete_note(note_id: str, user: SessionUser = Depends(author), session: AsyncSession = Depends(get_session)):
    return await NoteController.delete(session, user, note_id)


@router.post("/{note_id}/submit", response_model=NoteOut, summary="Enviar borrador a aprobación")
async def submit_note(note_id: str, user: SessionUser = Depends(author), session: AsyncSession = Depends(get_session)):
    return await NoteController.submit(session, user, note_id)


@router.post("/{note_id}/approve", response_model=NoteOut, summary="Aprobar y publicar con un solo clic")
async def approve_note(note_id: str, admin: SessionUser = Depends(admin_only),
                       session: AsyncSession = Depends(get_session)):
    return await NoteController.approve(session, admin, note_id)


@router.post("/{note_id}/reject", response_model=NoteOut, summary="Rechazar con motivo")
async def reject_note(note_id: str, body: NoteReject, admin: SessionUser = Depends(admin_only),
                      session: AsyncSession = Depends(get_session)):
    return await NoteController.reject(session, admin, note_id, body)


@router.post("/{note_id}/publish", response_model=NoteOut, summary="Publicación directa (bypass)")
async def publish_note(note_id: str, admin: SessionUser = Depends(admin_only),
                       session: AsyncSession = Depends(get_session)):
    return await NoteController.publish(session, admin, note_id)


@router.post("/{note_id}/unpublish", response_model=NoteOut, summary="Despublicar (vuelve a borrador)")
async def unpublish_note(note_id: str, admin: SessionUser = Depends(admin_only),
                         session: AsyncSession = Depends(get_session)):
    return await NoteController.unpublish(session, admin, note_id)
