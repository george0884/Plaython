"""Miniaturas de la barra de tiempo: un mpv aparte, mudo, que solo busca imágenes."""

import contextlib

import mpv
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

WIDTH = 320  # se muestra a la mitad; así se ve nítida en pantallas de alta densidad


class Previews(QObject):
    """Pide con request(); la imagen llega por ready. Solo se busca la última que se pidió."""

    ready = Signal(int, QImage)  # segundo e imagen
    _found = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mpv: mpv.MPV | None = None
        self._path = ""
        self._wanted: int | None = None
        self._seeking: int | None = None
        self._last: tuple[int, QImage] | None = None
        self._closed = False
        self._found.connect(self._on_found)

    def _start(self) -> None:
        self._mpv = mpv.MPV(
            vo="null",
            ao="null",
            aid="no",
            sid="no",
            hwdec="no",
            idle="yes",
            pause=True,
            keep_open="yes",
            hr_seek="no",
            vf=f"scale={WIDTH}:-2",
            sws_scaler="fast-bilinear",
            vd_lavc_threads=2,
            vd_lavc_skiploopfilter="all",
            demuxer_max_bytes="16MiB",
            demuxer_max_back_bytes="1MiB",
            demuxer_readahead_secs=0,
            audio_display="no",
            osc=False,
            input_vo_keyboard=False,
        )
        self._mpv.event_callback("playback-restart")(self._on_restart)

    def _on_restart(self, _event) -> None:
        """La imagen está lista. Llega en el hilo de mpv: se copia aquí y se entrega en el de la ventana."""
        image = None
        with contextlib.suppress(Exception):  # sin imagen se muestra solo el tiempo
            # Según la versión de python-mpv, el resultado lo devuelve una función o la otra
            raw = self._mpv.command("screenshot-raw", "video") or self._mpv.node_command("screenshot-raw", "video")
            raw = {key.decode() if isinstance(key, bytes) else key: value for key, value in raw.items()}
            image = QImage(raw["data"], raw["w"], raw["h"], raw["stride"], QImage.Format.Format_RGB32)
            # mpv deja a cero el cuarto byte; sin quitarlo, el vídeo de detrás se trasluce. Además copia los datos.
            image = image.convertToFormat(QImage.Format.Format_RGB888)
        if not self._closed:
            self._found.emit(image)

    def _on_found(self, image: QImage | None) -> None:
        second, self._seeking = self._seeking, None
        if second is None or self._closed:
            return  # era de un vídeo que ya se cerró
        if image and not image.isNull():
            self._last = (second, image)
            self.ready.emit(second, image)
        if self._wanted not in (None, second):
            self._go()

    def request(self, path: str, second: int) -> None:
        if path != self._path:
            self.forget()
            if not self._mpv:
                self._start()
            self._path, self._wanted, self._seeking = path, second, second
            self._mpv["start"] = str(second)
            self._mpv.command("loadfile", path, "replace")
            return
        if self._last and self._last[0] == second:
            self._wanted = None
            self.ready.emit(*self._last)
            return
        self._wanted = second
        if self._seeking is None:
            self._go()

    def _go(self) -> None:
        self._seeking = self._wanted
        try:
            self._mpv.command("seek", self._seeking, "absolute+keyframes")
        except SystemError:  # el archivo no se pudo abrir
            self._seeking = None

    def forget(self) -> None:
        """Cierra el archivo, por ejemplo al cambiar de pista."""
        if self._path:
            self._mpv.command("stop")
        self._path, self._wanted, self._seeking, self._last = "", None, None, None

    def close(self) -> None:
        self._closed = True
        if self._mpv:
            self._mpv.terminate()
            self._mpv = None
