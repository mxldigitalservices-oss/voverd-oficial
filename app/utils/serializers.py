"""Documento Mongo -> diccionarios listos para los esquemas de respuesta."""


def media_ref(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "kind": doc["kind"],
        "url": doc["url"],
        "poster_url": doc.get("poster_url"),
        "width": doc.get("width"),
        "height": doc.get("height"),
        "duration": doc.get("duration"),
        "orientation": doc.get("orientation"),
        "aspect": doc.get("aspect"),
    }


def media_out(doc: dict) -> dict:
    return {**media_ref(doc), "size_bytes": doc["size_bytes"], "original_size_bytes": doc["original_size_bytes"],
            "created_at": doc["created_at"]}


def note_path(doc: dict) -> str:
    return f"/{doc['section_slug']}/{doc['slug']}"


def note_summary(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "section_slug": doc["section_slug"],
        "slug": doc["slug"],
        "path": note_path(doc),
        "title": doc["title"],
        "summary": doc.get("summary"),
        "status": doc["status"],
        "author_id": doc["author_id"],
        "author_name": doc["author_name"],
        "signature": doc["signature"],
        "cover": doc.get("cover"),
        "created_at": doc["created_at"],
        "updated_at": doc["updated_at"],
        "submitted_at": doc.get("submitted_at"),
        "published_at": doc.get("published_at"),
        "stats": doc.get("stats", {}),
    }


def note_private(doc: dict) -> dict:
    return {
        **note_summary(doc),
        "body": doc["body"],
        "tags": doc.get("tags", []),
        "media": doc.get("media", []),
        "embeds": doc.get("embeds", []),
        "seo": doc.get("seo", {}),
        "review": doc.get("review"),
    }


def note_public_summary(doc: dict, views: int | None) -> dict:
    return {
        "id": str(doc["_id"]),
        "section_slug": doc["section_slug"],
        "slug": doc["slug"],
        "path": note_path(doc),
        "title": doc["title"],
        "summary": doc.get("summary"),
        "cover": doc.get("cover"),
        "signature": doc["signature"],
        "published_at": doc.get("published_at"),
        "views": views,
    }


def note_public(doc: dict, views: int | None) -> dict:
    return {
        **note_public_summary(doc, views),
        "body": doc["body"],
        "tags": doc.get("tags", []),
        "media": doc.get("media", []),
        "embeds": doc.get("embeds", []),
        "seo": doc.get("seo", {}),
        "comments_total": doc.get("stats", {}).get("comments_total", 0),
        "canonical_path": note_path(doc),
    }
