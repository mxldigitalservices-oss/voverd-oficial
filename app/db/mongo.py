import logging

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure

from app.core.config import get_settings
from app.models.mongo.indexes import build_indexes

logger = logging.getLogger("vove.mongo")

_client: AsyncMongoClient | None = None


def init_mongo() -> None:
    global _client
    s = get_settings()
    _client = AsyncMongoClient(
        s.mongo_url,
        maxPoolSize=s.mongo_max_pool,
        serverSelectionTimeoutMS=5000,
        tz_aware=True,
    )


def get_mongo_db() -> AsyncDatabase:
    if _client is None:
        raise RuntimeError("MongoDB no inicializado")
    return _client[get_settings().mongo_db]


async def ensure_indexes() -> None:
    db = get_mongo_db()
    for collection, keys, options in build_indexes(get_settings()):
        try:
            await db[collection].create_index(keys, **options)
        except OperationFailure as exc:  # p. ej. cambio de TTL en un índice existente
            logger.warning("Índice en %s no actualizado: %s", collection, exc)


async def check() -> None:
    await get_mongo_db().command("ping")


async def close_mongo() -> None:
    if _client is not None:
        await _client.close()
