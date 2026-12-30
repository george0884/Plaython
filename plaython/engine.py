"""Motor de reproducción: envuelve libmpv y avisa con señales de Qt."""

import math

import mpv
from PySide6.QtCore import QElapsedTimer, QObject, QTimer, Signal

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
VISUALIZATIONS = {
    "Barras": "[aid1]showfreqs=s=1280x720:mode=bar:ascale=log:fscale=log:win_size=2048"
    ":colors=0x3aa0ff|0x7ee0ff,format=yuv420p[vo]",
    # Como los reproductores de los 90: barras en bloques verdes, amarillos y rojos según la altura, con el tope
    # que queda arriba y baja de a poco (lagfun recuerda la altura y se apaga; el tope es el borde de lo recordado).
    # Se dibuja el doble de alto y se usa la mitad de arriba: 60 dB en vez de 120, así se mueven con la música.
    # Todo en una sola cadena y en chico (40x180): una segunda fuente de imagen arranca en 0 y, al adelantar o
    # recuperar la sesión, tiene que fabricar todos los cuadros hasta ahí y congela la ventana.
    "Barras clásicas": "[aid1]showfreqs=s=40x360:mode=bar:ascale=log:fscale=log:win_size=2048:colors=white,"
    "crop=40:180:0:0,format=gray,lagfun=decay=0.95,"
    "geq=lum='if(gte(lum(X\\,Y)\\,250)+gt(lum(X\\,Y)\\,60)*lte(lum(X\\,Y-3)\\,60)\\,255\\,0)',format=gbrp,"
    # Rojo arriba, amarillo al medio, verde abajo
    "geq=r='r(X\\,Y)/255*if(lt(Y\\,H/2)\\,255\\,255-223*(2*Y/H-1))'"
    ":g='g(X\\,Y)/255*if(lt(Y\\,H/2)\\,32+176*2*Y/H\\,208+16*(2*Y/H-1))'"
    ":b='b(X\\,Y)/255*if(lt(Y\\,H/2)\\,32-32*2*Y/H\\,64*(2*Y/H-1))',"
    # Bloques: una línea negra cada 4 columnas y cada 3 filas, y después se agranda sin suavizar
    "scale=160x180:flags=neighbor,drawgrid=w=4:h=3:t=1:c=black,"
    "scale=1280x720:flags=neighbor,setsar=1,format=yuv420p[vo]",
    "Espectro": "[aid1]showcqt=s=1280x720:r=30:axis=0,format=yuv420p[vo]",
    "Ondas": "[aid1]showwaves=s=1280x720:mode=cline:r=30:colors=0x3aa0ff|0x7ee0ff,format=yuv420p[vo]",
    "Osciloscopio": "[aid1]avectorscope=s=720x720:r=30:zoom=2:rc=40:gc=160:bc=255,format=yuv420p[vo]",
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


def fade_volumes(volume: float, progress: float) -> tuple[float, float]:
    """Volúmenes de la pista que sale y de la que entra, con progress de 0 a 1.

    El fundido es de potencia constante, para que no se note un bajón en el
    medio. mpv eleva el volumen al cubo, de ahí la raíz cúbica.
    """
    angle = min(max(progress, 0), 1) * math.pi / 2
    return volume * max(0, math.cos(angle)) ** (1 / 3), volume * math.sin(angle) ** (1 / 3)


class Deck(QObject):
    """Una instancia de mpv. mpv avisa desde su propio hilo; la señal pasa al de la ventana."""

    event = Signal(int, str, object)

    def __init__(self, number: int, parent=None, **options):
        super().__init__(parent)
        self.number = number
        self.closed = False
        self.mpv = mpv.MPV(
            vo="libmpv",
            hwdec="auto-safe",
            audio_display="no",
            idle="yes",
            sub_auto="fuzzy",
            volume_max=100,
            gapless_audio="weak",
            prefetch_playlist="yes",
            input_default_bindings=False,
            input_vo_keyboard=False,
            osc=False,
            **options,
        )
        for name in ("time-pos", "duration", "pause", "track-list"):
            self.mpv.observe_property(name, self._emit)
        self.mpv.event_callback("file-loaded")(lambda _: self._emit("loaded", True))
        self.mpv.event_callback("end-file")(self._on_end)

    def _emit(self, name: str, value) -> None:
        if not self.closed and value is not None:
            self.event.emit(self.number, name, value)

    def _on_end(self, event) -> None:
        name = {END_EOF: "finished", END_ERROR: "failed"}.get(event.data.reason)
        if name:
            self._emit(name, True)

    def close(self) -> None:
        self.closed = True
        self.mpv.terminate()


class Visualizer:
    """Dibuja la música en un mpv propio y mudo que sigue la posición del que suena.

    Si la imagen saliera del mismo mpv que el sonido, este reabriría la salida
    de audio en cada pista y se perdería la reproducción sin pausas.
    """

    MAX_DRIFT = 0.12

    def __init__(self):
        self.mpv = mpv.MPV(vo="libmpv", ao="null", idle="yes", audio_display="no", input_vo_keyboard=False, osc=False)
        self._last_sync = QElapsedTimer()
        self.running = False

    def show(self, name: str, path: str, paused: bool) -> None:
        self.mpv["lavfi-complex"] = VISUALIZATIONS[name]
        self.mpv.pause = paused
        self.mpv.command("loadfile", path, "replace")
        self.running = True
        self._last_sync.start()

    def hide(self) -> None:
        self.running = False
        self.mpv.command("stop")

    def follow(self, position: float) -> None:
        """Corrige el desfase, sin insistir mientras la corrección anterior hace efecto."""
        if not self.running or self._last_sync.elapsed() < 500:
            return
        own = self.mpv.time_pos
        if own is not None and abs(own - position) > self.MAX_DRIFT:
            self.mpv.command("seek", position, "absolute", "exact")
            self._last_sync.restart()


class Engine(QObject):
    """Dos platos, como un DJ: suena el activo y el otro solo interviene en los fundidos."""

    position_changed = Signal(float)
    duration_changed = Signal(float)
    paused_changed = Signal(bool)
    finished = Signal()
    failed = Signal()
    loaded = Signal()
    tracks_changed = Signal()

    def __init__(self, parent=None, **options):
        super().__init__(parent)
        self.decks = [Deck(number, self, **options) for number in range(2)]
        self.visualizer = Visualizer()
        self.active = 0
        self.closed = False
        self._volume = 100
        self._queued: str | None = None  # siguiente pista, ya precargada en el plato activo
        self._fade_seconds = 0.0
        self._fade_done = 0.0
        self._fade_clock = QElapsedTimer()
        self._fade_timer = QTimer(self, interval=30)
        self._fade_timer.timeout.connect(self._fade_step)
        self._signals = {
            "time-pos": self.position_changed,
            "duration": self.duration_changed,
            "pause": self.paused_changed,
        }
        self._notices = {
            "track-list": self.tracks_changed,
            "loaded": self.loaded,
            "finished": self.finished,
            "failed": self.failed,
        }
        for deck in self.decks:
            deck.event.connect(self._on_event)

    @property
    def mpv(self) -> mpv.MPV:
        return self.decks[self.active].mpv

    def _on_event(self, number: int, name: str, value) -> None:
        if self.closed or number != self.active:
            return
        if name == "time-pos":
            self.visualizer.follow(value)
        if name in self._signals:
            self._signals[name].emit(value)
        else:
            self._notices[name].emit()

    def load(self, path: str, start: float = 0, paused: bool = False, fading: bool = False) -> None:
        """Abre un archivo en el plato activo. Con fading=True no corta el fundido en curso."""
        if not fading:
            self.cancel_fade()
        self._queued = None
        self.mpv["start"] = str(start) if start > 0 else "none"
        self.mpv.pause = paused
        self.clear_ab_loop()
        self.mpv.command("loadfile", path, "replace")

    # Sin pausas

    def set_next(self, path: str | None) -> None:
        """Precarga la pista siguiente para enlazarla sin hueco. None la descarta."""
        if path == self._queued:
            return
        self.mpv.command("playlist-clear")  # quita todas menos la que suena
        self._queued = path
        if path:
            self.mpv["start"] = "none"  # la posición inicial era solo para la primera
            self.mpv.command("loadfile", path, "append")

    def adopt_next(self, path: str) -> bool:
        """Al acabar una pista, dice si mpv ya ha pasado por su cuenta a la indicada."""
        adopted = path == self._queued
        self._queued = None
        if adopted:
            self.clear_ab_loop()
        return adopted

    @property
    def path(self) -> str | None:
        return self.mpv.path

    # Fundido

    def begin_fade(self, seconds: float) -> None:
        """Cambia de plato. El anterior se apaga poco a poco; después hay que llamar a load."""
        self.cancel_fade()
        self.mpv.command("playlist-clear")
        self._queued = None
        self.active = 1 - self.active
        self._fade_seconds, self._fade_done = seconds, 0.0
        self._fade_clock.start()
        self._fade_timer.start()
        self._apply_volume()

    @property
    def fading(self) -> bool:
        return self._fade_timer.isActive()

    def cancel_fade(self) -> None:
        if self.fading:
            self._fade_timer.stop()
            self.decks[1 - self.active].mpv.command("stop")
            self._apply_volume()

    def _fade_step(self) -> None:
        elapsed = self._fade_clock.restart() / 1000
        if not self.paused:
            self._fade_done += elapsed * self.mpv.speed
        if self._fade_done >= self._fade_seconds:
            self.cancel_fade()
        else:
            self._apply_volume()

    def _apply_volume(self) -> None:
        leaving = entering = self._volume
        if self.fading:
            leaving, entering = fade_volumes(self._volume, self._fade_done / self._fade_seconds)
        self.decks[self.active].mpv.volume = entering
        self.decks[1 - self.active].mpv.volume = leaving

    def stop(self) -> None:
        self.cancel_fade()
        self._queued = None
        self.mpv.command("stop")

    def set_paused(self, paused: bool) -> None:
        self.mpv.pause = paused
        self.visualizer.mpv.pause = paused
        if self.fading:
            self.decks[1 - self.active].mpv.pause = paused

    @property
    def paused(self) -> bool:
        return bool(self.mpv.pause)

    @property
    def duration(self) -> float:
        return self.mpv.duration or 0.0

    @property
    def position(self) -> float:
        return self.mpv.time_pos or 0.0

    def seek(self, seconds: float) -> None:
        if self.mpv.duration:
            self.mpv.command("seek", max(0, seconds), "absolute")

    def set_volume(self, volume: int) -> None:
        self._volume = volume
        self._apply_volume()

    def set_muted(self, muted: bool) -> None:
        self.set_option("mute", muted)

    def set_speed(self, speed: float) -> None:
        self.set_option("speed", speed)
        self.visualizer.mpv.speed = speed

    def set_equalizer(self, gains) -> None:
        self.set_option("af", eq_filter(gains))

    def set_aspect(self, aspect: str) -> None:
        self.set_option("video-aspect-override", aspect)

    def streams(self, kind: str) -> list[dict]:
        """Pistas de 'audio' o 'sub' del archivo actual."""
        return [t for t in self.mpv.track_list or [] if t["type"] == kind]

    def select_stream(self, kind: str, stream: int | None) -> None:
        name = {"audio": "aid", "sub": "sid"}[kind]
        self.mpv[name] = stream if stream is not None else "no"

    def add_subtitle(self, path: str) -> None:
        self.mpv.command("sub-add", path, "select")

    def set_option(self, name: str, value) -> None:
        for deck in self.decks:
            deck.mpv[name] = value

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

    @property
    def looping(self) -> bool:
        return self.mpv["ab-loop-b"] not in ("no", None, False)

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
        self._fade_timer.stop()
        for deck in self.decks:
            deck.close()
        self.visualizer.mpv.terminate()
