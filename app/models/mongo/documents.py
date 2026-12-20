"""Constructores de documentos MongoDB (la forma canónica de cada colección)."""
from datetime import datetime
from typing import Any

from app.models.enums import CommentStatus, NoteStatus


def new_note_document(
    *,
    section_slug: str,
    slug: str,
    title: str,
    summary: str | None,
    body: str,
    tags: list[str],
    cover: dict | None,
    media: list[dict],
    embeds: list[dict],
    seo: dict,
    author_id: int,
    author_name: str,
    signature: dict,
    status: NoteStatus,
    now: datetime,
) -> dict[str, Any]:
    published = status == NoteStatus.PUBLISHED
    return {
        "section_slug": section_slug,
        "slug": slug,
        "slug_history": [],
        "title": title,
        "summary": summary,
        "body": body,
        "tags": tags,
        "cover": cover,
        "media": media,
        "embeds": embeds,
        "seo": seo,
        "author_id": author_id,
        "author_name": author_name,
        "signature": signature,  # firma nominal obligatoria al pie
        "status": status.value,
        "created_at": now,
        "updated_at": now,
        "submitted_at": now if status == NoteStatus.PENDING else None,
        "published_at": now if published else None,
        "review": {"by_id": author_id, "by_name": author_name, "at": now, "note": None} if published else None,
        # Conteo interno perpetuo (nunca se reinicia; el toggle solo afecta lo público)
        "stats": {"views_total": 0, "unique_total": 0, "comments_total": 0},
    }


def new_comment_document(
    *, note_id: str, author_name: str, body: str, status: CommentStatus, visitor: str, now: datetime
) -> dict[str, Any]:
    return {
        "note_id": note_id,
        "author_name": author_name,
        "body": body,
        "status": status.value,
        "visitor": visitor,
        "created_at": now,
    }


def new_media_document(
    *,
    owner_id: int,
    kind: str,
    url: str,
    poster_url: str | None,
    width: int | None,
    height: int | None,
    duration: float | None,
    size_bytes: int,
    original_size_bytes: int,
    now: datetime,
) -> dict[str, Any]:
    if width and height:
        ratio = width / height
        orientation = "portrait" if ratio < 0.95 else "landscape" if ratio > 1.05 else "square"
    else:
        orientation = None
    aspect = {"portrait": "9/16", "landscape": "16/9", "square": "1/1"}.get(orientation or "")
    return {
        "owner_id": owner_id,
        "kind": kind,
        "url": url,
        "poster_url": poster_url,
        "width": width,
        "height": height,
        "duration": duration,
        "orientation": orientation,
        "aspect": aspect,  # el frontend lo usa como CSS aspect-ratio del contenedor
        "size_bytes": size_bytes,
        "original_size_bytes": original_size_bytes,
        "created_at": now,
    }
