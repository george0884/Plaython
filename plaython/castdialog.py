"""Ventana para enviar a la tele: elegir el equipo y manejarlo desde aquí."""

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import casting
from .i18n import tr
from .media import format_time
from .widgets import ClickSlider, icon, tool_button

ROLE = Qt.ItemDataRole.UserRole


_leaving: set[QThread] = set()  # búsquedas de ventanas ya cerradas


class _Search(QThread):
    found = Signal(list)

    def run(self) -> None:
        self.found.emit(casting.find())


class CastDialog(QDialog):
    started = Signal()  # la tele ya tiene el archivo
    ended = Signal(str, float)  # estado final y segundo en el que quedó
    _news = Signal(object, str, float, float)

    def __init__(self, path: str, title: str, position: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Enviar a la tele"))
        self.resize(460, 340)
        self.path, self.title, self.position = path, title, position
        self.cast: casting.Cast | None = None
        self._search: _Search | None = None
        self._state = ""
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_list())
        self.pages.addWidget(self._build_remote())
        layout = QVBoxLayout(self)
        layout.addWidget(self.pages)
        self._news.connect(self._on_news)
        self.search()

    def _build_list(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        name = QLabel(self.title)
        name.setWordWrap(True)
        name.setStyleSheet("font-weight: 600;")
        self.devices = QListWidget()
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.again = QPushButton(tr("Buscar otra vez"))
        self.send = QPushButton(tr("Enviar"))
        self.send.setDefault(True)
        self.send.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.again)
        row.addStretch()
        row.addWidget(self.send)
        for widget in (name, self.devices, self.note):
            layout.addWidget(widget)
        layout.addLayout(row)
        self.again.clicked.connect(self.search)
        self.send.clicked.connect(self.start)
        self.devices.itemDoubleClicked.connect(lambda _: self.start())
        self.devices.currentItemChanged.connect(lambda item, _: self._on_device(item))
        return page

    def _build_remote(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.playing_on = QLabel()
        self.playing_on.setWordWrap(True)
        self.playing_on.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.seek = ClickSlider()
        self.seek.setRange(0, 0)
        self.seek.setAccessibleName(tr("Posición"))
        self.elapsed, self.total = QLabel(format_time(0)), QLabel(format_time(0))
        bar = QHBoxLayout()
        bar.addWidget(self.elapsed)
        bar.addWidget(self.seek, 1)
        bar.addWidget(self.total)
        self.play_button = tool_button("pause", tr("Pausa"), 34)
        quieter, louder = QPushButton("−"), QPushButton("+")
        quieter.setToolTip(tr("Bajar volumen"))
        louder.setToolTip(tr("Subir volumen"))
        for button in (quieter, louder):
            button.setAccessibleName(button.toolTip())
            button.setFixedWidth(40)
            button.setAutoDefault(False)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(quieter)
        row.addWidget(self.play_button)
        row.addWidget(louder)
        row.addStretch()
        stop = QPushButton(tr("Dejar de enviar y seguir aquí"))
        stop.setAutoDefault(False)
        layout.addStretch()
        layout.addWidget(self.playing_on)
        layout.addSpacing(12)
        layout.addLayout(bar)
        layout.addLayout(row)
        layout.addStretch()
        layout.addWidget(stop, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.play_button.clicked.connect(self.toggle)
        quieter.clicked.connect(lambda: self._order("volume", -5))
        louder.clicked.connect(lambda: self._order("volume", 5))
        self.seek.sliderReleased.connect(lambda: self._order("seek", self.seek.value() / 1000))
        self.seek.sliderMoved.connect(lambda value: self.elapsed.setText(format_time(value / 1000)))
        stop.clicked.connect(self.close)
        return page

    # Elegir la tele

    def search(self) -> None:
        if self._search:
            return
        self.devices.clear()
        self.again.setEnabled(False)
        self.note.setText(tr("Buscando teles en tu red…"))
        self._search = _Search(self)
        self._search.found.connect(self._on_found)
        self._search.finished.connect(self._on_searched)
        self._search.start()

    def _on_found(self, devices: list) -> None:
        for device in devices:
            kind = "DLNA" if device.kind == casting.DLNA else "Chromecast"
            QListWidgetItem(f"{device.name}   ({kind})", self.devices).setData(ROLE, device)
        if devices:
            self.note.clear()
            self.devices.setCurrentRow(0)
        else:
            self.note.setText(
                tr(
                    "No se encontró ninguna. Tiene que estar encendida y en la misma red que este equipo. Algunas traen"
                    " DLNA apagado en sus ajustes."
                )
            )

    def _on_searched(self) -> None:
        self._search = None
        self.again.setEnabled(True)

    def _on_device(self, item: QListWidgetItem | None) -> None:
        self.send.setEnabled(item is not None)
        device = item.data(ROLE) if item else None
        doubtful = (
            device
            and device.kind == casting.CHROMECAST
            and not self.path.lower().endswith(tuple(casting.CHROMECAST_OK))
        )
        self.note.setText(tr("Es probable que este equipo no abra archivos de este tipo.") if doubtful else "")

    def start(self) -> None:
        item = self.devices.currentItem()
        if not item or self.cast:
            return
        device = item.data(ROLE)
        self._state = ""
        self.playing_on.setText(tr("Enviando a {name}…").format(name=device.name))
        self.pages.setCurrentIndex(1)
        token = object()  # los avisos de un envío anterior ya no cuentan
        self._token = token
        self.cast = casting.Cast(
            device, self.path, self.title, self.position, lambda *news: self._news.emit(token, *news)
        )

    # Manejarla

    def _order(self, name: str, *values) -> None:
        if self.cast:
            self.cast.order(name, *values)

    def toggle(self) -> None:
        self._order("pause" if self._state == "playing" else "play")

    def _on_news(self, token: object, state: str, position: float, duration: float) -> None:
        if not self.cast or token is not self._token:
            return
        if state in ("stopped", "failed", "unreachable"):
            self._finish(state)
            return
        if state in ("playing", "paused") and not self._state:
            self.playing_on.setText(tr("Se ve en {name}").format(name=self.cast.device.name))
            self._state = state
            self.started.emit()
        if self._state and state != "loading":
            self._state = state
            self.position = position or self.position
        playing = self._state != "paused"
        self.play_button.setIcon(icon("pause" if playing else "play"))
        self.play_button.setToolTip(tr("Pausa") if playing else tr("Reproducir"))
        if not self.seek.isSliderDown():
            self.seek.setRange(0, int(duration * 1000))
            self.seek.setValue(int(position * 1000))
            self.elapsed.setText(format_time(position))
        self.total.setText(format_time(duration))

    def _finish(self, state: str) -> None:
        self.cast = None
        self.pages.setCurrentIndex(0)
        texts = {
            "failed": tr("La tele no pudo abrir este archivo: quizá no conoce su formato."),
            "unreachable": tr(
                "La tele no llegó a pedir el archivo. Suele ser el cortafuegos de este equipo, que no deja entrar"
                " conexiones de la red."
            ),
        }
        self.note.setText(texts.get(state, ""))
        self.ended.emit(state, self.position)

    def done(self, result: int) -> None:
        if self._search:  # puede tardar: termina sola, sin esperar por ella
            search, self._search = self._search, None
            search.found.disconnect()
            search.finished.disconnect()
            search.setParent(None)
            _leaving.add(search)
            search.finished.connect(lambda: _leaving.discard(search))
        if cast := self.cast:
            self.cast = None
            cast.close()
            self.ended.emit("stopped", self.position)
        super().done(result)

    def closeEvent(self, event) -> None:
        self.done(0)
        event.accept()
