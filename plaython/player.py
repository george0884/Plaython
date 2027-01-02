"""Une la cola, el motor y la biblioteca."""

from PySide6.QtCore import QObject, Signal

from .engine import Engine
from .i18n import tr
from .library import Library
from .loudness import Leveler
from .media import format_time, is_url
from .playqueue import REPEAT_ONE, PlayQueue

RESUME_FROM = 10  # antes de este segundo no vale la pena recordarlo
LIVE_MINIMUM = 20  # si una radio dura menos que esto, no es un corte: no funciona
RESUME_MINIMUM = 60  # los vídeos más cortos empiezan siempre de cero


class Player(QObject):
    track_changed = Signal(object)  # dict de la pista o None
    state_changed = Signal()
    queue_changed = Signal()
    slept = Signal()  # se paró al acabar la pista, como se pidió
    message = Signal(str)
    resumed = Signal(str)  # aviso de que un vídeo sigue donde se dejó

    def __init__(self, engine: Engine, library: Library, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.library = library
        self.queue = PlayQueue()
        self.visualization = ""
        self.active = False  # hay una pista cargada en el motor
        self.stop_after_current = False
        self.resume = True  # seguir cada vídeo donde se dejó
        self._watching: tuple[str, float] | None = None  # vídeo abierto y por dónde va
        self._watched_duration = 0.0
        self._saved_at = 0.0
        self.crossfade = 0  # segundos de fundido; con 0 las pistas se enlazan sin pausa
        self.leveling = ""  # volumen parejo: track, album o vacío
        self.leveler = Leveler(library, self)
        self.leveler.ready.connect(self._on_measured)
        self.private_session = False  # no anota nada de lo que se ve o se escucha
        self._ready = False  # la pista actual ya está abierta
        self._failures = 0
        self._heard = 0.0
        self._counted = False
        self.queue_changed.connect(self._prepare_next)
        engine.finished.connect(self._on_finished)
        engine.failed.connect(self._on_failed)
        engine.loaded.connect(self._on_loaded)
        engine.position_changed.connect(self._on_position)
        engine.duration_changed.connect(self._on_duration)
        engine.paused_changed.connect(lambda _: self.state_changed.emit())

    @property
    def current(self) -> dict | None:
        return self.queue.current

    @property
    def playing(self) -> bool:
        return self.active and not self.engine.paused

    def play_tracks(self, tracks: list[dict], index: int = 0) -> None:
        if tracks:
            self.queue.set(tracks, index)
            self.queue_changed.emit()
            self._failures = 0
            self._load()

    def restore(self, tracks: list[dict], index: int, position: float) -> None:
        """Recupera la sesión anterior, en pausa."""
        self.queue.set(tracks, index)
        self.queue_changed.emit()
        if self.current:
            self._load(start=position, paused=True)

    def enqueue(self, tracks: list[dict], after_current: bool = False) -> None:
        self.queue.add(tracks, after_current)
        self.queue_changed.emit()

    def remove(self, indices: list[int]) -> None:
        was_playing = self.playing
        if self.queue.remove(indices):
            if self.current and was_playing:
                self._load()
            else:
                self.stop()
                self.track_changed.emit(self.current)
        self.queue_changed.emit()

    def move(self, source: int, target: int) -> None:
        self.queue.move(source, target)
        self._prepare_next()

    def set_shuffle(self, enabled: bool) -> None:
        self.queue.set_shuffle(enabled)
        self._prepare_next()

    def set_repeat(self, mode: str) -> None:
        self.queue.repeat = mode
        self._prepare_next()

    def set_stop_after_current(self, enabled: bool) -> None:
        self.stop_after_current = enabled
        self._prepare_next()

    def clear(self) -> None:
        self.queue.set([])
        self.stop()
        self.queue_changed.emit()
        self.track_changed.emit(None)

    def jump(self, index: int) -> None:
        if self.queue.jump(index):
            self._failures = 0
            self._load()

    def toggle(self) -> None:
        if self.active:
            self.engine.set_paused(not self.engine.paused)
        elif self.current or self.queue.next():
            self._load()

    def play(self) -> None:
        if not self.playing:
            self.toggle()

    def pause(self) -> None:
        if self.active:
            self.engine.set_paused(True)

    def stop(self) -> None:
        self.save_position()
        self._watching = None
        self.active = self._ready = False
        self.engine.stop()
        self.engine.visualizer.hide()
        self.state_changed.emit()

    def next(self) -> None:
        self._failures = 0
        if self.queue.next():
            self._load()

    def previous(self) -> None:
        self._failures = 0
        if self.active and self.engine.position > 5:
            self.engine.seek(0)
        elif self.queue.previous():
            self._load()

    def set_visualization(self, name: str) -> None:
        self.visualization = name
        self._show_visualization()

    @property
    def visualizing(self) -> bool:
        return bool(self.visualization) and self.active and self._can_visualize()

    def _show_visualization(self) -> None:
        if self.visualizing:
            self.engine.visualizer.show(self.visualization, self.current["path"], self.engine.paused)
        else:
            self.engine.visualizer.hide()

    def _next_music(self) -> dict | None:
        """La pista siguiente, si ella y la actual son música en disco y se pueden enlazar."""
        if self.stop_after_current:
            return None
        pair = (self.current, self.queue.peek())
        if all(track and track["kind"] == "audio" and not is_url(track["path"]) for track in pair):
            return pair[1]
        return None

    def _prepare_next(self) -> None:
        if self.active and self._ready:
            track = self._next_music()
            self.engine.set_next(track["path"] if track else None)

    def _maybe_crossfade(self, position: float) -> None:
        duration = self.engine.duration
        if not self.crossfade or self.engine.passthrough or not self._ready or not duration or self.engine.looping:
            return
        # En pistas muy cortas el fundido ocupa como mucho un tercio.
        fade = min(self.crossfade, duration / 3)
        remaining = duration - position
        if not 0.2 < remaining <= fade or self.queue.repeat == REPEAT_ONE or not self._next_music():
            return
        if not self._counted:
            self._count_play()
        self.queue.next(auto=True)
        self._load(fade=remaining)

    def save_position(self) -> None:
        """Anota por dónde va el vídeo; si está empezando o acabando, lo olvida."""
        if not self._watching or not self.resume or self.private_session:
            return
        path, position = self._watching
        duration = self._watched_duration
        ending = duration - position < min(90, duration * 0.05)
        keep = duration >= RESUME_MINIMUM and position >= RESUME_FROM and not ending
        self.library.set_position(path, position if keep else 0)
        self._saved_at = position

    def set_resume(self, enabled: bool) -> None:
        self.resume = enabled
        if not enabled:
            self.library.forget_positions()

    def _resume_point(self) -> float:
        track = self.current
        if not self.resume or track["kind"] != "video" or is_url(track["path"]):
            return 0
        position = self.library.position(track["path"])
        if track["duration"] and position >= track["duration"]:
            return 0  # cambiaron el archivo por otro más corto
        return position

    def _can_visualize(self) -> bool:
        track = self.current
        return bool(track) and track["kind"] == "audio" and not is_url(track["path"])

    def _load(self, start: float = 0, paused: bool = False, fade: float = 0) -> None:
        self.save_position()
        self._watching = None
        self.active = True
        self._ready = self._counted = False
        self._heard = 0.0
        resumed = 0 if start or fade else self._resume_point()
        start = start or resumed
        if fade:
            self.engine.begin_fade(fade)
        # La ventana prepara la superficie de vídeo antes de cargar el archivo.
        self.track_changed.emit(self.current)
        self.engine.load(self.current["path"], start, paused, fading=bool(fade), gain=self._gain())
        self._measure()
        if resumed:
            text = tr("Sigue en {time}. Con «Anterior» vuelve al principio.")
            self.resumed.emit(text.format(time=format_time(resumed)))
        self._show_visualization()
        self.state_changed.emit()

    def _on_loaded(self) -> None:
        if not self.active:
            return
        self._failures = 0
        self._ready = True
        self._prepare_next()

    def _on_position(self, position: float) -> None:
        self._heard = position  # al terminar, el motor ya no lo sabe
        duration = self.current["duration"] if self.current else 0
        if self.active and not self._counted and duration and position > duration / 2:
            self._count_play()
        if self.active:
            self._follow_video(position)
            self._maybe_crossfade(position)

    def _follow_video(self, position: float) -> None:
        track = self.current
        if not self._ready or not track or track["kind"] != "video" or is_url(track["path"]):
            return
        self._watching = (track["path"], position)
        self._watched_duration = self.engine.duration
        if abs(position - self._saved_at) >= 10:  # por si el equipo se apaga de golpe
            self.save_position()

    # Volumen parejo

    def set_leveling(self, mode: str) -> None:
        self.leveling = mode
        self.engine.set_leveling(mode)
        if not mode:
            self.leveler.stop()
        elif self.active:
            self.engine.set_gain(self._gain())
            self._measure()

    def _gain(self) -> float:
        return (self.leveler.gain(self.current) or 0.0) if self.leveling else 0.0

    def _measure(self) -> None:
        """Mide la que suena y las que siguen, para que ya se sepa cuando les toque."""
        if self.leveling and self.current:
            after = self.queue.items[self.queue.index + 1 : self.queue.index + 4]
            tracks = [self.current, self.queue.peek(), *after]
            self.leveler.measure(list({t["path"]: t for t in tracks if t}.values()))

    def _on_measured(self, path: str, gain: float) -> None:
        if self.active and self.leveling and self.current and self.current["path"] == path:
            self.engine.glide_gain(gain)

    def _count_play(self) -> None:
        self._counted = True
        if self.private_session:
            return
        self.library.mark_played(self.current["path"])

    def _on_duration(self, duration: float) -> None:
        if self.active and self.current and not self.current["duration"] and not self.current.get("live"):
            self.current["duration"] = duration
            self.library.set_duration(self.current["path"], duration)

    def _on_finished(self) -> None:
        if not self.active:
            return
        if self.current.get("live") and self._heard > LIVE_MINIMUM and not self.stop_after_current:
            self._load()  # una radio no termina: se cortó la conexión
            return
        if self._watching:  # visto entero: la próxima vez, desde el principio
            if not self.private_session:
                self.library.set_position(self._watching[0], 0)
            self._watching = None
        if not self._counted:  # pistas tan cortas que no llegaron a avisar de la mitad
            self._count_play()
        if self.stop_after_current:
            self.stop_after_current = False
            self.queue.next()
            self.stop()
            self.track_changed.emit(self.current)
            self.slept.emit()
        elif track := self.queue.next(auto=True):
            if self.engine.adopt_next(track["path"]):
                self._ready = self._counted = False
                self.engine.set_gain(self._gain())
                self._measure()
                self.track_changed.emit(track)
                self._show_visualization()
                self.state_changed.emit()
            else:
                self._load()
        else:
            self.stop()

    def _on_failed(self) -> None:
        if not self.active:
            return
        self._failures += 1
        self.message.emit(tr("No se pudo reproducir: {title}").format(title=self.current["title"]))
        # Con toda la cola rota se para en vez de dar vueltas sin fin.
        if self._failures < len(self.queue.items) and self.queue.next():
            self._load(paused=self.engine.paused)
        else:
            self.stop()
