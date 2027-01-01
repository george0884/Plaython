"""DVD y Blu-ray: qué disco hay, qué títulos trae y cómo se abren.

mpv reproduce los discos, pero no dice qué títulos tienen: se lo preguntamos a las mismas bibliotecas que usa él.
"""

import contextlib
import ctypes
import os
import re
from pathlib import Path

from .i18n import tr

MIN_TITLE = 60  # los más cortos suelen ser avisos y presentaciones
SCHEMES = {"dvd": "dvd", "bluray": "bd"}
_MENU = re.compile(r"(dvd|bd)://menu(/.*)?")


class _BlurayTitle(ctypes.Structure):
    _fields_ = (
        ("index", ctypes.c_uint32),
        ("playlist", ctypes.c_uint32),
        ("duration", ctypes.c_uint64),  # a 90 kHz
        ("clips", ctypes.c_uint32),
        ("angles", ctypes.c_uint8),
        ("chapters", ctypes.c_uint32),
    )


def kind_of(path: str) -> str:
    """'dvd' o 'bluray' si la carpeta lo es; vacío si no."""
    folder = Path(path)
    for name, kind in (("VIDEO_TS", "dvd"), ("BDMV", "bluray")):
        if folder.name.upper() == name and folder.is_dir():
            return kind
        if (folder / name).is_dir() or (folder / name.lower()).is_dir():
            return kind
    return ""


def root_of(path: str) -> str:
    """La carpeta del disco, aunque se haya elegido la de dentro (VIDEO_TS o BDMV)."""
    folder = Path(path)
    return str(folder.parent if folder.name.upper() in ("VIDEO_TS", "BDMV") else folder)


def drives() -> list[str]:
    """Las lectoras del equipo."""
    return sorted(str(path) for path in Path("/dev").glob("sr[0-9]*"))


def _library(*names: str) -> ctypes.CDLL | None:
    for name in names:
        with contextlib.suppress(OSError):
            return ctypes.CDLL(name)
    return None


def _dvd_titles(device: str) -> list[dict] | None:
    library = _library("libdvdnav.so.4")
    if not library:
        return None
    handle = ctypes.c_void_p()
    if library.dvdnav_open(ctypes.byref(handle), os.fsencode(device)) != 1:
        return None
    try:
        count = ctypes.c_int32()
        if library.dvdnav_get_number_of_titles(handle, ctypes.byref(count)) != 1:
            return None
        describe = library.dvdnav_describe_title_chapters
        describe.restype = ctypes.c_uint32
        titles = []
        for number in range(1, count.value + 1):
            times, length = ctypes.POINTER(ctypes.c_uint64)(), ctypes.c_uint64()
            chapters = describe(handle, ctypes.c_int32(number), ctypes.byref(times), ctypes.byref(length))
            if times:
                ctypes.CDLL(None).free(times)
            titles.append({"number": number - 1, "duration": length.value / 90000, "chapters": chapters})
        return titles
    finally:
        library.dvdnav_close(handle)


def _bluray_titles(device: str) -> list[dict] | None:
    library = _library("libbluray.so.3", "libbluray.so.2")
    if not library:
        return None
    library.bd_open.restype = ctypes.c_void_p
    library.bd_open.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
    library.bd_get_titles.restype = ctypes.c_uint32
    library.bd_get_titles.argtypes = (ctypes.c_void_p, ctypes.c_uint8, ctypes.c_uint32)
    library.bd_get_title_info.restype = ctypes.POINTER(_BlurayTitle)
    library.bd_get_title_info.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint)
    library.bd_free_title_info.argtypes = (ctypes.c_void_p,)
    library.bd_close.argtypes = (ctypes.c_void_p,)
    handle = library.bd_open(os.fsencode(device), None)
    if not handle:
        return None
    try:
        titles = []
        for number in range(library.bd_get_titles(handle, 3, 0)):  # 3: sin repetidos
            info = library.bd_get_title_info(handle, number, 0)
            if info:
                found = info.contents
                titles.append(
                    {
                        "number": f"mpls/{found.playlist:05}",  # el índice cambia según la versión de mpv
                        "duration": found.duration / 90000,
                        "chapters": max(1, found.chapters),
                    }
                )
                library.bd_free_title_info(info)
        return titles
    finally:
        library.bd_close(handle)


def read(device: str) -> tuple[str, list[dict]] | None:
    """Tipo de disco y títulos de una lectora, una carpeta o una imagen .iso. None si no es un disco de vídeo.

    Puede tardar varios segundos con un disco de verdad.
    """
    readers = {"dvd": _dvd_titles, "bluray": _bluray_titles}
    known = kind_of(device)
    for kind in (known,) if known else ("dvd", "bluray"):
        titles = readers[kind](device)
        if titles:
            long = [title for title in titles if title["duration"] >= MIN_TITLE]
            return kind, long or titles
    return None


def has_menu(device: str) -> bool:
    """Si un DVD trae menú propio: los caseros y los copiados sin él arrancan en una pantalla vacía."""
    library = _library("libdvdread.so.8", "libdvdread.so.9", "libdvdread.so.4")
    if not library:
        return True
    library.DVDOpen.restype = ctypes.c_void_p
    library.DVDOpenFile.restype = ctypes.c_void_p
    library.DVDOpenFile.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_int)
    library.DVDCloseFile.argtypes = library.DVDClose.argtypes = (ctypes.c_void_p,)
    disc = library.DVDOpen(os.fsencode(device))
    if not disc:
        return True
    try:
        for number in range(0, 100):
            found = library.DVDOpenFile(disc, number, 2)  # 2: los vídeos del menú (VIDEO_TS.VOB, VTS_xx_0.VOB)
            if found:
                library.DVDCloseFile(found)
                return True
            if number and not _has_set(library, disc, number):
                return False
        return False
    finally:
        library.DVDClose(disc)


def _has_set(library: ctypes.CDLL, disc: int, number: int) -> bool:
    found = library.DVDOpenFile(disc, number, 0)  # 0: el índice de ese grupo de títulos
    if found:
        library.DVDCloseFile(found)
    return bool(found)


def address(kind: str, device: str, title: int | str | None = None) -> str:
    """La dirección que abre mpv. Sin título, el menú del disco."""
    return f"{SCHEMES[kind]}://{'menu' if title is None else title}/{device}"


def is_disc(path: str) -> bool:
    return path.startswith(("dvd://", "bd://"))


def is_menu(path: str) -> bool:
    return bool(_MENU.fullmatch(path))


def title_of(path: str) -> str:
    """Un nombre para la cola: «Vacaciones · Título 2»."""
    found = re.fullmatch(r"(?:dvd|bd)://(menu|mpls/\d+|\d*)/(.*)", path)
    if not found:
        return path
    number, device = found.groups()
    drive = "DVD" if path.startswith("dvd") else "Blu-ray"
    name = drive if device.startswith("/dev/") else Path(device).stem
    if number == "menu":
        part = tr("Menú")
    else:  # los DVD se cuentan desde 0; las listas de un Blu-ray llevan su propio número
        shown = int(number.removeprefix("mpls/")) if number.startswith("mpls/") else int(number or 0) + 1
        part = tr("Título {number}").format(number=shown)
    return f"{name} · {part}"


def main_title(titles: list[dict]) -> int:
    """El más largo: casi siempre, la película."""
    return max(range(len(titles)), key=lambda index: titles[index]["duration"])
