from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import Role
from app.models.sql import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_name_key(self, name_key: str) -> User | None:
        result = await self.session.execute(select(User).where(User.name_key == name_key).limit(1))
        return result.scalar_one_or_none()

    async def get_by_cedula(self, cedula: str) -> User | None:
        result = await self.session.execute(select(User).where(User.cedula == cedula))
        return result.scalar_one_or_none()

    async def list_all(self) -> list[User]:
        result = await self.session.execute(select(User).order_by(User.position.asc().nulls_last(), User.full_name))
        return list(result.scalars())

    async def list_leadership(self) -> list[User]:
        result = await self.session.execute(
            select(User).where(User.position.is_not(None), User.is_active.is_(True)).order_by(User.position, User.full_name)
        )
        return list(result.scalars())

    async def count_by_role(self, role: Role) -> int:
        result = await self.session.execute(select(func.count()).select_from(User).where(User.role == role))
        return int(result.scalar_one())

    async def add(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user
