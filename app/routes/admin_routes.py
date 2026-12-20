"""Administración (solo Administrador General): usuarios, tokens nominativos, secciones/slugs,
enlaces sociales fijos e interruptor del contador público."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers.site_controller import SiteController
from app.controllers.user_controller import UserController
from app.core.dependencies import require_roles
from app.core.sessions import SessionUser
from app.db.postgres import get_session
from app.models.enums import Role
from app.schemas.site import (
    PublicCounterToggle, SectionCreate, SectionOut, SectionUpdate, SocialLinkCreate, SocialLinkOut,
)
from app.schemas.user import ExtraTokenRequest, TokenIssued, TokenIssueRequest, TokenOut, UserOut, UserUpdate

router = APIRouter(prefix="/admin", tags=["Administración"])
admin_only = require_roles(Role.ADMIN_GENERAL)


# ---------------- Usuarios y tokens nominativos ----------------
@router.post("/users", response_model=TokenIssued, status_code=201,
             summary="Crear usuario y generar su token nominativo (ingresando su nombre)")
async def issue_token(body: TokenIssueRequest, admin: SessionUser = Depends(admin_only),
                      session: AsyncSession = Depends(get_session)):
    return await UserController.issue(session, admin, body)


@router.get("/users", response_model=list[UserOut], summary="Listar usuarios")
async def list_users(_: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    return await UserController.list_users(session)


@router.get("/users/{user_id}", response_model=UserOut)
async def get_user(user_id: int, _: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    return await UserController.get_user(session, user_id)


@router.patch("/users/{user_id}", response_model=UserOut, summary="Editar perfil, rol, posición o estado")
async def update_user(user_id: int, body: UserUpdate, admin: SessionUser = Depends(admin_only),
                      session: AsyncSession = Depends(get_session)):
    return await UserController.update(session, admin, user_id, body)


@router.post("/users/{user_id}/tokens", response_model=TokenIssued, status_code=201,
             summary="Emitir un token adicional a un usuario existente")
async def issue_extra_token(user_id: int, body: ExtraTokenRequest, admin: SessionUser = Depends(admin_only),
                            session: AsyncSession = Depends(get_session)):
    return await UserController.issue_extra(session, admin, user_id, body)


@router.get("/users/{user_id}/tokens", response_model=list[TokenOut])
async def list_tokens(user_id: int, _: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    return await UserController.list_tokens(session, user_id)


@router.delete("/tokens/{token_id}", status_code=204, summary="Revocar un token (efecto inmediato)")
async def revoke_token(token_id: int, _: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    await UserController.revoke_token(session, token_id)
    return Response(status_code=204)


# ---------------- Secciones y slugs ----------------
@router.get("/sections", response_model=list[SectionOut])
async def list_sections(_: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    return await SiteController.list_sections(session)


@router.post("/sections", response_model=SectionOut, status_code=201)
async def create_section(body: SectionCreate, _: SessionUser = Depends(admin_only),
                         session: AsyncSession = Depends(get_session)):
    return await SiteController.create_section(session, body)


@router.patch("/sections/{section_id}", response_model=SectionOut,
              summary="Editar sección (si cambia el slug, el anterior redirige para siempre)")
async def update_section(section_id: int, body: SectionUpdate, _: SessionUser = Depends(admin_only),
                         session: AsyncSession = Depends(get_session)):
    return await SiteController.update_section(session, section_id, body)


# ---------------- Enlaces sociales fijos ----------------
@router.get("/social-links", response_model=list[SocialLinkOut])
async def list_links(_: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    return await SiteController.list_links(session)


@router.post("/social-links", response_model=SocialLinkOut, status_code=201)
async def create_link(body: SocialLinkCreate, _: SessionUser = Depends(admin_only),
                      session: AsyncSession = Depends(get_session)):
    return await SiteController.create_link(session, body)


@router.delete("/social-links/{link_id}", status_code=204)
async def delete_link(link_id: int, _: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    await SiteController.delete_link(session, link_id)
    return Response(status_code=204)


# ---------------- Interruptor del contador público ----------------
@router.get("/settings/public-counter", summary="Estado del interruptor + total interno perpetuo")
async def get_counter(_: SessionUser = Depends(admin_only), session: AsyncSession = Depends(get_session)):
    return await SiteController.get_counter_state(session)


@router.put("/settings/public-counter", summary="Encender/apagar el contador público (el interno nunca se detiene)")
async def set_counter(body: PublicCounterToggle, admin: SessionUser = Depends(admin_only),
                      session: AsyncSession = Depends(get_session)):
    return await SiteController.set_counter(session, admin, body)
