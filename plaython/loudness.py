"""Volumen parejo: mide las canciones que no traen su ganancia en las etiquetas (ReplayGain)."""

import contextlib
import math
import os

import mpv
import mutagen
from PySide6.QtCore import QObject, Signal

from .library import Library
from .media import is_url

TARGET = -18.0  # LUFS: la referencia de ReplayGain 2, así las medidas aquí suenan igual que las que ya traían el dato
MAX_BOOST = 12.0
MAX_LENGTH = 3 * 3600  # un audiolibro tardaría demasiado
_FILTER = "ebur128=metadata=1:peak=sample"
_LABEL = "medida"


def has_gain(path: str) -> bool:
    """Si el archivo ya trae su ganancia: entonces la aplica mpv."""
    try:
        names = " ".join(str(name) for name in mutagen.File(path).tags or ()).lower()
    except Exception:  # dañado, sin permiso o de un tipo que mutagen no conoce
        return False
    return "replaygain_track_gain" in names or "r128_track_gain" in names


def gain_for(loudness: float, peak: float) -> float:
    """Decibelios para llegar a TARGET, sin que el pico más alto distorsione."""
    if loudness <= -70:  # silencio
        return 0.0
    gain = min(TARGET - loudness, MAX_BOOST)
    if peak > 0:
        gain = min(gain, max(0.0, -20 * math.log10(peak))) if gain > 0 else gain
    return round(gain, 2)


class Leveler(QObject):
    """Mide de a una canción, en un mpv propio y sin sonido. Lo medido queda en la biblioteca."""

    ready = Signal(str, float)  # ruta y ganancia en dB
    _event = Signal(str, object)

    def __init__(self, library: Library, parent=None):
        super().__init__(parent)
        self._library = library
        self._mpv: mpv.MPV | None = None
        self._waiting: list[str] = []
        self._path = ""
        self._closed = False
        self._event.connect(self._on_event)

    def _start(self) -> None:
        self._mpv = mpv.MPV(
            vo="null",
            ao="null",
            ao_null_untimed="yes",  # tan rápido como se pueda
            video=False,
            sid="no",
            audio_display="no",
            idle="yes",
            keep_open="yes",  # la medida se lee al llegar al final, antes de cerrar
            load_scripts=False,
            ytdl=False,
        )
        self._mpv["af"] = f"@{_LABEL}:lavfi=graph=%{len(_FILTER)}%{_FILTER}"
        self._mpv.observe_property("eof-reached", lambda _, value: self._emit("end", value))
        self._mpv.event_callback("end-file")(lambda event: self._emit("failed", event.data.reason))

    def _emit(self, name: str, value: object) -> None:
        if not self._closed:
            self._event.emit(name, value)

    def gain(self, track: dict) -> float | None:
        """La ganancia ya medida; 0 si no hay que tocarla, o None si falta medirla."""
        path = track["path"]
        if track["kind"] != "audio" or is_url(path):
            return 0.0
        try:
            known = self._library.gain(path, os.path.getmtime(path))
        except OSError:
            return 0.0
        if known is not None:
            return known
        if (track["duration"] or 0) > MAX_LENGTH or has_gain(path):
            return 0.0
        return None

    def measure(self, tracks: list[dict]) -> None:
        """Pone estas canciones como las próximas a medir, en orden."""
        self._waiting = [track["path"] for track in tracks if self.gain(track) is None]
        self._next()

    def _next(self) -> None:
        if self._path or not self._waiting:
            return
        if not self._mpv:
            self._start()
        self._path = self._waiting.pop(0)
        self._mpv.pause = False
        self._mpv.command("loadfile", self._path, "replace")

    def _on_event(self, name: str, value: object) -> None:
        if self._closed or not self._path:
            return
        if name == "failed":
            if value != 4:  # solo interesa el error; lo demás es el cambio de archivo
                return
            gain = 0.0
        elif value is True:
            try:
                measured = self._mpv._get_property(f"af-metadata/{_LABEL}") or {}
                gain = gain_for(float(measured["lavfi.r128.I"]), float(measured.get("lavfi.r128.sample_peak", 0) or 0))
            except (AttributeError, KeyError, ValueError, TypeError):
                gain = 0.0
        else:
            return
        path, self._path = self._path, ""
        with contextlib.suppress(OSError):
            self._library.set_gain(path, os.path.getmtime(path), gain)
        self.ready.emit(path, gain)
        self._next()

    def stop(self) -> None:
        self._waiting = []

    def close(self) -> None:
        self._closed = True
        if self._mpv:
            self._mpv.terminate()
            self._mpv = None
