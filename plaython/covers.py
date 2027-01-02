"""Carátulas de internet para las pistas que no traen ninguna.

Busca el álbum por artista y nombre (o por artista y título) en MusicBrainz y baja la portada de Cover Art Archive.
Las dos son bases libres de la comunidad, sin cuenta. Lo encontrado se guarda en la caché del usuario, así cada
carátula se baja una sola vez; lo que no aparece se vuelve a buscar recién después de una semana.
"""

import contextlib
import gzip
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__
from .library import fold

USER_AGENT = f"Plaython/{__version__} (+https://github.com/george0884/Plaython)"
TIMEOUT = 8
RETRY_AFTER = 7 * 24 * 3600
MAX_IMAGE = 8 * 1024 * 1024
MAX_ALBUMS = 4  # cuántos se prueban: no todos tienen portada
MIN_SCORE = 80  # de 100, cuánto se parece a lo buscado
SEARCH_EVERY = 1.1  # segundos entre consultas
_turn = threading.Lock()
_last_search = float("-inf")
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
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        packed = answer.headers.get("Content-Encoding") == "gzip"
        try:
            return (gzip.GzipFile(fileobj=answer) if packed else answer).read(limit + 1)[:limit]
        except EOFError as error:  # se cortó a mitad de camino
            raise OSError(str(error)) from error


def _musicbrainz(kind: str, search: str) -> list[dict]:
    """Los resultados de una búsqueda. MusicBrainz pide no pasar de una consulta por segundo."""
    global _last_search
    with _turn:
        time.sleep(max(0.0, _last_search + SEARCH_EVERY - time.monotonic()))
        try:
            query = urllib.parse.urlencode({"query": search, "fmt": "json", "limit": 10})
            url = f"https://musicbrainz.org/ws/2/{kind}?{query}"
            try:
                answer = _get(url)
            except urllib.error.HTTPError as error:
                if error.code != 503:
                    raise
                time.sleep(2 * SEARCH_EVERY)  # está ocupado: se prueba una vez más
                answer = _get(url)
            return json.loads(answer).get(f"{kind}s") or []
        finally:
            _last_search = time.monotonic()


def _quoted(text: str) -> str:
    return '"' + re.sub(r'(["\\])', r"\\\1", text) + '"'


def _same_artist(wanted: str, found: str) -> bool:
    wanted, found = fold(wanted), fold(found or "")
    return bool(found) and (wanted in found or found in wanted)


def _by_artist(artist: str, found: dict) -> bool:
    names = found.get("artist-credit") or []
    return any(_same_artist(artist, name.get("name")) for name in names) and found.get("score", 0) >= MIN_SCORE


def _albums(artist: str, album: str, title: str) -> list[str]:
    """Los álbumes de MusicBrainz que pueden ser el de la pista, del más al menos parecido."""
    if album:
        found = _musicbrainz("release-group", f"releasegroup:{_quoted(album)} AND artist:{_quoted(artist)}")
        ids = [group["id"] for group in found if _by_artist(artist, group)]
    elif title:
        found = _musicbrainz("recording", f"recording:{_quoted(title)} AND artist:{_quoted(artist)}")
        groups = [
            release["release-group"]
            for recording in found
            if _by_artist(artist, recording)
            for release in recording.get("releases") or []
            if release.get("release-group")
        ]
        groups.sort(key=lambda group: bool(group.get("secondary-types")))  # los recopilatorios, al final
        ids = [group["id"] for group in groups]
    else:
        ids = []
    return list(dict.fromkeys(ids))[:MAX_ALBUMS]


def _front(album: str) -> bytes | None:
    """La portada de un álbum en Cover Art Archive, o None si no la tiene."""
    try:
        return _get(f"https://coverartarchive.org/release-group/{album}/front-500", MAX_IMAGE)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def fetch(folder: str | Path, track: dict) -> bytes | None:
    """Busca y guarda la carátula. Si no existe, lo anota para no insistir; un corte de red no cuenta."""
    key, query = _key(track), _query(track)
    if not key or not query:
        return None
    folder = Path(folder)
    try:
        for album in _albums(*query):
            data = _front(album)
            if data and data.startswith((b"\xff\xd8", b"\x89PNG")):
                folder.mkdir(parents=True, exist_ok=True)
                (folder / f"{key}.jpg").write_bytes(data)
                return data
    except (OSError, ValueError, KeyError, TypeError, AttributeError):  # sin red, servicio caído o respuesta rara
        return None
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{key}.none").touch()
    return None


def forget_old(folder: str | Path) -> None:
    """Borra las que guardó la 0.7 o anterior: venían de Deezer e iTunes, que no permiten conservarlas."""
    folder = Path(folder)
    for pattern in ("*.jpg", "*.none"):
        for path in folder.glob(pattern):
            if re.fullmatch(r"[0-9a-f]{40}", path.stem):
                path.unlink(missing_ok=True)
    with contextlib.suppress(OSError):  # no existe o tiene algo que no es nuestro
        folder.rmdir()
