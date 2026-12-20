from typing import Literal

from pydantic import BaseModel, Field


class TrackEvent(BaseModel):
    """Evento enviado por el frontend (navigator.sendBeacon).

    Las vistas de notas se registran solas al pedir la nota: NO envíes `page_view` para ellas.
    """

    type: Literal["page_view", "video_play", "share", "outbound_click", "scroll_depth"]
    path: str = Field(max_length=300)
    section_slug: str | None = Field(default=None, max_length=80)
    note_id: str | None = Field(default=None, max_length=24)
    referrer: str | None = Field(default=None, max_length=500)
    utm_source: str | None = Field(default=None, max_length=80)
    utm_medium: str | None = Field(default=None, max_length=80)
    utm_campaign: str | None = Field(default=None, max_length=120)
    value: float | None = Field(default=None, description="Segundos vistos, % de scroll, etc.")
