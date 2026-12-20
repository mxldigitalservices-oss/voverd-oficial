import hashlib
import hmac
import secrets
from datetime import date

from app.core.config import get_settings
from app.utils.slug import slugify

TOKEN_PREFIX = "vove"


def generate_nominal_token(full_name: str) -> str:
    """Token nominativo: legible por prefijo de nombre + 192 bits de entropía.

    Ej.: vove_juan-fructuoso_Zk3...  (el nombre es solo una pista visual, no es secreto).
    """
    name_part = slugify(full_name, max_length=24) or "usuario"
    return f"{TOKEN_PREFIX}_{name_part}_{secrets.token_urlsafe(24)}"


def hash_token(token: str) -> str:
    pepper = get_settings().token_pepper.encode()
    return hmac.new(pepper, token.encode(), hashlib.sha256).hexdigest()


def token_hint(token: str) -> str:
    return token[-4:]


def new_session_id() -> str:
    return secrets.token_urlsafe(32)


def visitor_hash(ip: str, user_agent: str) -> str:
    """Huella anónima que rota cada día: sirve para únicos diarios sin rastrear personas."""
    salt = f"{get_settings().token_pepper}|{date.today().isoformat()}"
    return hashlib.sha256(f"{salt}|{ip}|{user_agent}".encode()).hexdigest()[:24]
