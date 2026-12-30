"""Aviso de versiones nuevas para quien no usa el repositorio apt, que ya las recibe con el sistema."""

import json
import urllib.request
from pathlib import Path

from . import __version__

LATEST = "https://api.github.com/repos/george0884/Plaython/releases/latest"
DOWNLOADS = "https://github.com/george0884/Plaython/releases/latest"
TIMEOUT = 8


def channel() -> str:
    """Cómo se instaló: 'apt', 'arch', 'appimage' o 'fuente'. Cada paquete lo deja escrito al armarse."""
    try:
        return Path(__file__).with_name("canal").read_text().strip() or "fuente"
    except OSError:
        return "fuente"


def parse(version: str) -> tuple[int, ...]:
    """'v0.10.1' -> (0, 10, 1); vacío si no es un número de versión."""
    parts = version.strip().removeprefix("v").split(".")
    return tuple(int(part) for part in parts) if all(part.isdecimal() for part in parts) else ()


def newer(version: str, current: str = __version__) -> bool:
    return parse(version) > parse(current)


def latest() -> str:
    """Última versión publicada, sin la 'v'. Lanza OSError o ValueError si no se puede saber."""
    request = urllib.request.Request(
        LATEST, headers={"User-Agent": f"Plaython/{__version__}", "Accept": "application/vnd.github+json"}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        version = str(json.load(answer).get("tag_name", "")).removeprefix("v")
    if not parse(version):
        raise ValueError("respuesta sin versión")
    return version
