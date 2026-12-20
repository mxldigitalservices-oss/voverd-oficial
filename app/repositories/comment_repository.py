from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.models.enums import CommentStatus
from app.models.mongo.collections import COMMENTS


class CommentRepository:
    def __init__(self, db: AsyncDatabase):
        self.col = db[COMMENTS]

    async def insert(self, doc: dict) -> dict:
        result = await self.col.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def get(self, oid: ObjectId) -> dict | None:
        return await self.col.find_one({"_id": oid})

    async def list_approved(self, note_id: str, skip: int, limit: int) -> tuple[list[dict], int]:
        query = {"note_id": note_id, "status": CommentStatus.APPROVED.value}
        items = await self.col.find(query).sort("created_at", ASCENDING).skip(skip).limit(limit).to_list(length=limit)
        return items, await self.col.count_documents(query)

    async def list_by_status(self, status: str, skip: int, limit: int) -> tuple[list[dict], int]:
        query = {"status": status}
        items = await self.col.find(query).sort("created_at", DESCENDING).skip(skip).limit(limit).to_list(length=limit)
        return items, await self.col.count_documents(query)

    async def set_status(self, oid: ObjectId, status: str) -> dict | None:
        from pymongo import ReturnDocument

        return await self.col.find_one_and_update(
            {"_id": oid}, {"$set": {"status": status}}, return_document=ReturnDocument.BEFORE
        )

    async def count_pending(self) -> int:
        return await self.col.count_documents({"status": CommentStatus.PENDING.value})
