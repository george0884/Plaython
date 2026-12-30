"""Carátulas de internet para las pistas que no traen ninguna.

Busca por artista y álbum (o artista y título) en Deezer y, si no aparece, en iTunes. Las dos son gratis y no
piden cuenta. Lo encontrado se guarda en la caché del usuario, así cada carátula se baja una sola vez; lo que no
aparece se vuelve a buscar recién después de una semana.
"""

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__
from .library import fold

USER_AGENT = f"Plaython/{__version__} (+https://github.com/george0884/Plaython)"
TIMEOUT = 8
RETRY_AFTER = 7 * 24 * 3600
MAX_IMAGE = 8 * 1024 * 1024
_EXTRAS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")  # «(Official Video)», «[Remastered]»…


def _clean(text: str) -> str:
    return _EXTRAS.sub("", text or "").strip()


def _query(track: dict) -> tuple[str, str, str] | None:
    """Artista, álbum y título para buscar, o None si falta el artista."""
    artist = _clean(track.get("artist", ""))
    if not artist or track.get("kind") == "video":
        return None
    album = _clean(track.get("album", ""))
    # yt-dlp suele dejar el álbum como «Artista - Álbum».
    if fold(album).startswith(fold(artist) + " - "):
        album = album[len(artist) + 3 :].strip()
    return artist, album, _clean(track.get("title", ""))


def _key(track: dict) -> str | None:
    query = _query(track)
    if not query:
        return None
    artist, album, title = query
    text = f"{fold(artist)}\0{fold(album)}" if album else f"{fold(artist)}\0\0{fold(title)}"
    return hashlib.sha1(text.encode()).hexdigest()


def cached(folder: str | Path, track: dict) -> bytes | None:
    """La carátula ya bajada para esta pista, sin conectarse."""
    key = _key(track)
    if not key:
        return None
    try:
        return (Path(folder) / f"{key}.jpg").read_bytes()
    except OSError:
        return None


def should_fetch(folder: str | Path, track: dict) -> bool:
    key = _key(track)
    if not key or (Path(folder) / f"{key}.jpg").exists():
        return False
    missing = Path(folder) / f"{key}.none"
    try:
        return time.time() - missing.stat().st_mtime > RETRY_AFTER
    except OSError:
        return True


def _get(url: str, limit: int = 2 * 1024 * 1024) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read(limit + 1)[:limit]


def _same_artist(wanted: str, found: str) -> bool:
    wanted, found = fold(wanted), fold(found or "")
    return bool(found) and (wanted in found or found in wanted)


def _deezer(artist: str, album: str, title: str) -> str | None:
    searches = []
    if album:
        searches.append(("album", f'artist:"{artist}" album:"{album}"'))
    if title:
        searches.append(("track", f'artist:"{artist}" track:"{title}"'))
    for kind, text in searches:
        path = "search/album" if kind == "album" else "search"
        answer = json.loads(_get(f"https://api.deezer.com/{path}?" + urllib.parse.urlencode({"q": text, "limit": 5})))
        if "error" in answer:
            raise OSError(f"Deezer: {answer['error']}")
        for item in answer.get("data", []):
            if _same_artist(artist, item.get("artist", {}).get("name")):
                cover = item.get("cover_xl") if kind == "album" else item.get("album", {}).get("cover_xl")
                if cover:
                    return cover
    return None


def _itunes(artist: str, album: str, title: str) -> str | None:
    entity, text = ("album", f"{artist} {album}") if album else ("song", f"{artist} {title}")
    answer = json.loads(
        _get("https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": text, "entity": entity, "limit": 5}))
    )
    for item in answer.get("results", []):
        if _same_artist(artist, item.get("artistName")) and item.get("artworkUrl100"):
            return item["artworkUrl100"].replace("100x100bb", "600x600bb")
    return None


SOURCES = (_deezer, _itunes)


def fetch(folder: str | Path, track: dict) -> bytes | None:
    """Busca y guarda la carátula. Si todas las fuentes responden sin resultado, lo anota para no insistir."""
    key, query = _key(track), _query(track)
    if not key or not query:
        return None
    folder = Path(folder)
    all_answered = True
    for source in SOURCES:
        try:
            url = source(*query)
            if not url:
                continue
            data = _get(url, MAX_IMAGE)
        except (OSError, ValueError):  # sin red, servicio caído o respuesta rara: se prueba la siguiente
            all_answered = False
            continue
        if data.startswith((b"\xff\xd8", b"\x89PNG")):
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{key}.jpg").write_bytes(data)
            return data
    if all_answered:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{key}.none").touch()
    return None
