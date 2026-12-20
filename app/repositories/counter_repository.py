from datetime import date

from pymongo.asynchronous.database import AsyncDatabase

from app.models.mongo.collections import COUNTERS, DAILY_STATS, EVENTS, SITE_COUNTER_ID


class CounterRepository:
    """Contadores internos perpetuos + agregados diarios + eventos crudos."""

    def __init__(self, db: AsyncDatabase):
        self.counters = db[COUNTERS]
        self.daily = db[DAILY_STATS]
        self.events = db[EVENTS]

    async def inc_site(self, views: int) -> None:
        await self.counters.update_one({"_id": SITE_COUNTER_ID}, {"$inc": {"views_total": views}}, upsert=True)

    async def site_total(self) -> int:
        doc = await self.counters.find_one({"_id": SITE_COUNTER_ID})
        return int(doc["views_total"]) if doc else 0

    async def inc_daily(self, day: date, note_id: str, views: int, uniques: int) -> None:
        await self.daily.update_one(
            {"date": day.isoformat(), "note_id": note_id},
            {"$inc": {"views": views, "uniques": uniques}},
            upsert=True,
        )

    async def insert_events(self, docs: list[dict]) -> None:
        if docs:
            await self.events.insert_many(docs, ordered=False)

    async def aggregate_events(self, pipeline: list[dict]) -> list[dict]:
        cursor = await self.events.aggregate(pipeline)
        return await cursor.to_list(length=None)
