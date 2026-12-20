"""API pública (sin autenticación) que consume el frontend sobre el dominio único.

El frontend sirve rutas limpias (/noticias/mi-nota) y las traduce a estas llamadas.
"""
from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers.public_controller import PublicController
from app.db.postgres import get_session
from app.schemas.analytics import TrackEvent
from app.schemas.comment import CommentCreate, CommentPublic, CommentSubmitted
from app.schemas.common import Page
from app.schemas.note import PublicNote
from app.schemas.site import PublicConfig
from app.schemas.user import LeadershipOut

router = APIRouter(prefix="/public", tags=["Público"])


@router.get("/config", response_model=PublicConfig, summary="Secciones, enlaces sociales y estado del contador público")
async def config(session: AsyncSession = Depends(get_session)):
    return await PublicController.config(session)


@router.get("/leadership", response_model=list[LeadershipOut], summary="Directiva por posiciones (sin datos privados)")
async def leadership(session: AsyncSession = Depends(get_session)):
    return await PublicController.leadership(session)


@router.get("/resolve", summary="Resuelve una ruta limpia (/seccion/slug), incluidas redirecciones de slugs antiguos")
async def resolve(path: str = Query(..., max_length=300), session: AsyncSession = Depends(get_session)):
    return await PublicController.resolve(session, path)


@router.get("/sitemap.xml", include_in_schema=False)
async def sitemap(session: AsyncSession = Depends(get_session)):
    return await PublicController.sitemap(session)


@router.post("/track", status_code=204, summary="Registrar un evento de analítica (usar sendBeacon)")
async def track(body: TrackEvent, request: Request):
    await PublicController.track(request, body)
    return Response(status_code=204)


@router.get("/comments/{note_id}", response_model=Page[CommentPublic])
async def list_comments(note_id: str, page: int = Query(1, ge=1), size: int = Query(30, ge=1, le=100)):
    return await PublicController.comments(note_id, page, size)


@router.post("/comments/{note_id}", response_model=CommentSubmitted, status_code=202)
async def submit_comment(note_id: str, body: CommentCreate, request: Request):
    return await PublicController.submit_comment(request, note_id, body)


@router.get("/sections/{section_slug}", summary="Notas publicadas de una sección")
async def section(section_slug: str, page: int = Query(1, ge=1), size: int = Query(12, ge=1, le=50),
                  session: AsyncSession = Depends(get_session)):
    return await PublicController.section(session, section_slug, page, size)


@router.get("/sections/{section_slug}/{note_slug}", response_model=PublicNote,
            summary="Nota pública. Registra la vista interna; `views` solo viene si el contador público está encendido")
async def note(section_slug: str, note_slug: str, request: Request, session: AsyncSession = Depends(get_session)):
    return await PublicController.note(session, request, section_slug, note_slug)
