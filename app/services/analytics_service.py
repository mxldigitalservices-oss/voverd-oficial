"""Analíticas duales.

* Panel de la directiva: lectura ejecutiva (alcance, producción editorial, comunidad).
* Panel de ingeniería: tráfico por fuente/UTM, dispositivos, auditoría SEO y rendimiento de la API.
"""
import math
from datetime import timedelta

from bson import ObjectId

from app.core.config import get_settings
from app.db.mongo import get_mongo_db
from app.db.redis_client import get_redis
from app.models.enums import CommentStatus, NoteStatus
from app.repositories.comment_repository import CommentRepository
from app.repositories.counter_repository import CounterRepository
from app.repositories.note_repository import NoteRepository
from app.services.counter_service import CounterService
from app.utils.clock import utcnow

_ORGANIC = r"(^|\.)(google|bing|duckduckgo|yahoo|ecosia|brave)\."


def _percentile(sorted_values: list[float], p: float) -> float:
    if not sorted_values:
        return 0.0
    k = max(0, min(len(sorted_values) - 1, math.ceil(p / 100 * len(sorted_values)) - 1))
    return round(sorted_values[k], 2)


class AnalyticsService:
    def __init__(self) -> None:
        db = get_mongo_db()
        self.tz = get_settings().analytics_timezone
        self.notes = NoteRepository(db)
        self.events = CounterRepository(db)
        self.comments = CommentRepository(db)

    def _base(self, days: int, **extra) -> dict:
        return {"ts": {"$gte": utcnow() - timedelta(days=days)}, "is_bot": False, **extra}

    # ================================================================ PANEL DE LA DIRECTIVA
    async def directiva_summary(self, days: int) -> dict:
        views_match = self._base(days, type="page_view")
        since = utcnow() - timedelta(days=days)

        by_day = await self.events.aggregate_events([
            {"$match": views_match},
            {"$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$ts", "timezone": self.tz}},
                "views": {"$sum": 1},
                "visitors": {"$addToSet": "$visitor"},
            }},
            {"$project": {"_id": 0, "date": "$_id", "views": 1, "visitors": {"$size": "$visitors"}}},
            {"$sort": {"date": 1}},
        ])
        by_section = await self.events.aggregate_events([
            {"$match": {**views_match, "section_slug": {"$ne": None}}},
            {"$group": {"_id": "$section_slug", "views": {"$sum": 1}}},
            {"$project": {"_id": 0, "section": "$_id", "views": 1}},
            {"$sort": {"views": -1}},
        ])
        top_period = await self.events.aggregate_events([
            {"$match": {**views_match, "note_id": {"$ne": None}}},
            {"$group": {"_id": "$note_id", "views": {"$sum": 1}}},
            {"$sort": {"views": -1}},
            {"$limit": 10},
        ])
        titles = {
            str(d["_id"]): d
            for d in await self.notes.find_many(
                [ObjectId(t["_id"]) for t in top_period], {"title": 1, "slug": 1, "section_slug": 1}
            )
        }
        top_notes_period = [
            {"note_id": t["_id"], "views": t["views"],
             "title": titles.get(t["_id"], {}).get("title"),
             "path": f"/{titles[t['_id']]['section_slug']}/{titles[t['_id']]['slug']}" if t["_id"] in titles else None}
            for t in top_period
        ]
        top_all_time, _ = await self.notes.find(
            {"status": NoteStatus.PUBLISHED.value}, limit=10, sort=[("stats.views_total", -1)],
            projection={"title": 1, "slug": 1, "section_slug": 1, "stats": 1},
        )
        by_status = await self.notes.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])
        authors = await self.notes.aggregate([
            {"$match": {"status": NoteStatus.PUBLISHED.value, "published_at": {"$gte": since}}},
            {"$group": {"_id": "$author_name", "published": {"$sum": 1}, "views": {"$sum": "$stats.views_total"}}},
            {"$project": {"_id": 0, "author": "$_id", "published": 1, "views": 1}},
            {"$sort": {"published": -1}},
        ])
        unique = await self.events.aggregate_events([
            {"$match": views_match}, {"$group": {"_id": "$visitor"}}, {"$count": "n"},
        ])

        return {
            "period_days": days,
            "views_total_internal": await CounterService.site_total(),  # perpetuo, privado
            "views_period": sum(d["views"] for d in by_day),
            "unique_visitors_period": unique[0]["n"] if unique else 0,
            "views_by_day": by_day,
            "views_by_section": by_section,
            "top_notes_period": top_notes_period,
            "top_notes_all_time": [
                {"note_id": str(n["_id"]), "title": n["title"], "path": f"/{n['section_slug']}/{n['slug']}",
                 "views_total": n.get("stats", {}).get("views_total", 0)}
                for n in top_all_time
            ],
            "notes_by_status": {row["_id"]: row["n"] for row in by_status},
            "pending_approvals": next((r["n"] for r in by_status if r["_id"] == NoteStatus.PENDING.value), 0),
            "pending_comments": await self.comments.count_pending(),
            "collaborator_output": authors,
        }

    # ================================================================ PANEL DE INGENIERÍA
    async def engineering_traffic(self, days: int) -> dict:
        match = self._base(days)

        def top(field_expr, limit=15):
            return [
                {"$group": {"_id": field_expr, "events": {"$sum": 1}}},
                {"$sort": {"events": -1}},
                {"$limit": limit},
            ]

        facets = await self.events.aggregate_events([
            {"$match": match},
            {"$facet": {
                "referrers": [{"$match": {"type": "page_view"}}, *top("$referrer_host")],
                "utm": [
                    {"$match": {"type": "page_view", "utm_source": {"$ne": None}}},
                    *top({"source": "$utm_source", "medium": "$utm_medium", "campaign": "$utm_campaign"}),
                ],
                "devices": [{"$match": {"type": "page_view"}}, *top("$device")],
                "browsers": [{"$match": {"type": "page_view"}}, *top("$browser")],
                "countries": [{"$match": {"type": "page_view"}}, *top("$country")],
                "landing_pages": [{"$match": {"type": "page_view"}}, *top("$path", 25)],
                "organic_landing_pages": [
                    {"$match": {"type": "page_view", "referrer_host": {"$regex": _ORGANIC}}}, *top("$path", 25),
                ],
                "engagement": [{"$match": {"type": {"$ne": "page_view"}}}, *top("$type")],
                "by_hour": [
                    {"$match": {"type": "page_view"}},
                    {"$group": {"_id": {"$hour": {"date": "$ts", "timezone": self.tz}}, "views": {"$sum": 1}}},
                    {"$sort": {"_id": 1}},
                ],
            }},
        ])
        data = facets[0] if facets else {}

        def label(rows, key="events"):
            return [{"key": r["_id"], key: r[key]} for r in rows]

        return {
            "period_days": days,
            "referrers": label(data.get("referrers", [])),
            "utm": [{**(r["_id"] or {}), "events": r["events"]} for r in data.get("utm", [])],
            "devices": label(data.get("devices", [])),
            "browsers": label(data.get("browsers", [])),
            "countries": label(data.get("countries", [])),
            "landing_pages": label(data.get("landing_pages", [])),
            "organic_landing_pages": label(data.get("organic_landing_pages", [])),
            "engagement": label(data.get("engagement", [])),
            "views_by_hour_local": [{"hour": r["_id"], "views": r["views"]} for r in data.get("by_hour", [])],
        }

    async def engineering_seo(self) -> dict:
        notes, total = await self.notes.find(
            {"status": NoteStatus.PUBLISHED.value}, limit=1000, sort=[("published_at", -1)],
            projection={"title": 1, "slug": 1, "section_slug": 1, "summary": 1, "seo": 1, "cover": 1,
                        "tags": 1, "body": 1, "stats": 1},
        )
        audited, issue_counts = [], {}
        for n in notes:
            seo = n.get("seo") or {}
            title = seo.get("title") or n["title"]
            description = seo.get("description") or n.get("summary") or ""
            issues = []
            if not 20 <= len(title) <= 60:
                issues.append("title_length")
            if not description:
                issues.append("missing_description")
            elif not 70 <= len(description) <= 160:
                issues.append("description_length")
            if not (n.get("cover") or seo.get("og_image")):
                issues.append("missing_image")
            if len(n.get("body", "")) < 300:
                issues.append("thin_content")
            if len(n["slug"]) > 75:
                issues.append("slug_too_long")
            if not n.get("tags"):
                issues.append("missing_tags")
            for i in issues:
                issue_counts[i] = issue_counts.get(i, 0) + 1
            if issues:
                audited.append({"note_id": str(n["_id"]), "path": f"/{n['section_slug']}/{n['slug']}",
                                "views_total": n.get("stats", {}).get("views_total", 0), "issues": issues})
        audited.sort(key=lambda a: a["views_total"], reverse=True)  # primero lo que más tráfico recibe
        return {
            "notes_audited": len(notes),
            "published_total": total,
            "issue_counts": issue_counts,
            "notes_with_issues": audited[:100],
        }

    async def engineering_performance(self, days: int) -> dict:
        r = get_redis()
        routes = {}
        async for key in r.scan_iter(match="metrics:lat:*", count=200):
            values = sorted(float(v) for v in await r.lrange(key, 0, -1))
            routes[key.removeprefix("metrics:lat:")] = {
                "samples": len(values),
                "p50_ms": _percentile(values, 50),
                "p95_ms": _percentile(values, 95),
                "p99_ms": _percentile(values, 99),
                "max_ms": round(values[-1], 2) if values else 0,
            }
        status: dict[str, dict[str, int]] = {}
        for offset in range(days):
            day = (utcnow() - timedelta(days=offset)).date().isoformat()
            for field, count in (await r.hgetall(f"metrics:status:{day}")).items():
                route, klass = field.rsplit("|", 1)
                status.setdefault(route, {}).setdefault(klass, 0)
                status[route][klass] += int(count)
        for route, stats in routes.items():
            counts = status.get(route, {})
            total = sum(counts.values())
            stats["status_counts"] = counts
            stats["error_rate_5xx"] = round(counts.get("5xx", 0) / total, 4) if total else 0
        return {
            "period_days": days,
            "note": "Latencias sobre las últimas ~1000 peticiones por ruta; códigos de estado sobre el periodo.",
            "routes": dict(sorted(routes.items(), key=lambda kv: kv[1]["p95_ms"], reverse=True)),
        }
