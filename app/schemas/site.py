import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.slug import RESERVED_SECTION_SLUGS

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class SectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    description: str | None
    sort_order: int
    is_active: bool
    is_system: bool


class SectionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    description: str | None
    path: str = ""


class SectionCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=300)
    sort_order: int = 0

    @field_validator("slug")
    @classmethod
    def _valid_slug(cls, v: str) -> str:
        if not _SLUG_RE.match(v):
            raise ValueError("El slug solo admite minúsculas, números y guiones")
        if v in RESERVED_SECTION_SLUGS:
            raise ValueError("Slug reservado por el sistema")
        return v


class SectionUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=2, max_length=80)
    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=300)
    sort_order: int | None = None
    is_active: bool | None = None

    @field_validator("slug")
    @classmethod
    def _valid_slug(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not _SLUG_RE.match(v):
            raise ValueError("El slug solo admite minúsculas, números y guiones")
        if v in RESERVED_SECTION_SLUGS:
            raise ValueError("Slug reservado por el sistema")
        return v


class SocialLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    platform: str
    url: str
    label: str | None = None
    sort_order: int = 0


class SocialLinkCreate(BaseModel):
    user_id: int | None = Field(default=None, description="Vacío = enlace institucional")
    platform: str = Field(min_length=2, max_length=40)
    url: str = Field(min_length=8, max_length=500)
    label: str | None = Field(default=None, max_length=120)
    sort_order: int = 0

    @field_validator("url")
    @classmethod
    def _https(cls, v: str) -> str:
        if not v.lower().startswith(("https://", "http://")):
            raise ValueError("La URL debe comenzar con http:// o https://")
        return v


class PublicCounterToggle(BaseModel):
    enabled: bool


class PublicConfig(BaseModel):
    public_counter_enabled: bool
    sections: list[SectionPublic]
    social_links: list[SocialLinkOut]
    base_url: str
