"""Extracción de datos de la petición para analítica (sin guardar IP cruda)."""
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import Request

from app.core.security import visitor_hash

_TABLET = re.compile(r"iPad|Tablet", re.I)
_MOBILE = re.compile(r"Mobile|Android|iPhone|iPod", re.I)
_BOT = re.compile(r"bot|crawler|spider|slurp|facebookexternalhit|preview|headless", re.I)
_BROWSERS = [
    ("Edge", re.compile(r"Edg/")),
    ("Opera", re.compile(r"OPR/|Opera")),
    ("Chrome", re.compile(r"Chrome/|CriOS/")),
    ("Firefox", re.compile(r"Firefox/|FxiOS/")),
    ("Safari", re.compile(r"Safari/")),
]


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def parse_user_agent(ua: str) -> dict:
    device = "tablet" if _TABLET.search(ua) else "mobile" if _MOBILE.search(ua) else "desktop"
    browser = next((name for name, rx in _BROWSERS if rx.search(ua)), "otro")
    return {"device": device, "browser": browser, "is_bot": bool(_BOT.search(ua)) or not ua}


def referrer_host(referrer: str | None) -> str | None:
    if not referrer:
        return None
    host = (urlparse(referrer).hostname or "").lower()
    return host.removeprefix("www.") or None


def build_event(request: Request, event_type: str, **fields) -> dict:
    ua = request.headers.get("user-agent", "")
    parsed = parse_user_agent(ua)
    referrer = fields.pop("referrer", None) or request.headers.get("referer")
    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "type": event_type,
        "referrer_host": referrer_host(referrer),
        "country": request.headers.get("cf-ipcountry") or request.headers.get("x-vercel-ip-country"),
        "visitor": visitor_hash(client_ip(request), ua),
        **parsed,
        **fields,
    }
