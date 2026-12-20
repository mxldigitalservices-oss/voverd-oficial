from fastapi import UploadFile

from app.core.sessions import SessionUser
from app.schemas.common import Page
from app.schemas.media import EmbedPreview, MediaOut
from app.services.media_service import MediaService
from app.utils.serializers import media_out


class MediaController:
    @staticmethod
    async def upload(user: SessionUser, file: UploadFile) -> MediaOut:
        return MediaOut(**media_out(await MediaService().upload(user, file)))

    @staticmethod
    async def list(user: SessionUser, page: int, size: int) -> Page[MediaOut]:
        items, total = await MediaService().list(user, page, size)
        return Page[MediaOut](items=[MediaOut(**media_out(d)) for d in items], total=total, page=page, size=size)

    @staticmethod
    def preview_embed(url: str) -> EmbedPreview:
        return EmbedPreview(**MediaService.preview_embed(url))
