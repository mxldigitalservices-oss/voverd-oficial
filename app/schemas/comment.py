from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import CommentStatus


class CommentCreate(BaseModel):
    author_name: str = Field(min_length=2, max_length=80)
    body: str = Field(min_length=2, max_length=1000)
    website: str | None = Field(default=None, description="Campo trampa anti-bots: debe venir vacío")


class CommentPublic(BaseModel):
    id: str
    author_name: str
    body: str
    created_at: datetime


class CommentAdmin(CommentPublic):
    note_id: str
    status: CommentStatus


class CommentSubmitted(BaseModel):
    id: str | None = None
    status: CommentStatus
    message: str
