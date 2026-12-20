"""Flujo editorial.

* ADMIN_GENERAL (Juan Fructuoso): publica de forma libre y directa (bypass total).
* COLABORADOR / DIRECTIVA: la nota queda PENDIENTE y el Administrador General la aprueba
  con un solo clic (POST /notes/{id}/approve). La firma nominal del autor es obligatoria
  y se fija desde su perfil: no puede ser editada ni omitida.
"""
from bson import ObjectId
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.sessions import SessionUser
from app.db.mongo import get_mongo_db
from app.models.enums import AUTHOR_ROLES, MODERATOR_ROLES, NoteStatus, Role
from app.models.mongo.documents import new_note_document
from app.repositories.media_repository import MediaRepository
from app.repositories.note_repository import NoteRepository
from app.repositories.section_repository import SectionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.note import NoteCreate, NoteUpdate
from app.utils.clock import utcnow
from app.utils.embeds import EmbedError, parse_embed
from app.utils.ids import to_object_id
from app.utils.serializers import media_ref
from app.utils.slug import slugify

_EDITABLE_BY_AUTHOR = {NoteStatus.DRAFT.value, NoteStatus.PENDING.value, NoteStatus.REJECTED.value}


class NoteService:
    def __init__(self, session: AsyncSession):
        db = get_mongo_db()
        self.notes = NoteRepository(db)
        self.media = MediaRepository(db)
        self.sections = SectionRepository(session)
        self.users = UserRepository(session)

    # ------------------------------------------------------------------ helpers
    async def _get(self, note_id: str) -> dict:
        note = await self.notes.get(to_object_id(note_id, "note_id"))
        if not note:
            raise NotFound("Nota no encontrada")
        return note

    @staticmethod
    def _is_admin(user: SessionUser) -> bool:
        return user.role == Role.ADMIN_GENERAL

    async def _unique_slug(self, section_slug: str, base: str, exclude_id: ObjectId | None = None) -> str:
        root = slugify(base, 80) or "nota"
        slug, n = root, 2
        while await self.notes.slug_taken(section_slug, slug, exclude_id):
            suffix = f"-{n}"
            slug, n = f"{root[: 80 - len(suffix)]}{suffix}", n + 1
        return slug

    async def _explicit_slug(self, section_slug: str, slug: str, exclude_id: ObjectId | None = None) -> str:
        clean = slugify(slug, 80)
        if not clean:
            raise ValidationFailed("Slug inválido")
        if await self.notes.slug_taken(section_slug, clean, exclude_id):
            raise Conflict("Ese slug ya existe en la sección")
        return clean

    async def _resolve_media(self, media_ids: list[str], user: SessionUser) -> list[dict]:
        oids = [to_object_id(m, "media_id") for m in media_ids]
        docs = {d["_id"]: d for d in await self.media.get_many(oids)}
        refs = []
        for oid in oids:
            doc = docs.get(oid)
            if not doc:
                raise ValidationFailed(f"Multimedia {oid} no existe")
            if not self._is_admin(user) and doc["owner_id"] != user.id:
                raise Forbidden("Solo puedes adjuntar multimedia que subiste tú")
            refs.append(media_ref(doc))
        return refs

    @staticmethod
    def _build_embeds(urls: list[str]) -> list[dict]:
        try:
            return [parse_embed(u) for u in urls]
        except EmbedError as exc:
            raise ValidationFailed(str(exc)) from None

    async def _cover(self, cover_media_id: str | None, media: list[dict], user: SessionUser) -> dict | None:
        if cover_media_id:
            return (await self._resolve_media([cover_media_id], user))[0]
        return media[0] if media else None

    def _assert_can_view(self, user: SessionUser, note: dict) -> None:
        if user.role in MODERATOR_ROLES or note["author_id"] == user.id:
            return
        raise Forbidden("No tienes acceso a esta nota")

    # ------------------------------------------------------------------ crear / leer
    async def create(self, user: SessionUser, data: NoteCreate) -> dict:
        if user.role not in AUTHOR_ROLES:
            raise Forbidden("Tu rol no puede redactar notas")
        section = await self.sections.get_by_slug(data.section_slug)
        if not section or not section.is_active:
            raise NotFound("Sección no encontrada")

        author = await self.users.get(user.id)
        if not author or not author.is_active:
            raise Forbidden("Usuario inactivo")
        signature = {"name": author.full_name, "title": author.position_title}  # firma nominal obligatoria

        media = await self._resolve_media(data.media_ids, user)
        slug = (
            await self._explicit_slug(section.slug, data.slug)
            if data.slug
            else await self._unique_slug(section.slug, data.title)
        )

        if not data.publish:
            status = NoteStatus.DRAFT
        elif self._is_admin(user):
            status = NoteStatus.PUBLISHED  # bypass total
        else:
            status = NoteStatus.PENDING

        doc = new_note_document(
            section_slug=section.slug,
            slug=slug,
            title=data.title.strip(),
            summary=data.summary,
            body=data.body,
            tags=[t.strip().lower() for t in data.tags if t.strip()],
            cover=await self._cover(data.cover_media_id, media, user),
            media=media,
            embeds=self._build_embeds(data.embed_urls),
            seo=data.seo.model_dump(),
            author_id=author.id,
            author_name=author.full_name,
            signature=signature,
            status=status,
            now=utcnow(),
        )
        return await self.notes.insert(doc)

    async def get_for_user(self, user: SessionUser, note_id: str) -> dict:
        note = await self._get(note_id)
        self._assert_can_view(user, note)
        return note

    async def list_mine(self, user: SessionUser, status: str | None, page: int, size: int):
        query: dict = {"author_id": user.id}
        if status:
            query["status"] = status
        return await self.notes.find(query, skip=(page - 1) * size, limit=size, projection={"body": 0})

    async def list_all(self, status: str | None, section: str | None, page: int, size: int):
        query: dict = {}
        if status:
            query["status"] = status
        if section:
            query["section_slug"] = section
        return await self.notes.find(query, skip=(page - 1) * size, limit=size, projection={"body": 0})

    async def pending_queue(self, page: int, size: int):
        return await self.notes.find(
            {"status": NoteStatus.PENDING.value},
            skip=(page - 1) * size,
            limit=size,
            sort=[("submitted_at", 1)],  # la más antigua primero
            projection={"body": 0},
        )

    # ------------------------------------------------------------------ editar
    async def update(self, user: SessionUser, note_id: str, data: NoteUpdate) -> dict:
        note = await self._get(note_id)
        is_admin = self._is_admin(user)
        if not is_admin:
            if note["author_id"] != user.id:
                raise Forbidden("Solo puedes editar tus propias notas")
            if note["status"] not in _EDITABLE_BY_AUTHOR:
                raise Forbidden("Una nota publicada solo puede ser editada por el Administrador General")

        changes = data.model_dump(exclude_unset=True)
        sets: dict = {}
        ops: dict = {}

        for field in ("title", "summary", "body"):
            if field in changes and changes[field] is not None:
                sets[field] = changes[field].strip() if field == "title" else changes[field]
        if "tags" in changes and changes["tags"] is not None:
            sets["tags"] = [t.strip().lower() for t in changes["tags"] if t.strip()]
        if "seo" in changes and changes["seo"] is not None:
            sets["seo"] = data.seo.model_dump()
        if "embed_urls" in changes and changes["embed_urls"] is not None:
            sets["embeds"] = self._build_embeds(changes["embed_urls"])
        if "media_ids" in changes and changes["media_ids"] is not None:
            sets["media"] = await self._resolve_media(changes["media_ids"], user)
        if "media_ids" in changes or "cover_media_id" in changes:
            media = sets.get("media", note.get("media", []))
            sets["cover"] = await self._cover(changes.get("cover_media_id"), media, user)

        if changes.get("slug") and slugify(changes["slug"], 80) != note["slug"]:
            new_slug = await self._explicit_slug(note["section_slug"], changes["slug"], note["_id"])
            if note.get("published_at"):  # URL ya pública: la anterior queda como redirección permanente
                ops["$addToSet"] = {"slug_history": note["slug"]}
            sets["slug"] = new_slug

        if not is_admin and note["status"] == NoteStatus.REJECTED.value:
            sets["status"] = NoteStatus.DRAFT.value
            sets["review"] = None

        if not sets:
            raise ValidationFailed("No hay cambios que aplicar")
        sets["updated_at"] = utcnow()
        ops["$set"] = sets
        updated = await self.notes.apply(note["_id"], ops)
        return updated  # type: ignore[return-value]

    # ------------------------------------------------------------------ flujo de aprobación
    async def submit(self, user: SessionUser, note_id: str) -> dict:
        """El autor envía su borrador (o corrige una rechazada) para aprobación."""
        note = await self._get(note_id)
        if note["author_id"] != user.id:
            raise Forbidden("Solo el autor puede enviar la nota a aprobación")
        if self._is_admin(user):
            return await self.publish(user, note_id)  # el Administrador General no espera aprobación
        now = utcnow()
        updated = await self.notes.transition(
            note["_id"],
            [NoteStatus.DRAFT.value, NoteStatus.REJECTED.value],
            {"status": NoteStatus.PENDING.value, "submitted_at": now, "updated_at": now, "review": None},
        )
        if not updated:
            raise Conflict("La nota ya fue enviada o publicada")
        return updated

    async def approve(self, admin: SessionUser, note_id: str) -> dict:
        """Aprobación de un solo clic: PENDIENTE -> PUBLICADA, con la firma nominal del autor."""
        note = await self._get(note_id)
        if note["status"] != NoteStatus.PENDING.value:
            raise Conflict("Solo se pueden aprobar notas pendientes")
        return await self._publish(admin, note, [NoteStatus.PENDING.value], review_note=None)

    async def publish(self, admin: SessionUser, note_id: str) -> dict:
        """Publicación directa (bypass): desde borrador, pendiente o rechazada."""
        note = await self._get(note_id)
        return await self._publish(
            admin, note, [NoteStatus.DRAFT.value, NoteStatus.PENDING.value, NoteStatus.REJECTED.value], None
        )

    async def _publish(self, admin: SessionUser, note: dict, from_statuses: list[str], review_note: str | None) -> dict:
        signature = note.get("signature") or {}
        if not str(signature.get("name", "")).strip():
            raise ValidationFailed("La nota no tiene firma nominal; no puede publicarse")
        now = utcnow()
        updated = await self.notes.transition(
            note["_id"],
            from_statuses,
            {
                "status": NoteStatus.PUBLISHED.value,
                "published_at": note.get("published_at") or now,  # conserva la fecha original si se republica
                "updated_at": now,
                "review": {"by_id": admin.id, "by_name": admin.full_name, "at": now, "note": review_note},
            },
        )
        if not updated:
            raise Conflict("La nota cambió de estado mientras se procesaba (¿ya fue aprobada?)")
        return updated

    async def reject(self, admin: SessionUser, note_id: str, reason: str) -> dict:
        note = await self._get(note_id)
        now = utcnow()
        updated = await self.notes.transition(
            note["_id"],
            [NoteStatus.PENDING.value],
            {
                "status": NoteStatus.REJECTED.value,
                "updated_at": now,
                "review": {"by_id": admin.id, "by_name": admin.full_name, "at": now, "note": reason},
            },
        )
        if not updated:
            raise Conflict("Solo se pueden rechazar notas pendientes")
        return updated

    async def unpublish(self, admin: SessionUser, note_id: str) -> dict:
        note = await self._get(note_id)
        updated = await self.notes.transition(
            note["_id"], [NoteStatus.PUBLISHED.value], {"status": NoteStatus.DRAFT.value, "updated_at": utcnow()}
        )
        if not updated:
            raise Conflict("La nota no está publicada")
        return updated

    async def delete(self, user: SessionUser, note_id: str) -> None:
        note = await self._get(note_id)
        if not self._is_admin(user):
            if note["author_id"] != user.id or note["status"] not in (NoteStatus.DRAFT.value, NoteStatus.REJECTED.value):
                raise Forbidden("Solo puedes eliminar tus borradores o notas rechazadas")
        await self.notes.delete(note["_id"])
