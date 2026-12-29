"""Motor de reproducción: envuelve libmpv y avisa con señales de Qt."""

import mpv
from PySide6.QtCore import QObject, Signal

EQ_BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
EQ_PRESETS = {
    "Plano": (0,) * 10,
    "Rock": (5, 4, 2, 0, -1, -1, 1, 3, 4, 5),
    "Pop": (-1, 1, 3, 4, 3, 1, 0, -1, -1, -1),
    "Jazz": (3, 2, 1, 2, -1, -1, 0, 1, 2, 3),
    "Clásica": (4, 3, 2, 1, 0, 0, 0, 2, 3, 4),
    "Electrónica": (5, 4, 1, 0, -2, 1, 0, 1, 4, 5),
    "Graves": (7, 6, 5, 3, 1, 0, 0, 0, 0, 0),
    "Voz": (-3, -2, 0, 2, 4, 4, 3, 2, 0, -1),
}
_SPLIT = "[aid1]asplit[ao][v];[v]"
VISUALIZATIONS = {
    "Barras": _SPLIT + "showfreqs=s=1280x720:mode=bar:ascale=log:fscale=log:win_size=2048"
    ":colors=0x3aa0ff|0x7ee0ff,format=yuv420p[vo]",
    "Espectro": _SPLIT + "showcqt=s=1280x720:r=30:axis=0,format=yuv420p[vo]",
    "Ondas": _SPLIT + "showwaves=s=1280x720:mode=cline:r=30:colors=0x3aa0ff|0x7ee0ff,format=yuv420p[vo]",
    "Osciloscopio": _SPLIT + "avectorscope=s=720x720:r=30:zoom=2:rc=40:gc=160:bc=255,format=yuv420p[vo]",
}
END_EOF, END_ERROR = 0, 4


def eq_filter(gains) -> str:
    """Filtro de mpv para el ecualizador; vacío si todas las bandas están a cero."""
    bands = [
        f"equalizer=f={freq}:width_type=o:width=1:g={gain}" for freq, gain in zip(EQ_BANDS, gains, strict=True) if gain
    ]
    if not bands:
        return ""
    # Baja el volumen lo mismo que sube la banda más alta, para no distorsionar.
    headroom = max(0, *gains)
    return f"lavfi=[volume=-{headroom}dB,{','.join(bands)}]"


class Engine(QObject):
    position_changed = Signal(float)
    duration_changed = Signal(float)
    paused_changed = Signal(bool)
    finished = Signal()
    failed = Signal()
    loaded = Signal()
    tracks_changed = Signal()

    def __init__(self, parent=None, **options):
        super().__init__(parent)
        self.mpv = mpv.MPV(
            vo="libmpv",
            hwdec="auto-safe",
            audio_display="no",
            idle="yes",
            sub_auto="fuzzy",
            volume_max=100,
            input_default_bindings=False,
            input_vo_keyboard=False,
            osc=False,
            **options,
        )
        self.closed = False
        # mpv llama desde su propio hilo; las señales de Qt pasan al de la ventana.
        self.mpv.observe_property("time-pos", lambda _, v: self._emit(self.position_changed, v))
        self.mpv.observe_property("duration", lambda _, v: self._emit(self.duration_changed, v))
        self.mpv.observe_property("pause", lambda _, v: self._emit(self.paused_changed, v))
        self.mpv.observe_property("track-list", lambda _, v: self._emit(self.tracks_changed))
        self.mpv.event_callback("file-loaded")(lambda _: self._emit(self.loaded))
        self.mpv.event_callback("end-file")(self._on_end)

    def _emit(self, signal, *args) -> None:
        if not self.closed and None not in args:
            signal.emit(*args)

    def _on_end(self, event) -> None:
        reason = event.data.reason
        if reason == END_EOF:
            self._emit(self.finished)
        elif reason == END_ERROR:
            self._emit(self.failed)

    def load(self, path: str, visualization: str = "", start: float = 0, paused: bool = False) -> None:
        self.mpv["lavfi-complex"] = VISUALIZATIONS.get(visualization, "")
        self.mpv["start"] = str(start) if start > 0 else "none"
        self.mpv.pause = paused
        self.clear_ab_loop()
        self.mpv.command("loadfile", path, "replace")

    def set_visualization(self, name: str) -> None:
        self.mpv["lavfi-complex"] = VISUALIZATIONS.get(name, "")
        if not name:
            self.mpv.aid = "auto"

    def stop(self) -> None:
        self.mpv.command("stop")

    def set_paused(self, paused: bool) -> None:
        self.mpv.pause = paused

    @property
    def paused(self) -> bool:
        return bool(self.mpv.pause)

    @property
    def position(self) -> float:
        return self.mpv.time_pos or 0.0

    def seek(self, seconds: float) -> None:
        if self.mpv.duration:
            self.mpv.command("seek", max(0, seconds), "absolute")

    def set_volume(self, volume: int) -> None:
        self.mpv.volume = volume

    def set_muted(self, muted: bool) -> None:
        self.mpv.mute = muted

    def set_speed(self, speed: float) -> None:
        self.mpv.speed = speed

    def set_equalizer(self, gains) -> None:
        self.mpv.af = eq_filter(gains)

    def set_aspect(self, aspect: str) -> None:
        self.mpv["video-aspect-override"] = aspect

    def streams(self, kind: str) -> list[dict]:
        """Pistas de 'audio' o 'sub' del archivo actual."""
        return [t for t in self.mpv.track_list or [] if t["type"] == kind]

    def select_stream(self, kind: str, stream: int | None) -> None:
        name = {"audio": "aid", "sub": "sid"}[kind]
        self.mpv[name] = stream if stream is not None else "no"

    def add_subtitle(self, path: str) -> None:
        self.mpv.command("sub-add", path, "select")

    def set_option(self, name: str, value) -> None:
        self.mpv[name] = value

    def frame_step(self, backwards: bool = False) -> None:
        self.mpv.command("frame-back-step" if backwards else "frame-step")

    def cycle_ab_loop(self) -> str:
        """Marca A, luego B y luego borra el tramo. Devuelve qué se ha hecho."""
        self.mpv.command("ab-loop")
        if self.mpv["ab-loop-a"] in ("no", None, False):
            return "Tramo A-B desactivado"
        if self.mpv["ab-loop-b"] in ("no", None, False):
            return "Inicio del tramo marcado (A)"
        return "Repitiendo el tramo A-B"

    def clear_ab_loop(self) -> None:
        self.mpv["ab-loop-a"] = self.mpv["ab-loop-b"] = "no"

    def chapters(self) -> list[dict]:
        return self.mpv.chapter_list or []

    def set_chapter(self, index: int) -> None:
        self.mpv.chapter = index

    def details(self) -> dict[str, str]:
        """Datos técnicos del archivo en reproducción."""
        get = self.mpv._get_property
        result = {}
        for label, name, form in (
            ("Formato", "file-format", str),
            ("Tamaño", "file-size", lambda v: f"{v / 1048576:.1f} MB"),
            ("Vídeo", "video-codec", str),
            ("Resolución", "video-params/w", lambda v: f"{v} × {get('video-params/h')}"),
            ("Fotogramas", "container-fps", lambda v: f"{v:.3g} fps"),
            ("Aceleración", "hwdec-current", str),
            ("Audio", "audio-codec", str),
            ("Muestreo", "audio-params/samplerate", lambda v: f"{v} Hz"),
            ("Canales", "audio-params/channel-count", str),
            ("Tasa de audio", "audio-bitrate", lambda v: f"{v / 1000:.0f} kb/s"),
        ):
            try:
                value = get(name)
            except Exception:  # la propiedad no existe para este archivo
                continue
            if value not in (None, ""):
                result[label] = form(value)
        return result

    def screenshot(self, path: str) -> None:
        self.mpv.command("screenshot-to-file", path, "subtitles")

    def close(self) -> None:
        self.closed = True
        self.mpv.terminate()
