from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # --- App ---
    app_name: str = "VOVE RD API"
    environment: str = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    public_base_url: str = "http://localhost:8000"
    cors_origins: str = "*"

    # --- Bases de datos ---
    database_url: str = "postgresql://postgres:postgres@localhost:5432/vove"
    pg_pool_size: int = 10
    pg_max_overflow: int = 20
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "vove"
    mongo_max_pool: int = 100
    redis_url: str = "redis://localhost:6379/0"
    redis_max_connections: int = 100

    # --- Seguridad ---
    token_pepper: str = "dev-only-change-me"
    session_ttl_seconds: int = 60 * 60 * 12
    token_cache_ttl_seconds: int = 300
    bootstrap_admin_name: str = "Juan Fructuoso"
    bootstrap_admin_token: str | None = None
    cedula_strict_validation: bool = False

    # --- Multimedia ---
    media_dir: str = "./data/media"
    media_url_prefix: str = "/media"
    max_video_seconds: int = 60
    max_upload_mb: int = 150
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    video_crf: int = 28
    video_max_side: int = 1280
    image_max_side: int = 1600
    max_concurrent_transcodes: int = 2
    transcode_timeout_seconds: int = 180

    # --- Tráfico / analítica ---
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10
    comments_require_moderation: bool = True
    event_retention_days: int = 400
    flush_interval_seconds: float = 5.0
    analytics_timezone: str = "America/Santo_Domingo"

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                url = "postgresql+asyncpg://" + url[len(prefix):]
                break
        # asyncpg no entiende `sslmode`; se traduce a connect_args en database_ssl
        parts = urlsplit(url)
        query = [(k, v) for k, v in parse_qsl(parts.query) if k != "sslmode"]
        return urlunsplit(parts._replace(query=urlencode(query)))

    @property
    def database_ssl(self) -> bool:
        return "sslmode=require" in self.database_url or "sslmode=verify" in self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
