import re
import unicodedata

# Slugs que no pueden usarse como sección porque chocan con rutas del sistema
RESERVED_SECTION_SLUGS = {
    "api", "media", "docs", "redoc", "openapi.json", "admin", "panel", "health",
    "sitemap.xml", "robots.txt", "static", "assets", "login", "logout",
}


def slugify(text: str, max_length: int = 80) -> str:
    """'Año Nuevo: Reconocimiento a Veteranos' -> 'ano-nuevo-reconocimiento-a-veteranos'."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return text[:max_length].strip("-")


def normalize_name(text: str) -> str:
    """Clave de comparación para nombres: sin tildes, minúsculas, espacios colapsados."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.lower()).strip()
