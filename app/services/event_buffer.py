"""Buffer de eventos de analítica: Redis recibe, MongoDB persiste por lotes."""
import json
import logging
from datetime import datetime

from app.db.mongo import get_mongo_db
from app.db.redis_client import get_redis
from app.repositories.counter_repository import CounterRepository

logger = logging.getLogger("vove.events")

_BUFFER = "events:buf"
_MAX_BUFFER = 200_000  # protege la memoria de Redis ante picos extremos


class EventBuffer:
    @staticmethod
    async def push(event: dict) -> None:
        r = get_redis()
        await r.rpush(_BUFFER, json.dumps(event, default=str))
        await r.ltrim(_BUFFER, -_MAX_BUFFER, -1)

    @staticmethod
    async def flush(batch_size: int = 1000) -> int:
        r = get_redis()
        repo = CounterRepository(get_mongo_db())
        total = 0
        while True:
            raw_items = await r.lpop(_BUFFER, batch_size)
            if not raw_items:
                break
            docs = []
            for raw in raw_items:
                try:
                    doc = json.loads(raw)
                    doc["ts"] = datetime.fromisoformat(doc["ts"])
                    docs.append(doc)
                except (ValueError, KeyError):
                    logger.warning("Evento descartado por formato inválido")
            try:
                await repo.insert_events(docs)
            except Exception:
                await r.rpush(_BUFFER, *raw_items)  # reintento en el siguiente ciclo
                raise
            total += len(docs)
            if len(raw_items) < batch_size:
                break
        return total
