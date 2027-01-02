"""Motor de reproducción: envuelve libmpv y avisa con señales de Qt."""

import contextlib
import math

import mpv
from PySide6.QtCore import QElapsedTimer, QObject, QTimer, Signal

from .equalizer import eq_filter
from .i18n import N_, decimal, tr

VISUALIZATIONS = {
    N_("Barras"): "[aid1]showfreqs=s=1280x720:mode=bar:ascale=log:fscale=log:win_size=2048"
    ":colors=0x3aa0ff|0x7ee0ff,format=yuv420p[vo]",
    # Como los reproductores de los 90: barras en bloques verdes, amarillos y rojos según la altura, con el tope
    # que queda arriba y baja de a poco (lagfun recuerda la altura y se apaga; el tope es el borde de lo recordado).
    # Se dibuja el doble de alto y se usa la mitad de arriba: 60 dB en vez de 120, así se mueven con la música.
    # Todo en una sola cadena y en chico (40x180): una segunda fuente de imagen arranca en 0 y, al adelantar o
    # recuperar la sesión, tiene que fabricar todos los cuadros hasta ahí y congela la ventana.
    N_("Barras clásicas"): "[aid1]showfreqs=s=40x360:mode=bar:ascale=log:fscale=log:win_size=2048:colors=white,"
    "crop=40:180:0:0,format=gray,lagfun=decay=0.95,"
    "geq=lum='if(gte(lum(X\\,Y)\\,250)+gt(lum(X\\,Y)\\,60)*lte(lum(X\\,Y-3)\\,60)\\,255\\,0)',format=gbrp,"
    # Rojo arriba, amarillo al medio, verde abajo
    "geq=r='r(X\\,Y)/255*if(lt(Y\\,H/2)\\,255\\,255-223*(2*Y/H-1))'"
    ":g='g(X\\,Y)/255*if(lt(Y\\,H/2)\\,32+176*2*Y/H\\,208+16*(2*Y/H-1))'"
    ":b='b(X\\,Y)/255*if(lt(Y\\,H/2)\\,32-32*2*Y/H\\,64*(2*Y/H-1))',"
    # Bloques: una línea negra cada 4 columnas y cada 3 filas, y después se agranda sin suavizar
    "scale=160x180:flags=neighbor,drawgrid=w=4:h=3:t=1:c=black,"
    "scale=1280x720:flags=neighbor,setsar=1,format=yuv420p[vo]",
    N_("Espectro"): "[aid1]showcqt=s=1280x720:r=30:axis=0,format=yuv420p[vo]",
    N_("Ondas"): "[aid1]showwaves=s=1280x720:mode=cline:r=30:colors=0x3aa0ff|0x7ee0ff,format=yuv420p[vo]",
    N_("Osciloscopio"): "[aid1]avectorscope=s=720x720:r=30:zoom=2:rc=40:gc=160:bc=255,format=yuv420p[vo]",
}
# Modo de sonido envolvente -> canales que se piden a la salida de audio
SURROUND = {"": "auto-safe", "headphones": "stereo", "5.1": "5.1", "7.1": "7.1"}
# Altavoces virtuales: cada oído oye también los del otro lado, un poco más tarde y más apagados, como en una sala.
# Los traseros llegan con más retraso y menos agudos, que es lo que hace que parezcan estar detrás.
HEADPHONES = (
    "aformat=channel_layouts=5.1,asplit=3[a][b][c];"
    "[a]pan=stereo|c0=FL+0.6*FC+0.4*LFE+0.8*BL|c1=FR+0.6*FC+0.4*LFE+0.8*BR[near];"
    "[b]pan=stereo|c0=FR|c1=FL,adelay=0.27|0.27,lowpass=f=1500,volume=0.4[front];"
    "[c]pan=stereo|c0=BR|c1=BL,adelay=0.62|0.62,lowpass=f=900,volume=0.45[back];"
    "[near][front][back]amix=inputs=3:normalize=0,volume=-3dB,alimiter=limit=0.95:level=0"
)
# Formatos que se mandan sin decodificar. El cable óptico no tiene ancho de banda para los demás.
PASSTHROUGH = {
    "": {"dolby": "", "dts": ""},
    "hdmi": {"dolby": "ac3,eac3,truehd", "dts": "dts,dts-hd"},
    "optical": {"dolby": "ac3", "dts": "dts"},
}
CODEC_FAMILIES = {"ac3": "dolby", "eac3": "dolby", "truehd": "dolby", "dts": "dts"}
CODEC_NAMES = {"ac3": "Dolby Digital", "eac3": "Dolby Digital Plus", "truehd": "Dolby TrueHD", "dts": "DTS"}
FORMAT_NAMES = {"vorbis": "Vorbis", "opus": "Opus", "wavpack": "WavPack", "wmav2": "WMA", "wmapro": "WMA Pro"}
LOSSLESS = frozenset(("flac", "alac", "wavpack", "ape", "tta", "truehd", "mlp", "wmalossless"))
END_EOF, END_ERROR = 0, 4


def layout_name(layout: str, channels: int) -> str:
    """Nombre corriente de una disposición de canales de mpv: '5.1(side)' -> '5.1'."""
    name = layout.split("(")[0]
    if name in ("mono", "stereo"):
        return tr("Mono") if name == "mono" else tr("Estéreo")
    return name if name.replace(".", "").isdigit() else tr("{channels} canales").format(channels=channels)


def quality_text(codec: str, rate: int, bitrate: float, bits: int) -> str:
    """Resumen corto, como 'FLAC · Hi-Res · 24 bits · 96 kHz · 2300 kb/s'. Omite lo que no se sabe (0)."""
    pcm = codec.startswith("pcm_")
    parts = []
    if codec and codec not in CODEC_NAMES:  # Dolby y DTS ya salen junto a los canales
        parts.append("PCM" if pcm else FORMAT_NAMES.get(codec, codec.upper()))
    if pcm or codec in LOSSLESS:
        parts.append("Hi-Res" if bits >= 24 or rate > 48000 else tr("Sin pérdida"))
        if bits:
            parts.append(f"{bits} bits")
    if rate:
        parts.append(decimal(f"{rate / 1000:g} kHz"))
    if bitrate >= 1000:
        parts.append(f"{bitrate / 1000:.0f} kb/s")
    return " · ".join(parts)


def surround_filter(mode: str, channels: int) -> str:
    """Filtro de mpv para el sonido envolvente, según los canales que trae la pista.

    El estéreo se reparte entre todos los altavoces; lo que ya viene en varios canales se respeta.
    """
    if not mode:
        return ""
    graph = []
    if channels <= 2:
        layout = "5.1" if mode == "headphones" else mode
        graph.append(f"aformat=channel_layouts=stereo,surround=chl_out={layout}")
    if mode == "headphones":
        graph.append(HEADPHONES)
    if not graph:
        return ""
    text = ",".join(graph)
    return f"lavfi=graph=%{len(text)}%{text}"  # con la longitud delante, mpv no interpreta los corchetes


def boost_filter(volume: int) -> str:
    """Lo que pasa del 100 %: sube el sonido y frena los picos, para que no distorsione."""
    if volume <= 100:
        return ""
    gain = 60 * math.log10(volume / 100)  # la misma curva cúbica que usa mpv hasta el 100 %
    graph = f"volume={gain:.2f}dB,alimiter=limit=0.95:attack=5:release=80:level=0"
    return f"lavfi=graph=%{len(graph)}%{graph}"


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
        self.channels = 2  # de la pista que suena; estéreo mientras no se sepa
        self.passthrough = False
        self.filters = ""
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
        self.disc_menus = self._knows("disc-menu")  # los menús propios de DVD y Blu-ray: desde mpv 0.42
        if self.disc_menus:
            self.mpv.observe_property("disc-menu-active", lambda _, on: self._emit("disc-menu", bool(on)))
        for name in ("time-pos", "duration", "pause", "track-list", "audio-params", "metadata"):
            self.mpv.observe_property(name, self._emit)
        self.mpv.event_callback("file-loaded")(lambda _: self._emit("loaded", True))
        self.mpv.event_callback("end-file")(self._on_end)

    def _knows(self, option: str) -> bool:
        try:
            self.mpv[option]
        except (AttributeError, ValueError):
            return False
        return True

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
        self.mpv["keepaspect"] = name == "Osciloscopio"  # las demás llenan todo el ancho; esta se deformaría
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
    devices_changed = Signal()  # se conectó o se quitó una salida de sonido
    disc_menu_changed = Signal(bool)  # el disco muestra su menú
    announced = Signal(str)  # lo que dice la radio que está sonando

    def __init__(self, parent=None, **options):
        super().__init__(parent)
        self.decks = [Deck(number, self, **options) for number in range(2)]
        self.visualizer = Visualizer()
        self.active = 0
        self.closed = False
        self._volume = 100
        self._equalizer = ""
        self._surround = ""
        self._boost = ""
        self._passthrough = {"dolby": "", "dts": ""}
        self._device = "auto"
        self._gain_steps: list[float] = []
        self._gain_timer = QTimer(self, interval=60)
        self._gain_timer.timeout.connect(self._gain_step)
        self.disc_menu = False
        plain = self.decks[0].mpv["sub-ass-override"]
        self.ass_override = {True: "yes", False: "no"}.get(plain, plain)  # cada versión de mpv trae el suyo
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
        self.decks[0].mpv.observe_property("audio-device-list", self.decks[0]._emit)

    @property
    def mpv(self) -> mpv.MPV:
        return self.decks[self.active].mpv

    def _on_event(self, number: int, name: str, value) -> None:
        if self.closed:
            return
        if name == "audio-params":  # de cualquiera de los dos: el que se apaga en un fundido también suena
            self._on_audio_format(self.decks[number], value)
            if number == self.active:
                self.tracks_changed.emit()
            return
        if name == "audio-device-list":
            self._use_device()
            self.devices_changed.emit()
            return
        if number != self.active:
            return
        if name == "disc-menu":
            self.disc_menu = value
            self.disc_menu_changed.emit(value)
            return
        if name == "metadata":
            if text := value.get("icy-title"):
                self.announced.emit(text)
            return
        if name == "time-pos":
            self.visualizer.follow(value)
        if name in self._signals:
            self._signals[name].emit(value)
        else:
            self._notices[name].emit()

    def load(self, path: str, start: float = 0, paused: bool = False, fading: bool = False, gain: float = 0) -> None:
        """Abre un archivo en el plato activo. Con fading=True no corta el fundido en curso."""
        if not fading:
            self.cancel_fade()
        self._queued = None
        self.set_gain(gain)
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
        # Si la pista acabó antes de poner la siguiente en cola, mpv está parado aunque la tenga anotada.
        adopted = path == self._queued and not self.mpv.idle_active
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
        leaving = entering = volume = min(self._volume, 100)  # el resto lo sube un filtro
        if self.fading:
            leaving, entering = fade_volumes(volume, self._fade_done / self._fade_seconds)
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

    def seek(self, seconds: float, exact: bool = False) -> None:
        if self.mpv.duration:
            self.mpv.command("seek", max(0, seconds), "absolute+exact" if exact else "absolute")

    def show_text(self, text: str, milliseconds: int = 1200) -> None:
        """Aviso breve sobre la imagen del vídeo."""
        self.mpv.command("show-text", text, milliseconds)

    def set_volume(self, volume: int) -> None:
        self._volume = volume
        self._apply_volume()
        if (boost := boost_filter(volume)) != self._boost:
            self._boost = boost
            self._apply_filters(*self.decks)

    # Salida de sonido

    def devices(self) -> list[tuple[str, str]]:
        """Nombre interno y descripción de cada salida. Se omiten las que son solo otro nombre de la misma."""
        found = [(d["name"], d.get("description") or d["name"]) for d in self.decks[0].mpv.audio_device_list or []]
        own = [name for name, _ in found if "/" in name]
        return [(name, text) for name, text in found if name != "auto" and ("/" in name or not own)]

    def set_device(self, name: str) -> None:
        """Por dónde suena; 'auto' para la que elija el sistema. Si no está conectada, se usa esa mientras tanto."""
        self._device = name
        self._use_device()

    def _use_device(self) -> None:
        present = self._device in [name for name, _ in self.devices()]
        wanted = self._device if present else "auto"
        for deck in self.decks:
            if deck.mpv["audio-device"] != wanted:
                deck.mpv["audio-device"] = wanted

    # Volumen parejo

    def set_leveling(self, mode: str) -> None:
        """'track' o 'album' para aplicar la ganancia de cada canción; vacío para no tocar nada."""
        self.set_option("replaygain", mode or "no")

    def set_gain(self, gain: float) -> None:
        """Los decibelios de la pista que suena, si no los trae el archivo."""
        self._gain_timer.stop()
        self.mpv["replaygain-fallback"] = float(gain)

    def glide_gain(self, gain: float) -> None:
        """Lo mismo, pero de a poco: la canción ya está sonando."""
        now = float(self.mpv["replaygain-fallback"])
        self._gain_steps = [now + (gain - now) * step / 25 for step in range(25, 0, -1)]
        self._gain_timer.start()

    def _gain_step(self) -> None:
        self.mpv["replaygain-fallback"] = self._gain_steps.pop()
        if not self._gain_steps:
            self._gain_timer.stop()

    def set_muted(self, muted: bool) -> None:
        self.set_option("mute", muted)

    def set_speed(self, speed: float) -> None:
        self.set_option("speed", speed)
        self.visualizer.mpv.speed = speed

    def set_equalizer(self, state: dict) -> None:
        self._equalizer = eq_filter(state)
        self._apply_filters(*self.decks)

    def set_surround(self, mode: str) -> None:
        """Una clave de SURROUND; vacío para dejar el sonido como viene."""
        if mode == self._surround:
            return
        self._surround = mode
        self._apply_filters(*self.decks)
        self.set_option("audio-channels", SURROUND[mode])
        for deck in self.decks:
            # Cerca del final mpv ya no tiene nada que decodificar y, al reabrir la salida, se queda parado.
            # Saltar cero segundos le hace leer otra vez lo que falta; en una radio en directo no hace falta.
            if deck.mpv.seekable is not False:
                with contextlib.suppress(SystemError):  # no hay nada abierto
                    deck.mpv.command("seek", 0, "relative", "exact")

    def set_passthrough(self, family: str, mode: str) -> None:
        """Manda 'dolby' o 'dts' sin decodificar, para que lo haga el receptor. El modo es una clave de PASSTHROUGH."""
        if mode == self._passthrough[family]:
            return
        self._passthrough[family] = mode
        codecs = (PASSTHROUGH[chosen][name] for name, chosen in self._passthrough.items())
        self.set_option("audio-spdif", ",".join(filter(None, codecs)))
        for deck in self.decks:
            stream = self._audio_stream(deck)
            if CODEC_FAMILIES.get(stream.get("codec")) == family:
                # mpv solo mira la opción al abrir la pista de audio.
                deck.mpv["aid"] = "no"
                deck.mpv["aid"] = stream["id"]

    @property
    def passthrough(self) -> bool:
        """Si lo que suena va sin decodificar: no le afectan ni el volumen ni los filtros."""
        return self.decks[self.active].passthrough

    def _on_audio_format(self, deck: Deck, params: dict) -> None:
        passthrough = str(params.get("format", "")).startswith("spdif")
        channels = params.get("channel-count", 2)
        if (channels, passthrough) != (deck.channels, deck.passthrough):
            deck.channels, deck.passthrough = channels, passthrough
            self._apply_filters(deck)

    def _apply_filters(self, *decks: Deck) -> None:
        for deck in decks:
            filters = (self._equalizer, surround_filter(self._surround, deck.channels), self._boost)
            text = "" if deck.passthrough else ",".join(f for f in filters if f)
            if text != deck.filters:
                deck.filters = text
                deck.mpv["af"] = text

    @staticmethod
    def _audio_stream(deck: Deck) -> dict:
        """La pista de audio elegida, o vacío si no hay."""
        return next((t for t in deck.mpv.track_list or [] if t["type"] == "audio" and t.get("selected")), {})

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

    def set_subtitle_style(self, style: dict) -> None:
        """Opciones de mpv y su valor. Las que esta versión no conoce se saltan: cambian de nombre entre una y otra."""
        for name, value in style.items():
            with contextlib.suppress(AttributeError, ValueError, TypeError):
                self.set_option(name, value)

    # Discos y archivos privados

    @property
    def disc_menus(self) -> bool:
        return self.decks[0].disc_menus

    def navigate(self, action: str, *point: float) -> None:
        """Mueve el menú del disco: up, down, left, right, select, menu, mouse-move o mouse-click."""
        with contextlib.suppress(SystemError, ValueError, OSError):  # en ese momento no hay menú
            self.mpv.command("discnav", action, *(f"{value:.4f}" for value in point))

    def picture_point(self, x: float, y: float) -> tuple[float, float]:
        """De la superficie (0 a 1) a la imagen, sin contar las franjas negras."""
        size = self.mpv._get_property("osd-dimensions") or {}
        width, height = size.get("w") or 1, size.get("h") or 1
        left, top = size.get("ml", 0), size.get("mt", 0)
        inner_width = max(1, width - left - size.get("mr", 0))
        inner_height = max(1, height - top - size.get("mb", 0))
        return tuple(
            min(1.0, max(0.0, v)) for v in ((x * width - left) / inner_width, (y * height - top) / inner_height)
        )

    def serve(self, scheme: str, opener) -> None:
        """Hace que las direcciones de ese tipo las lea opener(dirección), que devuelve algo con read, seek y close."""
        for deck in self.decks:
            deck.mpv.register_stream_protocol(scheme, opener)

    def set_option(self, name: str, value) -> None:
        for deck in self.decks:
            deck.mpv[name] = value

    def frame_step(self, backwards: bool = False) -> None:
        self.mpv.command("frame-back-step" if backwards else "frame-step")

    def cycle_ab_loop(self) -> str:
        """Marca A, luego B y luego borra el tramo. Devuelve qué se ha hecho."""
        self.mpv.command("ab-loop")
        if self.mpv["ab-loop-a"] in ("no", None, False):
            return tr("Tramo A-B desactivado")
        if self.mpv["ab-loop-b"] in ("no", None, False):
            return tr("Inicio del tramo marcado (A)")
        return tr("Repitiendo el tramo A-B")

    @property
    def looping(self) -> bool:
        return self.mpv["ab-loop-b"] not in ("no", None, False)

    def clear_ab_loop(self) -> None:
        self.mpv["ab-loop-a"] = self.mpv["ab-loop-b"] = "no"

    def chapters(self) -> list[dict]:
        return self.mpv.chapter_list or []

    def set_chapter(self, index: int) -> None:
        self.mpv.chapter = index

    @staticmethod
    def _codec_name(stream: dict) -> str:
        """Dolby o DTS, con su nombre comercial; vacío para los demás formatos."""
        name = CODEC_NAMES.get(stream.get("codec"), "")
        atmos = "atmos" in (stream.get("codec-profile") or "").lower()  # mpv antiguos no dan el perfil
        return tr("{name} con Atmos").format(name=name) if name and atmos else name

    @property
    def codec_family(self) -> str:
        """'dolby' o 'dts' si la pista que suena lo es; vacío si no."""
        return CODEC_FAMILIES.get(self._audio_stream(self.decks[self.active]).get("codec"), "")

    def sound_format(self) -> str:
        """Lo que trae la pista que suena: 'Estéreo', '2.1', 'Dolby Digital 5.1'... Vacío si no hay sonido."""
        deck = self.decks[self.active]
        stream = self._audio_stream(deck)
        if not stream:
            return ""
        # Lo decodificado manda sobre lo que anuncia el archivo, salvo si va directo al receptor.
        params = {} if deck.passthrough else deck.mpv.audio_params or {}
        layout = params.get("hr-channels") or stream.get("demux-channels") or ""
        channels = params.get("channel-count") or stream.get("demux-channel-count") or 0
        if not channels:
            return self._codec_name(stream)
        return f"{self._codec_name(stream)} {layout_name(layout, channels)}".strip()

    def quality(self, bitrate: float = 0, bits: int = 0) -> str:
        """Formato y calidad de lo que suena. Los datos que ya se sepan del archivo mandan sobre los de mpv."""
        deck = self.decks[self.active]
        stream = self._audio_stream(deck)
        if not stream:
            return ""
        params = {} if deck.passthrough else deck.mpv.audio_params or {}
        rate = params.get("samplerate") or stream.get("demux-samplerate") or 0
        bitrate = bitrate or stream.get("demux-bitrate") or deck.mpv.audio_bitrate or 0
        return quality_text(stream.get("codec") or "", rate, bitrate, bits)

    def details(self) -> dict[str, str]:
        """Datos técnicos del archivo en reproducción."""
        get = self.mpv._get_property
        result = {}
        for label, name, form in (
            (N_("Formato"), "file-format", str),
            (N_("Tamaño"), "file-size", lambda v: f"{v / 1048576:.1f} MB"),
            (N_("Vídeo"), "video-codec", str),
            (N_("Resolución"), "video-params/w", lambda v: f"{v} × {get('video-params/h')}"),
            (N_("Fotogramas"), "container-fps", lambda v: f"{v:.3g} fps"),
            (N_("Aceleración"), "hwdec-current", str),
            (N_("Audio"), "audio-codec", str),
            (N_("Muestreo"), "audio-params/samplerate", lambda v: f"{v} Hz"),
            (N_("Canales"), "audio-params/hr-channels", str),
            (N_("Salida"), "audio-out-params/hr-channels", str),
            (N_("Tasa de audio"), "audio-bitrate", lambda v: f"{v / 1000:.0f} kb/s"),
        ):
            try:
                value = get(name)
            except Exception:  # la propiedad no existe para este archivo
                continue
            if value not in (None, ""):
                result[label] = form(value)
        stream = self._audio_stream(self.decks[self.active])
        if stream.get("codec") in CODEC_NAMES:
            result["Audio"] = self._codec_name(stream)
        if self.passthrough:
            result["Canales"] = stream.get("demux-channels", result.get("Canales", ""))
            result["Salida"] = tr("Directa al receptor, sin decodificar")
        return result

    def screenshot(self, path: str) -> None:
        self.mpv.command("screenshot-to-file", path, "subtitles")

    def close(self) -> None:
        self.closed = True
        self._fade_timer.stop()
        self._gain_timer.stop()
        for deck in self.decks:
            deck.close()
        self.visualizer.mpv.terminate()
