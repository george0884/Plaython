"""Lectura de archivos multimedia: tipos, etiquetas y carátulas."""

import base64
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

import mutagen
from mutagen.flac import Picture

from .discs import is_disc, title_of
from .i18n import tr

AUDIO_EXTS = frozenset(
    ".mp3 .flac .ogg .oga .opus .m4a .m4b .aac .wav .wma .aiff .aif .ape .wv .mpc .mka .mid"
    " .ac3 .eac3 .ec3 .thd .dts".split()
)
VIDEO_EXTS = frozenset(
    ".mp4 .mkv .avi .webm .mov .wmv .flv .mpg .mpeg .m4v .ts .m2ts .vob .ogv .3gp .divx .asf .rmvb".split()
)
MEDIA_EXTS = AUDIO_EXTS | VIDEO_EXTS
SUBTITLE_EXTS = frozenset(".srt .ass .ssa .vtt .sub".split())
PLAYLIST_EXTS = frozenset((".m3u", ".m3u8"))
COVER_NAMES = ("cover", "folder", "front", "album", "portada")
EDITABLE_TAGS = ("title", "artist", "album", "genre", "date", "tracknumber")


def is_url(path: str) -> bool:
    return "://" in path


def to_path(text: str) -> str:
    """Convierte un argumento o un URI file:// en ruta absoluta; deja las URL igual."""
    if text.startswith("file://"):
        return unquote(urlparse(text).path)
    return text if is_url(text) else os.path.abspath(text)


def is_video(path: str) -> bool:
    if is_disc(path):
        return True
    if is_url(path):
        return Path(urlparse(path).path).suffix.lower() in VIDEO_EXTS
    return Path(path).suffix.lower() in VIDEO_EXTS


def find_media(folder: str) -> list[str]:
    """Todos los archivos multimedia de una carpeta, ordenados y sin ocultos."""
    found = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            if not name.startswith(".") and Path(name).suffix.lower() in MEDIA_EXTS:
                found.append(os.path.join(root, name))
    return found


def _leading_int(text: str) -> int:
    """'3/12' -> 3, '2020-05-01' -> 2020, 'x' -> 0."""
    digits = ""
    for char in text.strip():
        if not char.isdecimal():
            break
        digits += char
    return int(digits) if digits else 0


def read_track(path: str) -> dict:
    """Datos de una pista. Nunca falla: sin etiquetas usa el nombre del archivo."""
    track = {
        "path": path,
        "kind": "video" if is_video(path) else "audio",
        "title": title_of(path) if is_url(path) else Path(path).stem,
        "artist": "",
        "album": "",
        "genre": "",
        "year": 0,
        "track": 0,
        "duration": 0.0,
        "plays": 0,
        "favorite": 0,
    }
    if is_url(path):
        return track
    try:
        info = mutagen.File(path, easy=True)
    except Exception:  # mutagen lanza errores muy variados con archivos dañados
        return track
    if info is None:
        return track
    track["duration"] = float(getattr(info.info, "length", 0) or 0)

    def tag(name: str) -> str:
        try:
            values = info.tags.get(name) if info.tags else None
        except (KeyError, ValueError):
            return ""
        if not values:
            return ""
        return str(values[0] if isinstance(values, list) else values).strip()

    track["title"] = tag("title") or track["title"]
    for name in ("artist", "album", "genre"):
        track[name] = tag(name)
    track["year"] = _leading_int(tag("date"))
    track["track"] = _leading_int(tag("tracknumber"))
    return track


def read_tags(path: str) -> dict[str, str]:
    """Etiquetas editables. Lanza ValueError si el formato no las admite."""
    info = mutagen.File(path, easy=True)
    if info is None:
        raise ValueError(tr("Este formato no admite etiquetas"))
    if info.tags is None:
        info.add_tags()
    result = {}
    for name in EDITABLE_TAGS:
        try:
            result[name] = str((info.tags.get(name) or [""])[0])
        except (KeyError, ValueError):
            result[name] = ""
    return result


def write_tags(path: str, values: dict[str, str]) -> None:
    """Guarda solo las etiquetas recibidas; una cadena vacía borra la etiqueta."""
    info = mutagen.File(path, easy=True)
    if info is None:
        raise ValueError(tr("Este formato no admite etiquetas"))
    if info.tags is None:
        info.add_tags()
    for name, value in values.items():
        if value.strip():
            info[name] = [value.strip()]
        elif name in info:
            del info[name]
    info.save()


def read_quality(path: str) -> tuple[int, int]:
    """Tasa media en bits por segundo y bits por muestra; 0 en lo que no se sepa."""
    if is_url(path):
        return 0, 0
    try:
        info = mutagen.File(path).info
    except Exception:  # dañado, sin permiso o de un tipo que mutagen no conoce
        return 0, 0
    return int(getattr(info, "bitrate", 0) or 0), int(getattr(info, "bits_per_sample", 0) or 0)


def read_cover(path: str) -> bytes | None:
    """Carátula incrustada o, si no hay, una imagen de la misma carpeta."""
    if is_url(path):
        return None
    try:
        info = mutagen.File(path)
    except Exception:
        info = None
    if info is not None:
        pictures = getattr(info, "pictures", None)
        if pictures:
            return pictures[0].data
        tags = info.tags
        if tags is not None:
            if hasattr(tags, "getall"):
                frames = tags.getall("APIC")
                if frames:
                    return frames[0].data
            else:
                try:
                    if "covr" in tags and tags["covr"]:
                        return bytes(tags["covr"][0])
                    if "metadata_block_picture" in tags:
                        return Picture(base64.b64decode(tags["metadata_block_picture"][0])).data
                except Exception:  # carátula corrupta: se prueba con la carpeta
                    pass
    try:
        for entry in sorted(Path(path).parent.iterdir()):
            if entry.stem.lower() in COVER_NAMES and entry.suffix.lower() in (".jpg", ".jpeg", ".png"):
                return entry.read_bytes()
    except OSError:
        pass
    return None


def format_time(seconds: float | None) -> str:
    total = max(0, int(seconds or 0))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}"
