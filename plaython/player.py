"""Une la cola, el motor y la biblioteca."""

from PySide6.QtCore import QObject, Signal

from .engine import Engine
from .library import Library
from .media import is_url
from .playqueue import PlayQueue


class Player(QObject):
    track_changed = Signal(object)  # dict de la pista o None
    state_changed = Signal()
    queue_changed = Signal()
    slept = Signal()  # se paró al acabar la pista, como se pidió
    message = Signal(str)

    def __init__(self, engine: Engine, library: Library, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.library = library
        self.queue = PlayQueue()
        self.visualization = ""
        self.active = False  # hay una pista cargada en el motor
        self.stop_after_current = False
        self._failures = 0
        self._counted = False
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
        self.active = False
        self.engine.stop()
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
        if self.active and self._can_visualize():
            self.engine.set_visualization(name)

    def _can_visualize(self) -> bool:
        track = self.current
        return bool(track) and track["kind"] == "audio" and not is_url(track["path"])

    def _load(self, start: float = 0, paused: bool = False) -> None:
        self.active = True
        self._counted = False
        # La ventana prepara la superficie de vídeo antes de cargar el archivo.
        self.track_changed.emit(self.current)
        visualization = self.visualization if self._can_visualize() else ""
        self.engine.load(self.current["path"], visualization, start, paused)
        self.state_changed.emit()

    def _on_loaded(self) -> None:
        self._failures = 0

    def _on_position(self, position: float) -> None:
        duration = self.current["duration"] if self.current else 0
        if self.active and not self._counted and duration and position > duration / 2:
            self._count_play()

    def _count_play(self) -> None:
        self._counted = True
        self.library.mark_played(self.current["path"])

    def _on_duration(self, duration: float) -> None:
        if self.active and self.current and not self.current["duration"]:
            self.current["duration"] = duration
            self.library.set_duration(self.current["path"], duration)

    def _on_finished(self) -> None:
        if not self.active:
            return
        if not self._counted:  # pistas tan cortas que no llegaron a avisar de la mitad
            self._count_play()
        if self.stop_after_current:
            self.stop_after_current = False
            self.queue.next()
            self.stop()
            self.track_changed.emit(self.current)
            self.slept.emit()
        elif self.queue.next(auto=True):
            self._load()
        else:
            self.stop()

    def _on_failed(self) -> None:
        if not self.active:
            return
        self._failures += 1
        self.message.emit(f"No se pudo reproducir: {self.current['title']}")
        # Con toda la cola rota se para en vez de dar vueltas sin fin.
        if self._failures < len(self.queue.items) and self.queue.next():
            self._load(paused=self.engine.paused)
        else:
            self.stop()
