"""La vista Radio: se elige el país y aparecen sus emisoras."""

from PySide6.QtCore import QItemSelectionModel, Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import radio
from .i18n import tr
from .widgets import theme

FAVORITES = "favorites"


class StationsThread(QThread):
    """Pide las emisoras de un país sin congelar la ventana."""

    ready = Signal(str, object)

    def __init__(self, folder: str, country: str, parent=None):
        super().__init__(parent)
        self._folder = folder
        self.country = country

    def run(self) -> None:
        self.ready.emit(self.country, radio.stations(self._folder, self.country))


class RadioPage(QWidget):
    chosen = Signal(dict)  # la emisora que se quiere escuchar
    count_changed = Signal(int)

    def __init__(self, settings, folder: str, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._folder = folder
        self._thread: StationsThread | None = None
        self._stations: list[dict] = []  # todas las del lugar elegido
        self._shown: list[dict] = []
        self._query = ""
        self._playing = ""
        self._filled = False
        self.saved = radio.Saved(settings)

        self.place = QComboBox()
        self.place.setAccessibleName(tr("País"))
        self.genre = QComboBox()
        self.genre.setAccessibleName(tr("Género"))
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 0, 12, 6)
        self.region = QComboBox()
        self.region.setAccessibleName(tr("Provincia o estado"))
        self.city = QLineEdit()
        self.city.setPlaceholderText(tr("Localidad…"))
        self.city.setMinimumWidth(60)
        self.band = QComboBox()
        self.band.setAccessibleName(tr("AM o FM"))
        for text, band in ((tr("AM y FM"), ""), ("FM", "FM"), ("AM", "AM"), (tr("Sin dial"), radio.NOWHERE)):
            self.band.addItem(text, band)
        for combo, width in ((self.place, 140), (self.region, 168), (self.band, 88), (self.genre, 156)):
            combo.setMinimumWidth(width // 2)  # la ventana se puede achicar; si hay lugar, se reparte
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.view().setMinimumWidth(width)
        bar.addWidget(self.place, 140)
        bar.addWidget(self.region, 168)
        bar.addWidget(self.city, 110)
        bar.addWidget(self.band, 92)
        bar.addWidget(self.genre, 156)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["♥", tr("Emisora"), tr("Dial"), tr("Género"), tr("Lugar"), tr("Calidad")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        columns = self.table.horizontalHeader()
        columns.setHighlightSections(False)
        for column, width in enumerate((34, 300, 84, 200, 130, 130)):
            self.table.setColumnWidth(column, width)
        for column in (1, 3):
            columns.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

        empty = QWidget()
        self.note = QLabel()
        self.note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.note.setWordWrap(True)
        self.retry = QPushButton(tr("Probar otra vez"))
        column = QVBoxLayout(empty)
        column.addStretch()
        column.addWidget(self.note)
        column.addWidget(self.retry, alignment=Qt.AlignmentFlag.AlignHCenter)
        column.addStretch()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(empty)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(bar)
        layout.addWidget(self.stack, 1)

        self.place.activated.connect(lambda _: self._choose())
        self.genre.activated.connect(lambda _: self._show())
        self.band.activated.connect(lambda _: self._show())
        self.region.activated.connect(lambda _: self._narrow())
        self.city.textChanged.connect(lambda _: self._narrow())
        self.retry.clicked.connect(self._choose)
        self.table.cellDoubleClicked.connect(lambda row, column: column and self._play(row))
        self.table.cellActivated.connect(self._on_activated)
        self.table.cellClicked.connect(lambda row, column: None if column else self._toggle(row))
        self.table.customContextMenuRequested.connect(self._menu)

    def open(self) -> None:
        """Al entrar en la vista. Hasta que no se elige un país no se conecta a nada."""
        if self._filled:
            self.count_changed.emit(len(self._shown))
            return
        self._filled = True
        self.place.addItem(tr("Elige tu país…"), "")
        self.place.addItem("♥ " + tr("Mis emisoras"), FAVORITES)
        for code, name in radio.countries():
            self.place.addItem(name, code)
        self.place.setEditable(True)  # para escribir el nombre en vez de recorrer la lista
        self.place.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        completer = self.place.completer()
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.activated.connect(lambda _: self._choose())
        self.place.setCurrentIndex(max(0, self.place.findData(self._settings.value("radio_place", ""))))
        self.city.blockSignals(True)
        self.city.setText(self._settings.value("radio_city", ""))
        self.city.blockSignals(False)
        self._choose()

    def close_thread(self) -> None:
        if self._thread:
            self._thread.ready.disconnect()
            self._thread.wait()

    def set_query(self, text: str) -> None:
        self._query = text
        self._show()

    def set_playing(self, url: str) -> None:
        self._playing = url
        for row, station in enumerate(self._shown):
            self._paint(row, station)

    # Lugar y emisoras

    def _choose(self) -> None:
        place = self.place.currentData() or ""
        if place != self._settings.value("radio_place", ""):  # la zona era de otro país
            self._settings.setValue("radio_place", place)
            self._settings.setValue("radio_region", "")
            self.city.clear()
        self._stations = []
        if not place:
            self._say(tr("Elige tu país para ver sus emisoras.") + "\n" + tr("Plaython no detecta dónde estás."))
        elif place == FAVORITES:
            self._ready(place, self.saved.favorites)
        elif self._thread and self._thread.isRunning():
            self._say(tr("Buscando emisoras…"))  # al terminar se pide la elegida
        else:
            self._say(tr("Buscando emisoras…"))
            self._thread = StationsThread(self._folder, place, self)
            self._thread.ready.connect(self._ready)
            self._thread.finished.connect(self._check)
            self._thread.start()

    def _check(self) -> None:
        """Si mientras buscaba se eligió otro país, ahora le toca a ese."""
        place = self.place.currentData() or ""
        if place not in ("", FAVORITES, self._thread.country):
            self._choose()

    def _ready(self, place: str, found: list[dict] | None) -> None:
        if place != (self.place.currentData() or ""):
            return
        if found is None:
            self._say(tr("No se pudo abrir el directorio de emisoras. Revisa la conexión a internet."), retry=True)
            return
        self._stations = found
        chosen = self.genre.currentData()
        self.genre.clear()
        self.genre.addItem(tr("Todos los géneros"), "")
        for name in radio.genres(found):
            self.genre.addItem(name[:1].upper() + name[1:], name)
        self.genre.setCurrentIndex(max(0, self.genre.findData(chosen)))
        self.region.clear()
        self.region.addItem(tr("Todas las provincias"), "")
        for name in radio.regions(found):
            self.region.addItem(name, name)
        self.region.addItem(tr("Sin provincia indicada"), radio.NOWHERE)
        self.region.setCurrentIndex(max(0, self.region.findData(self._settings.value("radio_region", ""))))
        self._show()

    def _narrow(self) -> None:
        """La zona, que se recuerda para la próxima vez."""
        self._settings.setValue("radio_region", self.region.currentData() or "")
        self._settings.setValue("radio_city", self.city.text())
        self._show()

    def _say(self, text: str, retry: bool = False) -> None:
        self._shown = []
        self.note.setText(text)
        self.retry.setVisible(retry)
        for filter_ in (self.genre, self.band, self.region, self.city):
            filter_.setVisible(False)
        self.stack.setCurrentIndex(1)
        self.count_changed.emit(0)

    def _show(self) -> None:
        if not self._stations:
            if self.place.currentData() == FAVORITES:
                self._say(tr("Marca emisoras con ♥ y aparecerán aquí."))
            elif self.stack.currentIndex() == 0 or self.place.currentData() and not self._busy():
                self._say(tr("El directorio no tiene emisoras de este país."))
            return
        everywhere = self.place.currentData() == FAVORITES  # las guardadas se ven todas, sean de donde sean
        self.genre.setVisible(self.genre.count() > 1)
        self.band.setVisible(True)
        self.region.setVisible(not everywhere and self.region.count() > 2)
        self.city.setVisible(not everywhere)
        zone = ("", "") if everywhere else (self.region.currentData() or "", self.city.text())
        self._shown = radio.matching(
            self._stations, self._query, self.genre.currentData() or "", *zone, self.band.currentData()
        )
        self.table.setRowCount(0)
        self.table.setRowCount(len(self._shown))
        for row, station in enumerate(self._shown):
            quality = " · ".join(
                part for part in (station["codec"], f"{station['bitrate']} kb/s" if station["bitrate"] else "") if part
            )
            for column, text in enumerate(
                (
                    "",
                    station["name"],
                    " ".join(radio.dial(station)).strip(),
                    ", ".join(station["tags"]),
                    station["place"],
                    quality,
                )
            ):
                item = QTableWidgetItem(text)
                if column and text:
                    item.setToolTip(text)
                self.table.setItem(row, column, item)
            self._paint(row, station)
        self.stack.setCurrentIndex(0)
        self.count_changed.emit(len(self._shown))

    def _busy(self) -> bool:
        return bool(self._thread and self._thread.isRunning())

    def _paint(self, row: int, station: dict) -> None:
        heart = self.table.item(row, 0)
        heart.setText("♥" if self.saved.is_favorite(station) else "♡")
        heart.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        color = QColor(theme["accent"]) if station["url"] == self._playing else QColor(theme["text"])
        for column in range(self.table.columnCount()):
            self.table.item(row, column).setForeground(color)

    # Escuchar y guardar

    def _play(self, row: int) -> None:
        self.chosen.emit(self._shown[row])

    def _on_activated(self, row: int, column: int) -> None:
        """Con Intro; el doble clic ya lo atiende su propia señal."""
        if column and self._shown[row]["url"] != self._playing:
            self._play(row)

    def _toggle(self, row: int) -> None:
        self.saved.toggle(self._shown[row])
        if self.place.currentData() == FAVORITES:
            self._ready(FAVORITES, self.saved.favorites)
        else:
            self._paint(row, self._shown[row])

    def _menu(self, position) -> None:
        row = self.table.rowAt(position.y())
        if row < 0:
            return
        self.table.selectionModel().setCurrentIndex(
            self.table.model().index(row, 1),
            QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows,
        )
        menu = QMenu(self)
        menu.addAction(tr("Reproducir"), lambda: self._play(row))
        saved = self.saved.is_favorite(self._shown[row])
        menu.addAction(
            tr("Quitar de mis emisoras") if saved else tr("Guardar en mis emisoras"), lambda: self._toggle(row)
        )
        menu.exec(self.table.viewport().mapToGlobal(position))
