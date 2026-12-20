import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.db import mongo, postgres, redis_client
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_metrics import RequestMetricsMiddleware
from app.routes import api_router
from app.services.bootstrap import bootstrap_system
from app.services.flush_service import FlushWorker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("vove")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.environment == "production" and settings.token_pepper.startswith("dev-only"):
        raise RuntimeError("TOKEN_PEPPER no configurado: define una cadena aleatoria larga en producción")

    postgres.init_engine()
    mongo.init_mongo()
    redis_client.init_redis()
    Path(settings.media_dir).mkdir(parents=True, exist_ok=True)

    await postgres.create_tables()
    await mongo.ensure_indexes()
    await bootstrap_system()

    worker = FlushWorker()
    worker.start()
    logger.info("VOVE RD API lista (%s)", settings.environment)
    try:
        yield
    finally:
        await worker.stop()
        await redis_client.close_redis()
        await mongo.close_mongo()
        await postgres.dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Backend oficial de Voto Veterano República Dominicana (VOVE RD).",
        lifespan=lifespan,
        docs_url="/docs" if settings.debug or settings.environment != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.debug or settings.environment != "production" else None,
    )

    # El orden importa: el último añadido es el más externo
    app.add_middleware(RequestMetricsMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    origins = settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    # Multimedia servida con caché larga (los archivos llevan UUID: nunca cambian)
    media_root = Path(settings.media_dir)
    media_root.mkdir(parents=True, exist_ok=True)
    app.mount(settings.media_url_prefix, StaticFiles(directory=media_root), name="media")

    @app.get("/health", include_in_schema=False)
    async def health():
        checks, ok = {}, True
        for name, probe in (("postgres", postgres.check), ("mongo", mongo.check), ("redis", _redis_ping)):
            try:
                await probe()
                checks[name] = "ok"
            except Exception as exc:  # noqa: BLE001
                ok = False
                checks[name] = f"error: {type(exc).__name__}"
        return JSONResponse({"status": "ok" if ok else "degraded", "checks": checks}, status_code=200 if ok else 503)

    @app.get("/robots.txt", include_in_schema=False)
    async def robots():
        base = settings.public_base_url.rstrip("/")
        return PlainTextResponse(f"User-agent: *\nAllow: /\nDisallow: {settings.api_prefix}/\nSitemap: {base}/sitemap.xml\n")

    @app.get("/sitemap.xml", include_in_schema=False)
    async def sitemap():
        from app.controllers.public_controller import PublicController
        from app.db.postgres import get_session_factory

        async with get_session_factory()() as session:
            return await PublicController.sitemap(session)

    return app


async def _redis_ping() -> None:
    await redis_client.get_redis().ping()


app = create_app()
