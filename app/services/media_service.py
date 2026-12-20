import asyncio
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import NotFound, ValidationFailed
from app.core.sessions import SessionUser
from app.db.mongo import get_mongo_db
from app.models.enums import Role
from app.models.mongo.documents import new_media_document
from app.repositories.media_repository import MediaRepository
from app.utils import ffmpeg
from app.utils.clock import utcnow
from app.utils.embeds import EmbedError, parse_embed
from app.utils.ids import to_object_id

_transcode_slots: asyncio.Semaphore | None = None


def _slots() -> asyncio.Semaphore:
    global _transcode_slots
    if _transcode_slots is None:
        _transcode_slots = asyncio.Semaphore(get_settings().max_concurrent_transcodes)
    return _transcode_slots


def sniff_kind(head: bytes) -> str | None:
    """Detecta el tipo real por firma binaria (no se confía en Content-Type ni en la extensión)."""
    if head[4:8] == b"ftyp" or head[:4] == b"\x1a\x45\xdf\xa3":
        return "video"  # MP4/MOV/3GP o WebM/Matroska
    if head[:3] == b"\xff\xd8\xff" or head[:8] == b"\x89PNG\r\n\x1a\n" or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"):
        return "image"
    return None


class MediaService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.repo = MediaRepository(get_mongo_db())

    async def _receive(self, file: UploadFile, dest: Path) -> int:
        """Guarda el upload por trozos y corta si supera el máximo."""
        size = 0
        limit = self.settings.max_upload_bytes
        with dest.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise ValidationFailed(f"El archivo supera el máximo de {self.settings.max_upload_mb} MB")
                await asyncio.to_thread(out.write, chunk)
        return size

    async def upload(self, user: SessionUser, file: UploadFile) -> dict:
        root = Path(self.settings.media_dir)
        tmp_dir = root / "_tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp = tmp_dir / uuid.uuid4().hex

        outputs: list[Path] = []
        try:
            original_size = await self._receive(file, tmp)
            with tmp.open("rb") as fh:
                kind = sniff_kind(fh.read(16))
            if kind is None:
                raise ValidationFailed("Formato no soportado (video MP4/MOV/WebM o imagen JPG/PNG/WebP)")

            now = utcnow()
            rel_dir = Path(f"{now:%Y}/{now:%m}")
            (root / rel_dir).mkdir(parents=True, exist_ok=True)
            name = uuid.uuid4().hex

            try:
                if kind == "video":
                    doc = await self._process_video(user, tmp, root, rel_dir, name, original_size, outputs)
                else:
                    doc = await self._process_image(user, tmp, root, rel_dir, name, original_size, outputs)
            except ffmpeg.MediaToolError as exc:
                raise ValidationFailed(f"No se pudo procesar el archivo: {exc}") from None
        except Exception:
            for path in outputs:
                path.unlink(missing_ok=True)
            raise
        finally:
            tmp.unlink(missing_ok=True)

        return await self.repo.insert(doc)

    async def _process_video(self, user, tmp, root, rel_dir, name, original_size, outputs) -> dict:
        info = await ffmpeg.probe(tmp)
        duration = info["duration"]
        if duration is None:
            raise ValidationFailed("No se pudo determinar la duración del video")
        if duration > self.settings.max_video_seconds + 0.5:
            raise ValidationFailed(f"El video dura {duration:.0f} s; el máximo es {self.settings.max_video_seconds} s")

        video_path, poster_path = root / rel_dir / f"{name}.mp4", root / rel_dir / f"{name}.jpg"
        outputs.extend([video_path, poster_path])
        async with _slots():
            await ffmpeg.transcode_video(tmp, video_path)
        await ffmpeg.make_poster(video_path, poster_path)
        final = await ffmpeg.probe(video_path)  # dimensiones reales ya rotadas -> orientación correcta

        prefix = self.settings.media_url_prefix
        return new_media_document(
            owner_id=user.id,
            kind="video",
            url=f"{prefix}/{rel_dir.as_posix()}/{video_path.name}",
            poster_url=f"{prefix}/{rel_dir.as_posix()}/{poster_path.name}",
            width=final["width"],
            height=final["height"],
            duration=round(duration, 2),
            size_bytes=video_path.stat().st_size,
            original_size_bytes=original_size,
            now=utcnow(),
        )

    async def _process_image(self, user, tmp, root, rel_dir, name, original_size, outputs) -> dict:
        image_path = root / rel_dir / f"{name}.webp"
        outputs.append(image_path)
        try:
            async with _slots():
                await ffmpeg.compress_image(tmp, image_path)
            info = await ffmpeg.probe(image_path)
        except ffmpeg.MediaToolError:
            raise ValidationFailed("La imagen no es válida o no se pudo comprimir") from None

        prefix = self.settings.media_url_prefix
        return new_media_document(
            owner_id=user.id,
            kind="image",
            url=f"{prefix}/{rel_dir.as_posix()}/{image_path.name}",
            poster_url=None,
            width=info["width"],
            height=info["height"],
            duration=None,
            size_bytes=image_path.stat().st_size,
            original_size_bytes=original_size,
            now=utcnow(),
        )

    async def get(self, media_id: str) -> dict:
        doc = await self.repo.get(to_object_id(media_id, "media_id"))
        if not doc:
            raise NotFound("Archivo multimedia no encontrado")
        return doc

    async def list(self, user: SessionUser, page: int, size: int) -> tuple[list[dict], int]:
        owner = None if user.role == Role.ADMIN_GENERAL else user.id
        return await self.repo.list_by_owner(owner, (page - 1) * size, size)

    @staticmethod
    def preview_embed(url: str) -> dict:
        try:
            return parse_embed(url)
        except EmbedError as exc:
            raise ValidationFailed(str(exc)) from None
