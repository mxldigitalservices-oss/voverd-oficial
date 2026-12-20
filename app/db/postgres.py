from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_engine: AsyncEngine | None = None
_factory: async_sessionmaker[AsyncSession] | None = None


def init_engine() -> None:
    global _engine, _factory
    s = get_settings()
    connect_args = {"ssl": True} if s.database_ssl else {}
    _engine = create_async_engine(
        s.async_database_url,
        pool_size=s.pg_pool_size,
        max_overflow=s.pg_max_overflow,
        pool_pre_ping=True,
        echo=s.debug,
        connect_args=connect_args,
    )
    _factory = async_sessionmaker(_engine, expire_on_commit=False)


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _factory is None:
        raise RuntimeError("PostgreSQL no inicializado")
    return _factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """Una sesión por petición. Los servicios hacen commit explícito al escribir."""
    async with get_session_factory()() as session:
        yield session


async def create_tables() -> None:
    from app.models import sql  # noqa: F401  (registra los modelos en Base.metadata)

    assert _engine is not None
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def check() -> None:
    from sqlalchemy import text

    async with get_session_factory()() as session:
        await session.execute(text("SELECT 1"))


async def dispose_engine() -> None:
    if _engine is not None:
        await _engine.dispose()
