from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.controllers.media_controller import MediaController
from app.core.dependencies import require_roles
from app.core.sessions import SessionUser
from app.models.enums import AUTHOR_ROLES
from app.schemas.common import Page
from app.schemas.media import EmbedPreview, EmbedPreviewRequest, MediaOut

router = APIRouter(prefix="/media", tags=["Multimedia"])
author = require_roles(*AUTHOR_ROLES)


@router.post("/upload", response_model=MediaOut, status_code=201,
             summary="Subir video (máx. 1 min, se comprime con FFmpeg) o imagen (se optimiza a WebP)")
async def upload(file: UploadFile = File(...), user: SessionUser = Depends(author)):
    return await MediaController.upload(user, file)


@router.get("", response_model=Page[MediaOut], summary="Mi biblioteca multimedia")
async def library(page: int = Query(1, ge=1), size: int = Query(24, ge=1, le=100),
                  user: SessionUser = Depends(author)):
    return await MediaController.list(user, page, size)


@router.post("/embed-preview", response_model=EmbedPreview,
             summary="Validar un enlace de YouTube/Instagram/TikTok/Facebook/X y obtener su embed")
async def embed_preview(body: EmbedPreviewRequest, _: SessionUser = Depends(author)):
    return MediaController.preview_embed(body.url)
