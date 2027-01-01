"""Buscar subtítulos en OpenSubtitles.com. Solo se conecta cuando se pide una búsqueda.

El servicio exige una clave de API. Si APP_KEY está vacía, cada persona pone la suya, que es gratis.
"""

import json
import os
import re
import struct
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__
from .i18n import N_, tr

API = "https://api.opensubtitles.com/api/v1"
SITE = "https://www.opensubtitles.com/es/consumers"
APP_KEY = ""
TIMEOUT = 12
MAX_SUBTITLE = 4 * 1024 * 1024
LANGUAGES = {
    "es": N_("Español"),
    "en": N_("Inglés"),
    "pt-br": N_("Portugués (Brasil)"),
    "pt-pt": N_("Portugués (Portugal)"),
    "fr": N_("Francés"),
    "it": N_("Italiano"),
    "de": N_("Alemán"),
}
_NOISE = re.compile(
    r"\b(\d{3,4}[pi]|4k|uhd|x26[45]|h\.?26[45]|hevc|avc|blu-?ray|b[dr]rip|web-?(dl|rip)?|hdtv|dvdrip|remux|hdr\d*|"
    r"aac|ac3|dts|ddp?\d?|latino|castellano|dual|subs?|multi|proper|repack|extended)\b.*",
    re.IGNORECASE,
)


class SubtitleError(Exception):
    """Con un mensaje para mostrar."""


def guess_title(path: str) -> str:
    """Del nombre del archivo a algo que se pueda buscar: «The.Movie.2019.1080p.x264» -> «The Movie 2019»."""
    name = re.sub(
        r"[\[({].*?[\])}]", lambda m: f" {m[0][1:-1]} " if re.fullmatch(r".\d{4}.", m[0]) else " ", Path(path).stem
    )
    name = re.sub(r"[._]+", " ", name)
    return " ".join((_NOISE.sub("", name).strip(" -") or name).split())


def movie_hash(path: str) -> str:
    """La huella con la que OpenSubtitles reconoce un vídeo: tamaño y los 64 KB del principio y del final."""
    block = 65536
    try:
        size = os.path.getsize(path)
        if size < block * 2:
            return ""
        with open(path, "rb") as file:
            data = file.read(block)
            file.seek(-block, os.SEEK_END)
            data += file.read(block)
    except OSError:
        return ""
    total = (size + sum(struct.unpack(f"<{len(data) // 8}Q", data))) & 0xFFFFFFFFFFFFFFFF
    return f"{total:016x}"


class Client:
    def __init__(self, key: str):
        self.key = APP_KEY or key.strip()
        self._token = ""

    def _call(self, address: str, query: dict | None = None, body: dict | None = None) -> dict:
        url = f"{API}/{address}"
        if query:
            url += "?" + urllib.parse.urlencode(sorted((k, v) for k, v in query.items() if v))
        headers = {
            "Api-Key": self.key,
            "User-Agent": f"Plaython v{__version__}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        request = urllib.request.Request(url, json.dumps(body).encode() if body else None, headers)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
                found = json.loads(answer.read(MAX_SUBTITLE))
                if isinstance(found, dict):
                    return found
                raise ValueError
        except urllib.error.HTTPError as error:
            raise SubtitleError(self._reason(error.code, address)) from error
        except OSError as error:
            raise SubtitleError(tr("No se pudo conectar con OpenSubtitles. ¿Hay internet?")) from error
        except ValueError as error:
            raise SubtitleError(tr("OpenSubtitles contestó algo que no se entiende. Prueba más tarde.")) from error

    @staticmethod
    def _reason(code: int, address: str) -> str:
        if address == "login":
            return tr("OpenSubtitles no reconoce ese usuario o esa contraseña.")
        if code in (401, 403):
            return tr("OpenSubtitles no acepta la clave de API, o pide iniciar sesión para descargar.")
        if code == 406:
            return tr("Se acabaron las descargas de hoy. Con una cuenta hay más.")
        if code == 429:
            return tr("Demasiadas consultas seguidas. Espera un momento.")
        return tr("OpenSubtitles no está disponible ahora (error {code}).").format(code=code)

    def login(self, user: str, password: str) -> None:
        self._token = str(self._call("login", body={"username": user, "password": password}).get("token") or "")

    def search(self, query: str, language: str, fingerprint: str = "") -> list[dict]:
        """Del más al menos probable: primero los hechos para ese mismo archivo."""
        answer = self._call("subtitles", {"languages": language, "moviehash": fingerprint, "query": query.lower()})
        found = []
        for entry in answer.get("data") or []:
            about = entry.get("attributes") or {}
            files = about.get("files") or []
            if files and files[0].get("file_id"):
                found.append(
                    {
                        "file": files[0]["file_id"],
                        "name": about.get("release") or files[0].get("file_name") or "",
                        "exact": bool(about.get("moviehash_match")),
                        "downloads": about.get("download_count") or 0,
                        "language": about.get("language") or language,
                    }
                )
        return sorted(found, key=lambda s: (not s["exact"], -s["downloads"]))

    def download(self, file: int) -> bytes:
        link = self._call("download", body={"file_id": file}).get("link") or ""
        if not link.startswith("https://"):
            raise SubtitleError(tr("OpenSubtitles contestó algo que no se entiende. Prueba más tarde."))
        request = urllib.request.Request(link, headers={"User-Agent": f"Plaython v{__version__}"})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
                return answer.read(MAX_SUBTITLE)
        except OSError as error:
            raise SubtitleError(tr("No se pudo bajar el subtítulo.")) from error


def save(video: str, language: str, data: bytes, fallback: str | Path) -> Path:
    """Lo deja junto al vídeo, así se carga solo la próxima vez; si no se puede, en la carpeta de Plaython."""
    name = f"{Path(video).stem}.{language}"
    for folder in (Path(video).parent, Path(fallback)):
        for number in ("", *(f".{n}" for n in range(2, 100))):
            path = folder / f"{name}{number}.srt"
            try:
                folder.mkdir(parents=True, exist_ok=True)
                with open(path, "xb") as file:  # nunca pisa uno que ya estaba
                    file.write(data)
                return path
            except FileExistsError:
                continue
            except OSError:
                break
    raise SubtitleError(tr("No se pudo guardar el subtítulo."))
