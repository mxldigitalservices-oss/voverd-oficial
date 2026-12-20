from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import NoteStatus


class Seo(BaseModel):
    title: str | None = Field(default=None, max_length=70)
    description: str | None = Field(default=None, max_length=200)
    keywords: list[str] = Field(default_factory=list, max_length=15)
    og_image: str | None = Field(default=None, max_length=500)


class MediaRef(BaseModel):
    id: str
    kind: Literal["video", "image"]
    url: str
    poster_url: str | None = None
    width: int | None = None
    height: int | None = None
    duration: float | None = None
    orientation: str | None = None
    aspect: str | None = None


class EmbedRef(BaseModel):
    provider: str
    url: str
    embed_url: str
    aspect: str


class Signature(BaseModel):
    name: str
    title: str | None = None


class NoteCreate(BaseModel):
    section_slug: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=5, max_length=180)
    summary: str | None = Field(default=None, max_length=400)
    body: str = Field(min_length=1, max_length=50_000)
    slug: str | None = Field(default=None, max_length=80, description="Opcional; por defecto sale del título")
    tags: list[str] = Field(default_factory=list, max_length=12)
    media_ids: list[str] = Field(default_factory=list, max_length=10)
    cover_media_id: str | None = None
    embed_urls: list[str] = Field(default_factory=list, max_length=5)
    seo: Seo = Field(default_factory=Seo)
    publish: bool = Field(
        default=True,
        description="Administrador General: publica de inmediato. Colaborador: envía a aprobación. "
        "False guarda como borrador.",
    )


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=180)
    summary: str | None = Field(default=None, max_length=400)
    body: str | None = Field(default=None, min_length=1, max_length=50_000)
    slug: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = Field(default=None, max_length=12)
    media_ids: list[str] | None = Field(default=None, max_length=10)
    cover_media_id: str | None = None
    embed_urls: list[str] | None = Field(default=None, max_length=5)
    seo: Seo | None = None


class NoteReject(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class Review(BaseModel):
    by_id: int | None = None
    by_name: str | None = None
    at: datetime | None = None
    note: str | None = None


class NoteStats(BaseModel):
    views_total: int = 0
    unique_total: int = 0
    comments_total: int = 0


class NoteSummary(BaseModel):
    """Vista interna resumida (sin cuerpo). Incluye el conteo interno perpetuo."""

    id: str
    section_slug: str
    slug: str
    path: str
    title: str
    summary: str | None
    status: NoteStatus
    author_id: int
    author_name: str
    signature: Signature
    cover: MediaRef | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    published_at: datetime | None
    stats: NoteStats


class NoteOut(NoteSummary):
    body: str
    tags: list[str]
    media: list[MediaRef]
    embeds: list[EmbedRef]
    seo: Seo
    review: Review | None = None


class PublicNoteSummary(BaseModel):
    id: str
    section_slug: str
    slug: str
    path: str
    title: str
    summary: str | None
    cover: MediaRef | None
    signature: Signature
    published_at: datetime | None
    views: int | None = Field(default=None, description="Solo presente si el contador público está encendido")


class PublicNote(PublicNoteSummary):
    body: str
    tags: list[str]
    media: list[MediaRef]
    embeds: list[EmbedRef]
    seo: Seo
    comments_total: int = 0
    canonical_path: str
