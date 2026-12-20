from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class MediaOut(BaseModel):
    id: str
    kind: Literal["video", "image"]
    url: str
    poster_url: str | None = None
    width: int | None = None
    height: int | None = None
    duration: float | None = None
    orientation: str | None = None
    aspect: str | None = None
    size_bytes: int
    original_size_bytes: int
    created_at: datetime


class EmbedPreviewRequest(BaseModel):
    url: str


class EmbedPreview(BaseModel):
    provider: str
    url: str
    embed_url: str
    aspect: str
