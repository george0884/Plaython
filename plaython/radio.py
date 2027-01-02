"""Radios por internet: el directorio libre Radio Browser, las emisoras guardadas y la canción que anuncia cada una.

El país lo elige quien escucha: aquí no se averigua dónde está.
"""

import json
import random
import re
import time
from pathlib import Path

from PySide6.QtCore import QLocale

from .covers import _get
from .library import fold
from .media import is_url

SERVERS = ("de1", "fi1", "at1")  # son copias del mismo directorio, llevadas por la comunidad
ADDRESS = "https://{server}.api.radio-browser.info/json/stations/search"
LIMIT = 30000  # los países con más emisoras tienen unas 16 000
MAX_SIZE = 40 * 1024 * 1024
FRESH = 24 * 3600
RECENT = 30
NOWHERE = "?"
FIELDS = {"url", "name", "tags", "place", "codec", "bitrate"}
_TAGGED = re.compile(r'\btext="([^"]*)"')  # algunas mandan: text="Canción" song_spot="M" …
_BAND = re.compile(r"(?<![a-z])(am|fm)(?![a-z])")
_FM = re.compile(r"(?<![\d.,])(8[789]|9\d|10[0-7])[.,](\d)(?!\d)")
_AM = re.compile(r"(?<![\d.,])(5[3-9]\d|[6-9]\d0|1[0-6]\d0|1700)(?![\d.,]?\d)")
_DASH = re.compile(r"\s+[-–—]\s+")


def countries() -> list[tuple[str, str]]:
    """Código y nombre de cada país, como se llama allí; si no se escribe parecido en inglés, también en inglés."""
    found = {}
    for territory in QLocale.Country:
        code = QLocale.territoryToCode(territory)
        if len(code) != 2 or not code.isalpha() or code in found:
            continue
        english = QLocale.territoryToString(territory)
        local = QLocale(QLocale.Language.AnyLanguage, territory)
        name = local.nativeTerritoryName() if local.territory() == territory else ""
        if not name or fold(name) == fold(english):
            found[code] = name or english
        else:
            found[code] = (
                f"{name} ({english})" if name[0].isascii() or fold(name[0]).isascii() else f"{english} ({name})"
            )
    return sorted(found.items(), key=lambda country: fold(country[1]))


def _station(answer: dict) -> dict | None:
    url = str(answer.get("url_resolved") or answer.get("url") or "").strip()
    name = " ".join(str(answer.get("name") or "").split())
    codec = str(answer.get("codec") or "")
    if not name or not url.startswith(("http://", "https://")) or "," in codec:  # «AAC,H.264» es un canal de vídeo
        return None
    tags = [" ".join(tag.split()) for tag in str(answer.get("tags") or "").split(",")]
    return {
        "url": url,
        "name": name,
        "tags": [tag for tag in dict.fromkeys(tags) if tag],
        "place": str(answer.get("state") or "").strip(),
        "codec": "" if codec == "UNKNOWN" else codec,
        "bitrate": int(answer.get("bitrate") or 0),
    }


def stations(folder: str | Path, country: str) -> list[dict] | None:
    """Las emisoras de un país, de más a menos escuchada. None si no se pudo y tampoco hay una copia guardada."""
    copy = Path(folder) / f"{country}.json"
    try:
        kept = json.loads(copy.read_text("utf-8"))
        if time.time() - copy.stat().st_mtime < FRESH:
            return kept
    except (OSError, ValueError):
        kept = None
    query = f"countrycode={country}&hidebroken=true&order=clickcount&reverse=true&limit={LIMIT}"
    for server in random.sample(SERVERS, len(SERVERS)):
        try:
            answer = json.loads(_get(f"{ADDRESS.format(server=server)}?{query}", MAX_SIZE))
            found = list({s["url"]: s for s in reversed([s for s in map(_station, answer) if s])}.values())[::-1]
        except (OSError, ValueError, TypeError, AttributeError):  # apagado o respuesta rara: la copia siguiente
            continue
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(json.dumps(found, ensure_ascii=False), "utf-8")
        return found
    return kept


def genres(found: list[dict], most: int = 40) -> list[str]:
    """Los géneros que más se repiten, por orden alfabético."""
    counts: dict[str, int] = {}
    for station in found:
        for tag in station["tags"]:
            counts[tag.casefold()] = counts.get(tag.casefold(), 0) + 1
    common = sorted((tag for tag, count in counts.items() if count > 2), key=lambda tag: -counts[tag])
    return sorted(common[:most], key=fold)


def dial(station: dict) -> tuple[str, str]:
    """Banda («AM», «FM» o nada, si no se sabe) y frecuencia, según el nombre: el directorio no las da."""
    name = station["name"].casefold()
    bands = _BAND.findall(name) or [tag for tag in map(str.casefold, station["tags"]) if tag in ("am", "fm")]
    fm, am = _FM.search(name), _AM.search(name)
    if fm and bands[:1] != ["am"]:
        return "FM", f"{fm[1]}.{fm[2]}"
    if am and "am" in bands:
        return "AM", am[1]
    return (bands[0].upper(), "") if bands else ("", "")


def regions(found: list[dict]) -> list[str]:
    """Las provincias o estados que nombran las emisoras."""
    return sorted({station["place"] for station in found if station["place"]}, key=fold)


def matching(
    found: list[dict], text: str = "", genre: str = "", region: str = "", city: str = "", band: str = ""
) -> list[dict]:
    """Las emisoras que cumplen con todo. NOWHERE: las que no dicen su provincia, o su banda."""
    words, wanted, city = fold(text).split(), fold(region), fold(city).strip()

    def fits(station: dict) -> bool:
        where = fold(" ".join((station["name"], station["place"], *station["tags"])))
        if region == NOWHERE:
            here = not station["place"]
        elif station["place"]:
            here = not region or fold(station["place"]) == wanted
        else:  # más de la mitad no la dice, pero a veces está en el nombre
            here = wanted in where
        return here and city in where and all(word in where for word in words)

    return [
        station
        for station in found
        if (not genre or genre in (tag.casefold() for tag in station["tags"]))
        and (not band or dial(station)[0] == (band if band != NOWHERE else ""))
        and fits(station)
    ]


def track(station: dict) -> dict:
    """La emisora como una pista más de la cola."""
    return {
        "path": station["url"],
        "kind": "audio",
        "title": station["name"],
        "artist": "",
        "album": "",
        "genre": ", ".join(station["tags"][:3]),
        "year": 0,
        "track": 0,
        "duration": 0.0,
        "plays": 0,
        "favorite": 0,
        "live": True,
    }


def song(announced: str, station: str) -> tuple[str, str] | None:
    """Artista y título de lo que anuncia la emisora; None si no dice nada más que su nombre."""
    if tagged := _TAGGED.search(announced):
        before = announced[: tagged.start()]
        announced = ("" if "=" in before else before) + tagged[1]
    text = " ".join(announced.split()).strip(" -–—")
    if len(text) < 2 or is_url(text) or fold(text) in fold(station) or fold(station) in fold(text):
        return None
    parts = _DASH.split(text, maxsplit=1)
    return (parts[0], parts[1]) if len(parts) == 2 else ("", text)


def on_air(playing: dict | None) -> dict | None:
    """La pista tal como se muestra: en una radio que dice qué suena, la canción."""
    if not playing or not playing.get("song"):
        return playing
    artist, title = playing["song"]
    return {**playing, "artist": artist, "title": title, "album": "", "station": playing["title"]}


class Saved:
    """Las emisoras favoritas y las últimas escuchadas, en los ajustes."""

    def __init__(self, settings):
        self._settings = settings
        self.favorites = self._read("radio_favorites")
        self.recent = self._read("radio_recent")

    def _read(self, name: str) -> list[dict]:
        try:
            found = json.loads(self._settings.value(name, "[]"))
            return [station for station in found if station.keys() >= FIELDS]
        except (TypeError, ValueError, AttributeError):
            return []

    def is_favorite(self, station: dict) -> bool:
        return any(other["url"] == station["url"] for other in self.favorites)

    def toggle(self, station: dict) -> None:
        if self.is_favorite(station):
            self.favorites = [other for other in self.favorites if other["url"] != station["url"]]
        else:
            self.favorites.append(station)
        self._settings.setValue("radio_favorites", json.dumps(self.favorites))

    def heard(self, station: dict) -> None:
        self.recent = [station, *(other for other in self.recent if other["url"] != station["url"])][:RECENT]
        self._settings.setValue("radio_recent", json.dumps(self.recent))

    def find(self, url: str) -> dict | None:
        """La pista de una emisora conocida, para recuperar la cola de la última vez."""
        return next((track(station) for station in (*self.favorites, *self.recent) if station["url"] == url), None)
