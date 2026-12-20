from pydantic import BaseModel, Field

from app.models.enums import Role


class LoginRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200, description="Token nominativo")


class SessionInfo(BaseModel):
    id: int
    full_name: str
    role: Role
    position: int | None = None


class LoginResponse(BaseModel):
    access_token: str = Field(description="ID de sesión; enviar como `Authorization: Bearer <valor>`")
    token_type: str = "bearer"
    expires_in: int
    user: SessionInfo
