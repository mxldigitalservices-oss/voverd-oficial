from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.models.mongo.collections import MEDIA


class MediaRepository:
    def __init__(self, db: AsyncDatabase):
        self.col = db[MEDIA]

    async def insert(self, doc: dict) -> dict:
        result = await self.col.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def get(self, oid: ObjectId) -> dict | None:
        return await self.col.find_one({"_id": oid})

    async def get_many(self, oids: list[ObjectId]) -> list[dict]:
        if not oids:
            return []
        return await self.col.find({"_id": {"$in": oids}}).to_list(length=len(oids))

    async def list_by_owner(self, owner_id: int | None, skip: int, limit: int) -> tuple[list[dict], int]:
        query = {} if owner_id is None else {"owner_id": owner_id}
        items = await self.col.find(query).sort("created_at", DESCENDING).skip(skip).limit(limit).to_list(length=limit)
        return items, await self.col.count_documents(query)
