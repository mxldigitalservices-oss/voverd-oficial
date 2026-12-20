"""Envoltorio asíncrono de FFmpeg/ffprobe."""
import asyncio
import json
from pathlib import Path

from app.core.config import get_settings


class MediaToolError(RuntimeError):
    pass


async def _run(cmd: list[str], timeout: float) -> str:
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
    except FileNotFoundError:
        raise MediaToolError(f"Herramienta no disponible: {cmd[0]}") from None
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise MediaToolError("Tiempo de procesamiento agotado") from None
    if proc.returncode != 0:
        raise MediaToolError(err.decode(errors="ignore")[-400:] or "Error de procesamiento")
    return out.decode(errors="ignore")


async def probe(path: Path) -> dict:
    """Devuelve {duration, width, height} del primer stream de video (o imagen)."""
    s = get_settings()
    out = await _run(
        [
            s.ffprobe_bin, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height:format=duration",
            "-of", "json", str(path),
        ],
        timeout=30,
    )
    data = json.loads(out or "{}")
    streams = data.get("streams") or []
    if not streams:
        raise MediaToolError("El archivo no contiene video o imagen válidos")
    duration = (data.get("format") or {}).get("duration")
    return {
        "duration": float(duration) if duration not in (None, "N/A") else None,
        "width": int(streams[0].get("width") or 0),
        "height": int(streams[0].get("height") or 0),
    }


async def transcode_video(src: Path, dst: Path) -> None:
    """H.264/AAC ligero, límite de lado mayor, faststart para reproducción inmediata."""
    s = get_settings()
    side = s.video_max_side
    vf = f"scale='min({side},iw)':'min({side},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"
    await _run(
        [
            s.ffmpeg_bin, "-y", "-i", str(src),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(s.video_crf),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart",
            str(dst),
        ],
        timeout=s.transcode_timeout_seconds,
    )


async def make_poster(video: Path, dst: Path) -> None:
    s = get_settings()
    await _run(
        [s.ffmpeg_bin, "-y", "-ss", "0.5", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(dst)],
        timeout=60,
    )


async def compress_image(src: Path, dst: Path) -> None:
    s = get_settings()
    side = s.image_max_side
    vf = f"scale='min({side},iw)':'min({side},ih)':force_original_aspect_ratio=decrease"
    await _run(
        [s.ffmpeg_bin, "-y", "-i", str(src), "-vf", vf, "-c:v", "libwebp", "-quality", "80", str(dst)],
        timeout=60,
    )
