from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sql import SiteSetting


class SettingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, key: str) -> str | None:
        row = await self.session.get(SiteSetting, key)
        return row.value if row else None

    async def set(self, key: str, value: str, user_id: int | None = None) -> None:
        row = await self.session.get(SiteSetting, key)
        if row:
            row.value = value
            row.updated_by = user_id
        else:
            self.session.add(SiteSetting(key=key, value=value, updated_by=user_id))
        await self.session.flush()
