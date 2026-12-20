from pymongo import ASCENDING, DESCENDING

from app.models.mongo.collections import COMMENTS, DAILY_STATS, EVENTS, MEDIA, NOTES


def build_indexes(settings) -> list[tuple[str, list, dict]]:
    """(colección, claves, opciones) — se aplican al arrancar, son idempotentes."""
    return [
        # Rutas limpias: /{seccion}/{slug} único por sección
        (NOTES, [("section_slug", ASCENDING), ("slug", ASCENDING)], {"unique": True}),
        (NOTES, [("section_slug", ASCENDING), ("slug_history", ASCENDING)], {}),
        (NOTES, [("status", ASCENDING), ("published_at", DESCENDING)], {}),
        (NOTES, [("section_slug", ASCENDING), ("status", ASCENDING), ("published_at", DESCENDING)], {}),
        (NOTES, [("author_id", ASCENDING), ("status", ASCENDING), ("updated_at", DESCENDING)], {}),
        (NOTES, [("stats.views_total", DESCENDING)], {}),
        (COMMENTS, [("note_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)], {}),
        (COMMENTS, [("status", ASCENDING), ("created_at", DESCENDING)], {}),
        (MEDIA, [("owner_id", ASCENDING), ("created_at", DESCENDING)], {}),
        (EVENTS, [("ts", ASCENDING)], {"expireAfterSeconds": settings.event_retention_days * 86400}),
        (EVENTS, [("type", ASCENDING), ("ts", DESCENDING)], {}),
        (EVENTS, [("note_id", ASCENDING), ("ts", DESCENDING)], {}),
        (DAILY_STATS, [("date", ASCENDING), ("note_id", ASCENDING)], {"unique": True}),
    ]
