from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers.auth_controller import AuthController
from app.core.dependencies import bearer_scheme, get_current_user
from app.core.sessions import SessionUser
from app.db.postgres import get_session
from app.schemas.auth import LoginRequest, LoginResponse, SessionInfo

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/login", response_model=LoginResponse, summary="Entrar con el token nominativo")
async def login(body: LoginRequest, session: AsyncSession = Depends(get_session)):
    return await AuthController.login(session, body)


@router.post("/logout", status_code=204, summary="Cerrar la sesión actual")
async def logout(
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    _: SessionUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    await AuthController.logout(session, creds.credentials)
    return Response(status_code=204)


@router.get("/me", response_model=SessionInfo, summary="Usuario de la sesión actual")
async def me(user: SessionUser = Depends(get_current_user)):
    return AuthController.me(user)
