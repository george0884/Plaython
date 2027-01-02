"""Integración con el escritorio Linux: MPRIS (teclas multimedia) y salvapantallas."""

from PySide6.QtCore import ClassInfo, Property, QObject, QUrl, Signal, Slot
from PySide6.QtDBus import QDBusAbstractAdaptor, QDBusConnection, QDBusMessage, QDBusObjectPath

from .i18n import tr
from .media import is_url
from .player import Player
from .playqueue import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE
from .radio import on_air

SERVICE = "org.mpris.MediaPlayer2.plaython"
PATH = "/org/mpris/MediaPlayer2"
PLAYER_INTERFACE = "org.mpris.MediaPlayer2.Player"
LOOP = {REPEAT_OFF: "None", REPEAT_ALL: "Playlist", REPEAT_ONE: "Track"}


@ClassInfo({"D-Bus Interface": "org.mpris.MediaPlayer2"})
class _Root(QDBusAbstractAdaptor):
    def __init__(self, parent, window):
        super().__init__(parent)
        self._window = window

    CanQuit = Property(bool, lambda self: True)
    CanRaise = Property(bool, lambda self: True)
    HasTrackList = Property(bool, lambda self: False)
    Identity = Property(str, lambda self: "Plaython")
    DesktopEntry = Property(str, lambda self: "plaython")
    SupportedUriSchemes = Property("QStringList", lambda self: ["file", "http", "https"])
    SupportedMimeTypes = Property("QStringList", lambda self: ["audio/mpeg", "audio/flac", "video/mp4"])

    @Slot()
    def Raise(self):
        self._window.bring_to_front()

    @Slot()
    def Quit(self):
        self._window.close()  # con el bloqueo para niños puesto, no se cierra


@ClassInfo({"D-Bus Interface": PLAYER_INTERFACE})
class _Player(QDBusAbstractAdaptor):
    Seeked = Signal("qlonglong")

    def __init__(self, parent, window):
        super().__init__(parent)
        self._window = window
        self._player: Player = window.player

    def status(self) -> str:
        if not self._player.active:
            return "Stopped"
        return "Playing" if self._player.playing else "Paused"

    def metadata(self) -> dict:
        track = on_air(self._player.current)
        if not track:
            return {"mpris:trackid": QDBusObjectPath("/org/mpris/MediaPlayer2/TrackList/NoTrack")}
        if track.get("private"):  # ni el título ni nada: lo muestran el panel y la pantalla de bloqueo
            track = {**track, "title": tr("Privado"), "artist": "", "album": "", "path": "privado://"}
        path = track["path"]
        return {
            "mpris:trackid": QDBusObjectPath(f"/org/plaython/track/{self._player.queue.index}"),
            "mpris:length": int(track["duration"] * 1_000_000),
            "xesam:title": track["title"],
            "xesam:artist": [track["artist"]],
            "xesam:album": track["album"],
            "xesam:url": path if is_url(path) else QUrl.fromLocalFile(path).toString(),
        }

    def _free(self) -> bool:
        """Con el bloqueo para niños puesto, las teclas multimedia tampoco hacen nada."""
        return not self._window.kids.active

    def _set_volume(self, value: float) -> None:
        if self._free():
            self._window.set_volume(round(value * 100))

    def _set_shuffle(self, value: bool) -> None:
        if self._free():
            self._window.set_shuffle(value)

    def _set_loop(self, value: str) -> None:
        if self._free():
            self._window.set_repeat(next((k for k, v in LOOP.items() if v == value), REPEAT_OFF))

    PlaybackStatus = Property(str, status)
    LoopStatus = Property(str, lambda self: LOOP[self._player.queue.repeat], _set_loop)
    Shuffle = Property(bool, lambda self: self._player.queue.shuffle, _set_shuffle)
    Volume = Property(float, lambda self: self._window.volume.value() / 100, _set_volume)
    Metadata = Property("QVariantMap", metadata)
    Position = Property("qlonglong", lambda self: int(self._player.engine.position * 1_000_000))
    Rate = Property(float, lambda self: 1.0)
    MinimumRate = Property(float, lambda self: 1.0)
    MaximumRate = Property(float, lambda self: 1.0)
    CanGoNext = Property(bool, lambda self: True)
    CanGoPrevious = Property(bool, lambda self: True)
    CanPlay = Property(bool, lambda self: True)
    CanPause = Property(bool, lambda self: True)
    CanSeek = Property(bool, lambda self: True)
    CanControl = Property(bool, lambda self: True)

    @Slot()
    def Play(self):
        if self._free():
            self._player.play()

    @Slot()
    def Pause(self):
        if self._free():
            self._player.pause()

    @Slot()
    def PlayPause(self):
        if self._free():
            self._player.toggle()

    @Slot()
    def Stop(self):
        if self._free():
            self._player.stop()

    @Slot()
    def Next(self):
        if self._free():
            self._player.next()

    @Slot()
    def Previous(self):
        if self._free():
            self._player.previous()

    @Slot("qlonglong")
    def Seek(self, offset):
        if self._free():
            self._player.engine.seek(self._player.engine.position + offset / 1_000_000)

    @Slot(QDBusObjectPath, "qlonglong")
    def SetPosition(self, _track, position):
        if self._free():
            self._player.engine.seek(position / 1_000_000)

    @Slot(str)
    def OpenUri(self, uri):
        if self._free():
            self._window.open_paths([uri])


class Desktop(QObject):
    """Si no hay D-Bus (Windows, macOS, sesiones mínimas) no hace nada."""

    def __init__(self, window):
        super().__init__(window)
        self._player = window.player
        self._inhibited = False
        self._bus = QDBusConnection.sessionBus()
        self._root = _Root(self, window)
        self._adaptor = _Player(self, window)
        self.available = self._bus.isConnected() and self._bus.registerObject(PATH, self)
        if self.available:
            self._bus.registerService(SERVICE)
            self._player.track_changed.connect(self.update)
            self._player.state_changed.connect(self.update)
            self._player.engine.duration_changed.connect(self.update)

    def update(self, *_) -> None:
        message = QDBusMessage.createSignal(PATH, "org.freedesktop.DBus.Properties", "PropertiesChanged")
        changed = {"PlaybackStatus": self._adaptor.status(), "Metadata": self._adaptor.metadata()}
        message.setArguments([PLAYER_INTERFACE, changed, []])
        self._bus.send(message)
        track = self._player.current
        self.inhibit(bool(self._player.playing and track and track["kind"] == "video"))

    def inhibit(self, enabled: bool) -> None:
        """Evita que se apague la pantalla durante un vídeo."""
        if enabled == self._inhibited:
            return
        self._inhibited = enabled
        name = "plaython-inhibit"
        if not enabled:
            # El bloqueo dura lo que dure su conexión, así que basta con cerrarla.
            QDBusConnection.disconnectFromBus(name)
            return
        bus = QDBusConnection.connectToBus(QDBusConnection.BusType.SessionBus, name)
        message = QDBusMessage.createMethodCall(
            "org.freedesktop.ScreenSaver",
            "/org/freedesktop/ScreenSaver",
            "org.freedesktop.ScreenSaver",
            "Inhibit",
        )
        message.setArguments(["Plaython", tr("Reproduciendo vídeo")])
        bus.send(message)
