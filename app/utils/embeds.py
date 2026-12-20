"""Validación y normalización de embeds de redes sociales.

Solo se aceptan proveedores en lista blanca; el `embed_url` se reconstruye desde el ID
extraído (nunca se reutiliza la URL del usuario como `src` de un iframe).
"""
import re
from urllib.parse import parse_qs, quote, urlparse


class EmbedError(ValueError):
    pass


_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_IG_CODE = re.compile(r"^[A-Za-z0-9_-]{5,40}$")


def _host(url) -> str:
    host = (url.hostname or "").lower()
    for prefix in ("www.", "m.", "mobile."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host


def _embed(provider: str, url: str, embed_url: str, aspect: str) -> dict:
    return {"provider": provider, "url": url, "embed_url": embed_url, "aspect": aspect}


def parse_embed(raw_url: str) -> dict:
    raw = raw_url.strip()
    url = urlparse(raw)
    if url.scheme not in ("http", "https") or not url.hostname:
        raise EmbedError("URL de embed inválida")
    host = _host(url)
    segs = [s for s in url.path.split("/") if s]

    # --- YouTube ---
    if host in ("youtube.com", "youtube-nocookie.com", "youtu.be"):
        video_id, aspect = None, "16/9"
        if host == "youtu.be" and segs:
            video_id = segs[0]
        elif segs and segs[0] in ("shorts", "embed", "live", "v") and len(segs) > 1:
            video_id = segs[1]
            aspect = "9/16" if segs[0] == "shorts" else "16/9"
        elif segs and segs[0] == "watch":
            video_id = (parse_qs(url.query).get("v") or [None])[0]
        if not video_id or not _YT_ID.match(video_id):
            raise EmbedError("No se pudo identificar el video de YouTube")
        return _embed("youtube", raw, f"https://www.youtube-nocookie.com/embed/{video_id}", aspect)

    # --- Instagram ---
    if host == "instagram.com":
        for i, seg in enumerate(segs):
            if seg in ("p", "reel", "reels", "tv") and i + 1 < len(segs):
                code = segs[i + 1]
                if not _IG_CODE.match(code):
                    break
                kind = "reel" if seg in ("reel", "reels") else seg
                aspect = "9/16" if kind in ("reel", "tv") else "4/5"
                return _embed("instagram", raw, f"https://www.instagram.com/{kind}/{code}/embed", aspect)
        raise EmbedError("No se pudo identificar la publicación de Instagram")

    # --- TikTok ---
    if host == "tiktok.com":
        if len(segs) >= 3 and segs[1] == "video" and segs[2].isdigit():
            return _embed("tiktok", raw, f"https://www.tiktok.com/embed/v2/{segs[2]}", "9/16")
        raise EmbedError("Usa el enlace completo del video de TikTok (no el enlace corto)")

    # --- Facebook ---
    if host in ("facebook.com", "fb.watch", "fb.com"):
        is_video = host == "fb.watch" or any(s in ("videos", "watch", "reel") for s in segs)
        clean = f"https://{host}{url.path}" + (f"?{url.query}" if url.query and "watch" in segs else "")
        endpoint = "video" if is_video else "post"
        aspect = "9/16" if "reel" in segs else "16/9"
        return _embed(
            "facebook",
            raw,
            f"https://www.facebook.com/plugins/{endpoint}.php?href={quote(clean, safe='')}&show_text=false",
            aspect,
        )

    # --- X / Twitter ---
    if host in ("x.com", "twitter.com"):
        if len(segs) >= 3 and segs[1] == "status" and segs[2].isdigit():
            return _embed("x", raw, f"https://platform.twitter.com/embed/Tweet.html?id={segs[2]}", "16/9")
        raise EmbedError("No se pudo identificar la publicación de X")

    raise EmbedError("Proveedor no soportado (YouTube, Instagram, TikTok, Facebook, X)")
