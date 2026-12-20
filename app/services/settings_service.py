import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.redis_client import get_redis
from app.repositories.setting_repository import SettingRepository

logger = logging.getLogger("vove.settings")

KEY_PUBLIC_COUNTER = "public_counter_enabled"
_CACHE_KEY = "setting:public_counter_enabled"


class SettingsService:
    """Interruptor (toggle) del contador público. El conteo interno nunca se detiene."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = SettingRepository(session)

    async def is_public_counter_enabled(self) -> bool:
        try:
            cached = await get_redis().get(_CACHE_KEY)
            if cached is not None:
                return cached == "1"
        except Exception:  # Redis caído: se degrada a PostgreSQL
            logger.warning("Redis no disponible al leer el toggle; usando PostgreSQL")
        value = await self.repo.get(KEY_PUBLIC_COUNTER)
        enabled = value == "1"
        try:
            await get_redis().set(_CACHE_KEY, "1" if enabled else "0")
        except Exception:
            pass
        return enabled

    async def set_public_counter(self, enabled: bool, user_id: int) -> bool:
        await self.repo.set(KEY_PUBLIC_COUNTER, "1" if enabled else "0", user_id)
        await self.session.commit()
        await get_redis().set(_CACHE_KEY, "1" if enabled else "0")
        return enabled
