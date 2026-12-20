import asyncio
import logging

from app.core.config import get_settings
from app.services.counter_service import CounterService
from app.services.event_buffer import EventBuffer

logger = logging.getLogger("vove.flush")


class FlushWorker:
    """Tarea de fondo: vuelca contadores y eventos de Redis a MongoDB."""

    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="vove-flush-worker")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            await self._task
        await self._flush_once()  # último vaciado antes de apagar

    async def _flush_once(self) -> None:
        for name, job in (("contadores", CounterService.flush), ("eventos", EventBuffer.flush)):
            try:
                await job()
            except Exception:
                logger.exception("Fallo al volcar %s; se reintentará", name)

    async def _run(self) -> None:
        interval = get_settings().flush_interval_seconds
        while not self._stop.is_set():
            await self._flush_once()
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass
