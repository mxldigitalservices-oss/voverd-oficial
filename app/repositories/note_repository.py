from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.models.enums import NoteStatus
from app.models.mongo.collections import NOTES


class NoteRepository:
    def __init__(self, db: AsyncDatabase):
        self.col = db[NOTES]

    async def insert(self, doc: dict) -> dict:
        result = await self.col.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def get(self, oid: ObjectId) -> dict | None:
        return await self.col.find_one({"_id": oid})

    async def get_published(self, section_slug: str, slug: str) -> dict | None:
        return await self.col.find_one(
            {"section_slug": section_slug, "slug": slug, "status": NoteStatus.PUBLISHED.value}
        )

    async def find_by_old_slug(self, section_slug: str, slug: str) -> dict | None:
        return await self.col.find_one(
            {"section_slug": section_slug, "slug_history": slug, "status": NoteStatus.PUBLISHED.value}
        )

    async def slug_taken(self, section_slug: str, slug: str, exclude_id: ObjectId | None = None) -> bool:
        query: dict[str, Any] = {"section_slug": section_slug, "$or": [{"slug": slug}, {"slug_history": slug}]}
        if exclude_id is not None:
            query["_id"] = {"$ne": exclude_id}
        return await self.col.find_one(query, projection={"_id": 1}) is not None

    async def find(
        self, query: dict, *, skip: int = 0, limit: int = 20, sort: list | None = None, projection: dict | None = None
    ) -> tuple[list[dict], int]:
        cursor = self.col.find(query, projection=projection).sort(sort or [("updated_at", DESCENDING)])
        items = await cursor.skip(skip).limit(limit).to_list(length=limit)
        total = await self.col.count_documents(query)
        return items, total

    async def find_many(self, oids: list[ObjectId], projection: dict | None = None) -> list[dict]:
        return await self.col.find({"_id": {"$in": oids}}, projection=projection).to_list(length=len(oids))

    async def apply(self, oid: ObjectId, ops: dict, extra_filter: dict | None = None) -> dict | None:
        """Aplica operadores Mongo ($set, $addToSet...) y devuelve el documento resultante."""
        query = {"_id": oid, **(extra_filter or {})}
        return await self.col.find_one_and_update(query, ops, return_document=ReturnDocument.AFTER)

    async def transition(self, oid: ObjectId, from_statuses: list[str], set_ops: dict) -> dict | None:
        """Cambio de estado atómico: solo ocurre si la nota sigue en uno de los estados esperados."""
        return await self.apply(oid, {"$set": set_ops}, {"status": {"$in": from_statuses}})

    async def inc_stats(self, oid: ObjectId, views: int, uniques: int) -> None:
        await self.col.update_one(
            {"_id": oid}, {"$inc": {"stats.views_total": views, "stats.unique_total": uniques}}
        )

    async def inc_comments(self, oid: ObjectId, delta: int) -> None:
        await self.col.update_one({"_id": oid}, {"$inc": {"stats.comments_total": delta}})

    async def delete(self, oid: ObjectId) -> bool:
        result = await self.col.delete_one({"_id": oid})
        return result.deleted_count == 1

    async def rename_section(self, old_slug: str, new_slug: str) -> None:
        await self.col.update_many({"section_slug": old_slug}, {"$set": {"section_slug": new_slug}})

    async def aggregate(self, pipeline: list[dict]) -> list[dict]:
        cursor = await self.col.aggregate(pipeline)
        return await cursor.to_list(length=None)
