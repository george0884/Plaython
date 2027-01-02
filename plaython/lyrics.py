"""Letras de canciones: las que trae el archivo, las de un .lrc al lado y, si se permite, las de internet (LRCLIB)."""

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
from collections import Counter
from pathlib import Path

import mutagen

from .covers import _clean, _get, _same_artist
from .library import fold
from .media import is_url

RETRY_AFTER = 7 * 24 * 3600
SERVICE = "https://lrclib.net/api"
MAX_SIZE = 512 * 1024
_TIME = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_WORD_TIME = re.compile(r"<\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?>")  # tiempos por palabra: no se usan
_OFFSET = re.compile(r"^\s*\[offset:\s*([+-]?\d+)\s*\]", re.IGNORECASE | re.MULTILINE)
_LABEL = re.compile(r"^\s*\[[a-zA-Z#]+:.*\]\s*$")  # [ar:…], [ti:…]
_DASH = re.compile(r"\s+[-–—]\s+")
Line = tuple[float | None, str]  # segundo en el que empieza, o None si la letra no está sincronizada


def parse(text: str) -> list[Line]:
    """Las líneas de una letra, en orden. Si alguna trae tiempo, se descartan las que no."""
    shift = _OFFSET.search(text)
    offset = int(shift[1]) / 1000 if shift else 0
    timed, plain = [], []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        words = _WORD_TIME.sub("", _TIME.sub("", line)).strip()
        stamps = _TIME.findall(line)
        for minutes, seconds, rest in stamps:
            start = int(minutes) * 60 + int(seconds) + (int(rest) / 10 ** len(rest) if rest else 0)
            timed.append((max(0.0, start - offset), words))  # un offset positivo adelanta la letra
        if not stamps and not _LABEL.match(line):
            plain.append((None, words))
    if timed:
        return sorted(timed, key=lambda line: line[0])
    while plain and not plain[0][1]:
        plain.pop(0)
    while plain and not plain[-1][1]:
        plain.pop()
    return plain


def line_at(lines: list[Line], position: float) -> int:
    """La línea que toca en ese segundo, o -1 antes de la primera o si no está sincronizada."""
    current = -1
    for index, (start, _) in enumerate(lines):
        if start is None or start > position:
            break
        current = index
    return current


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16") if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("cp1252", "replace")


def _beside(path: str) -> str:
    """El .lrc (o .txt) con el mismo nombre que la canción."""
    for suffix in (".lrc", ".LRC", ".txt"):
        beside = Path(path).with_suffix(suffix)
        try:
            if beside.stat().st_size <= MAX_SIZE:
                return _decode(beside.read_bytes())
        except OSError:
            continue
    return ""


def _embedded(path: str) -> str:
    try:
        tags = mutagen.File(path).tags
    except Exception:  # dañado, sin permiso o de un tipo que mutagen no conoce
        return ""
    if tags is None:
        return ""
    if hasattr(tags, "getall"):  # ID3
        for frame in tags.getall("SYLT"):
            if frame.format == 2 and frame.text:  # en milisegundos
                return "\n".join(f"[{ms // 60000}:{ms / 1000 % 60:06.3f}]{text.strip()}" for text, ms in frame.text)
        found = [str(frame.text) for frame in tags.getall("USLT")]
        return next((text for text in found if text.strip()), "")
    for name in ("syncedlyrics", "lyrics", "unsyncedlyrics", "unsynced lyrics", "\xa9lyr"):
        try:
            value = tags[name]
        except (KeyError, ValueError):
            continue
        text = str(value[0] if isinstance(value, list) else value)
        if text.strip():
            return text
    return ""


def local(path: str) -> list[Line]:
    """La letra que ya está en el equipo. Se prefiere la sincronizada."""
    if is_url(path):
        return []
    found = [lines for lines in (parse(_beside(path)), parse(_embedded(path))) if lines]
    return next((lines for lines in found if lines[0][0] is not None), found[0] if found else [])


# De internet


def _key(track: dict) -> str | None:
    artist, title = _clean(track.get("artist", "")), _clean(track.get("title", ""))
    length = round(track.get("duration") or 0)
    if not title or not (artist or length) or track.get("kind") == "video":
        return None
    if is_url(track["path"]) and not track.get("live"):
        return None
    return hashlib.sha1(f"{fold(artist)}\0{fold(title)}\0{length}".encode()).hexdigest()


def cached(folder: str | Path, track: dict) -> list[Line]:
    key = _key(track)
    try:
        return parse((Path(folder) / f"{key}.lrc").read_text("utf-8")) if key else []
    except (OSError, UnicodeDecodeError):
        return []


def should_fetch(folder: str | Path, track: dict) -> bool:
    key = _key(track)
    if not key or (Path(folder) / f"{key}.lrc").exists():
        return False
    try:
        return time.time() - (Path(folder) / f"{key}.none").stat().st_mtime > RETRY_AFTER
    except OSError:
        return True


def _ask(address: str, **fields) -> object:
    """Lo que contesta LRCLIB, o None si no tiene la canción."""
    query = urllib.parse.urlencode({name: value for name, value in fields.items() if value})
    try:
        return json.loads(_get(f"{SERVICE}/{address}?{query}", MAX_SIZE * 4))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def _text(answer: object) -> str:
    return (answer.get("syncedLyrics") or answer.get("plainLyrics") or "") if isinstance(answer, dict) else ""


def _guesses(track: dict) -> list[tuple[str, str]]:
    """Artista y título para buscar. Sin artista en las etiquetas, prueba con «Artista - Título»."""
    artist, title = _clean(track.get("artist", "")), _clean(track.get("title", ""))
    if artist:
        return [(artist, title)]
    found = []
    for text in (title, _clean(Path(track["path"]).stem)):
        parts = [part.strip() for part in _DASH.split(text) if part.strip()]
        if len(parts) > 2 and parts[0].isdecimal():  # el número de pista
            parts = parts[1:]
        if len(parts) == 2 and not parts[0].isdecimal():
            found.append((parts[0], parts[1]))
    return list(dict.fromkeys(found))


def _by_artist(artist: str, title: str, album: str, length: int) -> str:
    # En una radio no se sabe cuánto dura
    if length and (text := _text(_ask("get", track_name=title, artist_name=artist, album_name=album, duration=length))):
        return text
    # Con otro nombre de álbum: vale si es del mismo artista y dura lo mismo
    for other in _ask("search", track_name=title, artist_name=artist) or []:
        close = not length or abs((other.get("duration") or 0) - length) <= 3
        if close and _same_artist(artist, other.get("artistName")) and (text := _text(other)):
            return text
    return ""


def _by_title(title: str, length: int) -> str:
    """Sin artista: la que se llama igual y dura lo mismo, si casi todas son de una misma persona o grupo."""
    if not length:
        return ""
    same = [
        other
        for other in _ask("search", track_name=title) or []
        if fold(_clean(other.get("trackName"))) == fold(title)
        and abs((other.get("duration") or 0) - length) <= 3
        and _text(other)
    ]
    names = Counter(fold(other.get("artistName") or "") for other in same)
    if not names:
        return ""
    name, count = names.most_common(1)[0]
    if count * 2 <= len(same):  # hay varias distintas: mejor ninguna que la de otra canción
        return ""
    same = [other for other in same if fold(other.get("artistName") or "") == name]
    same.sort(key=lambda other: (not other.get("syncedLyrics"), abs((other.get("duration") or 0) - length)))
    return _text(same[0])


def fetch(folder: str | Path, track: dict) -> bool | None:
    """Busca y guarda la letra. Si no existe devuelve False y lo anota, para no insistir; None si no se pudo buscar."""
    key = _key(track)
    if not key:
        return False
    title, album = _clean(track.get("title", "")), _clean(track.get("album", ""))
    length = round(track.get("duration") or 0)
    try:
        text = next((text for who in _guesses(track) if (text := _by_artist(*who, album, length))), "")
        if not text and not track.get("artist"):
            text = _by_title(title, length)
    except (OSError, ValueError, TypeError, AttributeError):  # sin red, servicio caído o respuesta rara
        return None
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if text:
        (folder / f"{key}.lrc").write_text(text, "utf-8")
    else:
        (folder / f"{key}.none").touch()
    return bool(text)


def retry(folder: str | Path, track: dict) -> None:
    """Olvida que no se encontró, para buscarla otra vez."""
    if key := _key(track):
        (Path(folder) / f"{key}.none").unlink(missing_ok=True)
