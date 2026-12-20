"""Datos mínimos del sistema: secciones base, toggle y el Administrador General inicial."""
import logging

from app.core.config import get_settings
from app.core.security import generate_nominal_token, hash_token, token_hint
from app.db.postgres import get_session_factory
from app.models.enums import Role
from app.models.sql import AccessToken, Section, User
from app.repositories.section_repository import SectionRepository
from app.repositories.setting_repository import SettingRepository
from app.repositories.token_repository import TokenRepository
from app.repositories.user_repository import UserRepository
from app.services.settings_service import KEY_PUBLIC_COUNTER
from app.utils.slug import normalize_name

logger = logging.getLogger("vove.bootstrap")

DEFAULT_SECTIONS = [
    ("noticias", "Noticias", "Información y actualidad de la institución", 10),
    ("comunicados", "Comunicados", "Comunicados oficiales de la directiva", 20),
    ("multimedia", "Multimedia", "Videos y galerías", 30),
    ("comunidad", "Comunidad", "Voces y comentarios de la comunidad veterana", 40),
    ("directiva", "Directiva", "Estructura y posiciones institucionales", 50),
]


async def bootstrap_system() -> None:
    settings = get_settings()
    async with get_session_factory()() as session:
        sections = SectionRepository(session)
        for slug, title, description, order in DEFAULT_SECTIONS:
            if not await sections.get_by_slug(slug):
                await sections.add(
                    Section(slug=slug, title=title, description=description, sort_order=order, is_system=True)
                )

        # El contador público arranca APAGADO; el interno cuenta desde el primer día
        settings_repo = SettingRepository(session)
        if await settings_repo.get(KEY_PUBLIC_COUNTER) is None:
            await settings_repo.set(KEY_PUBLIC_COUNTER, "0")

        users = UserRepository(session)
        if await users.count_by_role(Role.ADMIN_GENERAL) == 0:
            name = settings.bootstrap_admin_name
            admin = await users.add(
                User(
                    full_name=name,
                    name_key=normalize_name(name),
                    role=Role.ADMIN_GENERAL,
                    position=1,
                    position_title="Administrador General",
                )
            )
            raw = settings.bootstrap_admin_token
            generated = raw is None or not raw.strip()
            if generated:
                raw = generate_nominal_token(name)
            elif len(raw) < 32:
                raise RuntimeError("BOOTSTRAP_ADMIN_TOKEN debe tener al menos 32 caracteres")
            await TokenRepository(session).add(
                AccessToken(user_id=admin.id, token_hash=hash_token(raw), token_hint=token_hint(raw), label="inicial")
            )
            if generated:
                logger.warning(
                    "TOKEN INICIAL DE %s (cópialo ahora, no se vuelve a mostrar): %s", name, raw
                )
        await session.commit()
