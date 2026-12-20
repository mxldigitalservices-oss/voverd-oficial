"""Conteo dual a prueba de tráfico masivo.

Escritura: cada vista incrementa contadores en Redis (O(1), sin tocar MongoDB).
Un worker en segundo plano vuelca esos contadores a MongoDB cada pocos segundos.
Lectura: total perpetuo en Mongo + lo pendiente en Redis.
"""
import logging
from datetime import date

from bson import ObjectId

from app.db.mongo import get_mongo_db
from app.db.redis_client import get_redis
from app.repositories.counter_repository import CounterRepository
from app.repositories.note_repository import NoteRepository

logger = logging.getLogger("vove.counter")

_DIRTY = "cnt:dirty"
_SITE = "cnt:site:v"


def _v(note_id: str) -> str:
    return f"cnt:v:{note_id}"


def _u(note_id: str) -> str:
    return f"cnt:u:{note_id}"


class CounterService:
    @staticmethod
    async def register_view(note_id: str | None, visitor: str) -> None:
        r = get_redis()
        pipe = r.pipeline()
        pipe.incr(_SITE)
        if note_id:
            pipe.incr(_v(note_id))
            pipe.sadd(_DIRTY, note_id)
        await pipe.execute()
        if note_id:
            # Único por visitante y nota durante 24 h
            if await r.set(f"cnt:uv:{note_id}:{visitor}", 1, nx=True, ex=86400):
                await r.incr(_u(note_id))

    @staticmethod
    async def pending_views(note_ids: list[str]) -> dict[str, int]:
        if not note_ids:
            return {}
        values = await get_redis().mget([_v(i) for i in note_ids])
        return {i: int(v or 0) for i, v in zip(note_ids, values)}

    @classmethod
    async def public_views(cls, notes: list[dict]) -> dict[str, int]:
        """Total perpetuo (Mongo) + pendiente (Redis) para un conjunto de notas."""
        ids = [str(n["_id"]) for n in notes]
        pending = await cls.pending_views(ids)
        return {str(n["_id"]): int(n.get("stats", {}).get("views_total", 0)) + pending[str(n["_id"])] for n in notes}

    @staticmethod
    async def flush() -> None:
        r = get_redis()
        db = get_mongo_db()
        notes, counters = NoteRepository(db), CounterRepository(db)
        today = date.today()

        while True:
            ids = await r.spop(_DIRTY, 500)
            if not ids:
                break
            for note_id in ids:
                views = int(await r.getdel(_v(note_id)) or 0)
                uniques = int(await r.getdel(_u(note_id)) or 0)
                if not (views or uniques):
                    continue
                try:
                    await notes.inc_stats(ObjectId(note_id), views, uniques)
                    await counters.inc_daily(today, note_id, views, uniques)
                except Exception:
                    # No se pierde nada: se devuelve a Redis y se reintenta en el próximo ciclo
                    await r.incrby(_v(note_id), views)
                    await r.incrby(_u(note_id), uniques)
                    await r.sadd(_DIRTY, note_id)
                    raise

        site_views = int(await r.getdel(_SITE) or 0)
        if site_views:
            try:
                await counters.inc_site(site_views)
            except Exception:
                await r.incrby(_SITE, site_views)
                raise

    @staticmethod
    async def site_total() -> int:
        pending = int(await get_redis().get(_SITE) or 0)
        return await CounterRepository(get_mongo_db()).site_total() + pending
