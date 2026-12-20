"""Modelos relacionales (PostgreSQL). Importar este paquete registra todas las tablas."""
from app.models.sql.access_token import AccessToken
from app.models.sql.section import Section, SlugRedirect
from app.models.sql.site_setting import SiteSetting
from app.models.sql.social_link import SocialLink
from app.models.sql.user import User

__all__ = ["AccessToken", "Section", "SlugRedirect", "SiteSetting", "SocialLink", "User"]
