import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings
from app.models.enums import Role
from app.schemas.site import SocialLinkOut


def _normalize_cedula(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    digits = re.sub(r"\D", "", value)
    if len(digits) != 11:
        raise ValueError("La cédula debe tener 11 dígitos")
    if get_settings().cedula_strict_validation and not _cedula_checksum_ok(digits):
        raise ValueError("Cédula con dígito verificador inválido")
    return digits


def _cedula_checksum_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(digits[:10]):
        product = int(ch) * (1 if i % 2 == 0 else 2)
        total += product - 9 if product > 9 else product
    return (10 - total % 10) % 10 == int(digits[10])


def _normalize_phone(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    cleaned = ("+" if value.strip().startswith("+") else "") + re.sub(r"\D", "", value)
    if not 7 <= len(cleaned.lstrip("+")) <= 15:
        raise ValueError("Teléfono inválido")
    return cleaned


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    cedula: str | None
    phone: str | None
    role: Role
    position: int | None
    position_title: str | None
    is_active: bool
    created_at: datetime


class TokenIssueRequest(BaseModel):
    """Se genera un token nominativo ingresando el nombre de la persona."""

    full_name: str = Field(min_length=3, max_length=160, description="Nombre completo del titular del token")
    role: Role = Role.COLABORADOR
    cedula: str | None = None
    phone: str | None = None
    position: int | None = Field(default=None, ge=1, le=99, description="Jerarquía: 1, 2, 3...")
    position_title: str | None = Field(default=None, max_length=120)

    _cedula = field_validator("cedula")(_normalize_cedula)
    _phone = field_validator("phone")(_normalize_phone)


class ExtraTokenRequest(BaseModel):
    label: str | None = Field(default=None, max_length=120)


class TokenIssued(BaseModel):
    user: UserOut
    token_id: int
    token: str = Field(description="Valor en claro. Se muestra UNA sola vez; no se puede recuperar.")
    warning: str = "Guarda este token ahora: no volverá a mostrarse."


class TokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    token_hint: str
    label: str | None
    is_active: bool
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=160)
    cedula: str | None = None
    phone: str | None = None
    role: Role | None = None
    position: int | None = Field(default=None, ge=1, le=99)
    position_title: str | None = Field(default=None, max_length=120)
    is_active: bool | None = None

    _cedula = field_validator("cedula")(_normalize_cedula)
    _phone = field_validator("phone")(_normalize_phone)


class LeadershipOut(BaseModel):
    """Vista pública de la directiva: NUNCA incluye cédula ni teléfono."""

    full_name: str
    position: int
    position_title: str | None
    social_links: list[SocialLinkOut] = []
