"""Ventana principal."""

import contextlib
import hashlib
import html
import json
import os
import time
from datetime import datetime
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QPoint,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QAction, QActionGroup, QColor, QDesktopServices, QIcon, QImage, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableView,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QTreeWidgetItemIterator,
    QVBoxLayout,
    QWidget,
)

from . import __version__, covers, discs, equalizer, i18n, integration, lyrics, radio, updates
from .castdialog import CastDialog
from .desktop import Desktop
from .dialogs import AdjustDialog, DiscDialog, FoldersDialog, TagDialog, WelcomeDialog
from .engine import PASSTHROUGH, SURROUND, VISUALIZATIONS, Engine
from .eqwindow import EqualizerDialog
from .i18n import N_, tr
from .library import Library, fold
from .media import (
    MEDIA_EXTS,
    PLAYLIST_EXTS,
    SUBTITLE_EXTS,
    find_media,
    format_time,
    is_url,
    read_cover,
    read_quality,
    to_path,
)
from .player import Player
from .playlists import read_m3u, write_m3u
from .playqueue import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE
from .previews import Previews
from .private import KidsLock, PasswordDialog, PinDialog, VaultThread
from .radiopage import RadioPage
from .subtitledialogs import SubtitleSearchDialog, SubtitleStyleDialog, mpv_style, read_style
from .vault import SCHEME, Vault, VaultError, free_name
from .widgets import (
    ACCENTS,
    LIGHT_THEMES,
    THEMES,
    ClickLabel,
    ClickSlider,
    CoverWidget,
    LyricsView,
    PreviewBox,
    TrackModel,
    VideoWidget,
    color_icon,
    cover_pixmap,
    icon,
    mark_button,
    placeholder_cover,
    sound_button,
    stylesheet,
    theme,
    tool_button,
)

ROLE = Qt.ItemDataRole.UserRole
SPEEDS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
ASPECTS = {N_("Automática"): "-1", "16:9": "16:9", "4:3": "4:3", "21:9": "21:9"}
VIEW_NAMES = {
    "songs": N_("Canciones"),
    "artist": N_("Artistas"),
    "album": N_("Álbumes"),
    "genre": N_("Géneros"),
    "videos": N_("Vídeos"),
    "favorites": N_("Favoritos"),
    "most_played": N_("Más reproducidas"),
    "recent": N_("Añadidas recientemente"),
    "folders": N_("Carpetas"),
    "radio": N_("Radio"),
    "private": N_("Privado"),
}
UNKNOWN = N_("(Desconocido)")
SURROUND_NAMES = {
    N_("No"): "",
    N_("Auriculares (altavoces virtuales)"): "headphones",
    N_("Altavoces 5.1"): "5.1",
    N_("Altavoces 7.1"): "7.1",
}
LEVELING = {N_("No"): "", N_("Cada canción igual"): "track", N_("Cada disco igual"): "album"}
PASSTHROUGH_NAMES = {
    "": N_("Decodificar en Plaython"),
    "hdmi": N_("Directo al receptor por HDMI"),
    "optical": N_("Directo al receptor por cable óptico"),
}
ATMOS_NAMES = {"hdmi": N_("Directo al receptor por HDMI (con Atmos)")}
AUTHOR = "https://george0884.github.io/"
WEB = "https://george0884.github.io/Plaython/"
DONATE = {"es": WEB + "#donar"}  # en los demás idiomas, la web en inglés
CODE = "https://github.com/george0884/Plaython"
CREDITS = "https://github.com/george0884/Plaython/blob/main/CREDITOS.md"
PRIVACY = N_("""<b>Plaython no recoge datos.</b> No tiene métricas, publicidad, cuentas ni rastreadores. Tu biblioteca,
tus listas y tus ajustes se quedan en tu equipo.
<br><br>Por su cuenta, solo se conecta a internet para esto, y se puede apagar:
<ul>
<li><b>Carátulas que faltan:</b> envía el artista y el álbum (o el título) a MusicBrainz, y baja la imagen de Cover Art
Archive. Se apaga en <b>Ver → Buscar carátulas en internet</b>.</li>
<li><b>Radio:</b> cuando eliges un país, le pide su lista de emisoras a Radio Browser, y al escuchar una se conecta a
ella. Plaython no detecta dónde estás.</li>
<li><b>Letras de canciones:</b> viene apagado. Si lo enciendes en <b>Ver → Buscar letras en internet</b>, envía el
artista, el título, el álbum y la duración a LRCLIB.</li>
{updates}</ul>
Al buscar subtítulos, envía el título y una huella del vídeo a OpenSubtitles. Al enviar a la tele, el archivo va
directo a ella por la red de tu casa.
<br><br>
Como en cualquier conexión, esos servicios ven tu dirección IP y la versión de Plaython. Si abres una dirección de
internet para reproducirla, Plaython se conecta a ella.
<br><br>Para saber cuánto se usa, el autor solo mira los contadores públicos de descargas de GitHub y Launchpad.""")
PRIVACY_UPDATES = N_("""<li><b>Versiones nuevas:</b> pregunta a GitHub, una vez al día, cuál es la última. Se apaga en
<b>Ayuda → Avisar de versiones nuevas</b>.</li>
""")
DISC_KEYS = {
    Qt.Key.Key_Up: "up",
    Qt.Key.Key_Down: "down",
    Qt.Key.Key_Left: "left",
    Qt.Key.Key_Right: "right",
    Qt.Key.Key_Return: "select",
    Qt.Key.Key_Enter: "select",
}
CODEC_FAMILY_NAMES = {"dolby": "Dolby", "dts": "DTS"}
VOLUME_MAX = 200
CROSSFADES = (0, 2, 4, 6, 8, 12)
SLEEP = {
    N_("No"): 0,
    N_("Al acabar la pista"): -1,
    N_("15 minutos"): 15,
    N_("30 minutos"): 30,
    N_("1 hora"): 60,
    N_("2 horas"): 120,
}


def _keys(options: dict) -> dict:
    """Las opciones de un menú, con su texto traducido."""
    return {tr(text): value for text, value in options.items()}


def forget_thumbnails(path: str) -> None:
    """Borra las miniaturas que el sistema guardó de un archivo que pasó a ser privado."""
    cache = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericCacheLocation)
    address = QUrl.fromLocalFile(path).toString(QUrl.ComponentFormattingOption.FullyEncoded)
    name = hashlib.md5(address.encode(), usedforsecurity=False).hexdigest()
    for thumbnail in Path(cache, "thumbnails").glob(f"*/{name}.png"):
        with contextlib.suppress(OSError):
            thumbnail.unlink()


def memory_in_use() -> int:
    """Memoria RAM que ocupa Plaython, en MB, como la cuentan htop y ps; 0 si no se puede saber."""
    try:
        status = Path("/proc/self/status").read_text()
        return round(int(status.split("VmRSS:")[1].split()[0]) / 1024)
    except (OSError, IndexError, ValueError):
        return 0


class ScanThread(QThread):
    progress = Signal(int, int)
    done = Signal(int)

    def __init__(self, filename: str, parent=None):
        super().__init__(parent)
        self._filename = filename

    def run(self) -> None:
        library = Library(self._filename)  # SQLite pide una conexión por hilo
        try:
            self.done.emit(library.scan(self.progress.emit, self.isInterruptionRequested))
        finally:
            library.close()


class CoverThread(QThread):
    """Busca en internet la carátula de una pista sin congelar la ventana."""

    found = Signal(str)

    def __init__(self, folder: str, track: dict, parent=None):
        super().__init__(parent)
        self._folder = folder
        self.track = track

    def run(self) -> None:
        if covers.fetch(self._folder, self.track):
            self.found.emit(self.track["path"])


class LyricsThread(QThread):
    """Busca en internet la letra de una canción sin congelar la ventana."""

    found = Signal(str)
    missing = Signal(str, str)  # la pista y el motivo

    def __init__(self, folder: str, track: dict, parent=None):
        super().__init__(parent)
        self._folder = folder
        self.track = track

    def run(self) -> None:
        found = lyrics.fetch(self._folder, self.track)
        if found:
            self.found.emit(self.track["path"])
        elif found is None:
            self.missing.emit(self.track["path"], tr("No se pudo buscar la letra. Revisa la conexión a internet"))
        else:
            self.missing.emit(self.track["path"], tr("No hay letra de esta canción en internet"))


class DiscThread(QThread):
    """Lee los títulos de un disco: uno de verdad puede tardar varios segundos."""

    read = Signal(str, object)

    def __init__(self, device: str, parent=None):
        super().__init__(parent)
        self._device = device

    def run(self) -> None:
        self.read.emit(self._device, discs.read(self._device))


class UpdateThread(QThread):
    """Pregunta por la última versión publicada sin congelar la ventana."""

    checked = Signal(str)  # vacío si no se pudo saber

    def run(self) -> None:
        try:
            self.checked.emit(updates.latest())
        except (OSError, ValueError):
            self.checked.emit("")


class MainWindow(QMainWindow):
    def __init__(self, library: Library, settings: QSettings, **engine_options):
        super().__init__()
        self.library = library
        self.settings = settings
        self.engine = Engine(self, **engine_options)
        self.player = Player(self.engine, library, self)
        self.view: tuple[str, object] = ("songs", None)
        self._scan: ScanThread | None = None
        self._cover_thread: CoverThread | None = None
        self._cover_wanted: dict | None = None
        self._update_thread: UpdateThread | None = None
        self.online_covers = settings.value("online_covers", True, type=bool)
        cache = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
        self.cover_folder = os.path.join(cache, "caratulas")
        covers.forget_old(os.path.join(cache, "covers"))
        self.online_lyrics = settings.value("online_lyrics", False, type=bool)
        self.lyrics_folder = os.path.join(cache, "letras")
        self.radio_folder = os.path.join(cache, "radios")
        self._lyrics_thread: LyricsThread | None = None
        self._lyrics_wanted: dict | None = None
        # Junto a la biblioteca: es un dato de la persona, no algo que se pueda volver a bajar
        self.vault = Vault(os.path.join(os.path.dirname(library.filename), "privado"))
        self._vault_thread: VaultThread | None = None
        self.engine.serve(SCHEME, self._open_private)
        self._disc_thread: DiscThread | None = None
        self._disc: tuple[str, str, list[dict]] | None = None  # tipo, lectora y títulos del último abierto
        self._cast: CastDialog | None = None
        self._subtitle_search: SubtitleSearchDialog | None = None
        self._subtitle_look: SubtitleStyleDialog | None = None
        self._subtitle_style = read_style(settings.value("subtitle_style", ""))
        self.engine.set_subtitle_style(mpv_style(self._subtitle_style, self.engine.ass_override))
        self._scan_again = False
        self._equalizer: EqualizerDialog | None = None
        self._covers: dict[str, QIcon] = {}
        self._pending_covers: list[tuple[QListWidgetItem, dict]] = []
        self._muted = False
        self._mini = False
        self._floating = False
        self._normal_geometry = None
        self._drag_origin: float | None = None  # segundo en el que se empezó a arrastrar el vídeo
        self._drag_target = 0.0
        self._drag_clock = QElapsedTimer()
        self.previews = Previews(self)
        self._remaining = settings.value("remaining", "")  # qué tiempo muestra lo que falta: elapsed, total o ninguno
        self._eq = equalizer.read(settings.value("equalizer", ""))

        self.setWindowTitle("Plaython")
        self.setAcceptDrops(True)
        self.resize(1180, 740)
        saved_theme = settings.value("theme", "Noche")
        self._theme = saved_theme if saved_theme in THEMES else "Noche"
        saved_accent = settings.value("accent", "")
        self._accent = saved_accent if saved_accent in ACCENTS else ""
        QApplication.instance().setStyleSheet(stylesheet(self._theme, self._accent))
        self._adjust: AdjustDialog | None = None
        self._sleep_timer = QTimer(self, singleShot=True)
        self._sleep_timer.timeout.connect(self.player.pause)
        self._build_ui()
        self.kids = KidsLock(self)
        self._build_menus()
        self._connect()
        self._mark_visualization()
        self._restore()
        self.desktop = Desktop(self)
        QApplication.instance().installEventFilter(self)

    # Construcción

    def _build_ui(self) -> None:
        self.sidebar = QTreeWidget()
        self.sidebar.setHeaderHidden(True)
        self.sidebar.setIndentation(12)
        self.sidebar.setMinimumWidth(150)
        self.sidebar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._fill_sidebar()

        self.back = tool_button("back", tr("Volver"))
        self.heading = QLabel()
        self.heading.setStyleSheet("font-size: 16pt; font-weight: 600;")
        self.count = QLabel()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Buscar (Ctrl+F)"))
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(280)
        header = QHBoxLayout()
        header.setContentsMargins(12, 10, 12, 6)
        header.addWidget(self.back)
        header.addWidget(self.heading)
        header.addWidget(self.count)
        header.addStretch()
        header.addWidget(self.search, 1)

        self.model = TrackModel(self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        columns = self.table.horizontalHeader()
        columns.setHighlightSections(False)
        columns.setSectionsClickable(True)
        columns.setSortIndicatorShown(True)
        columns.setSortIndicatorClearable(True)
        columns.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        for column, width in enumerate((34, 260, 170, 170, 110, 60, 80, 60)):
            self.table.setColumnWidth(column, width)
        for column in (1, 2, 3):
            columns.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

        self.groups = QListWidget()
        self.groups.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.groups.setMovement(QListWidget.Movement.Static)

        welcome = QWidget()
        self.empty_label = QLabel()
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_button = QPushButton(tr("Añadir una carpeta…"))
        column = QVBoxLayout(welcome)
        column.addStretch()
        column.addWidget(self.empty_label)
        column.addWidget(self.empty_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        column.addStretch()

        self.folder_list = QListWidget()  # las subcarpetas, encima de las pistas
        self.folder_list.setIconSize(QSize(22, 22))
        self.folder_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.folder_list.hide()
        self.table_page = QWidget()
        column = QVBoxLayout(self.table_page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.folder_list)
        column.addWidget(self.table, 1)

        self.lists = QStackedWidget()
        self.radio = RadioPage(self.settings, self.radio_folder)
        for page in (self.table_page, self.groups, welcome, self.radio):
            self.lists.addWidget(page)
        self.browser = QWidget()
        layout = QVBoxLayout(self.browser)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(header)
        layout.addWidget(self.lists)

        self.videos = [VideoWidget(deck.mpv) for deck in self.engine.decks]
        self.visual = VideoWidget(self.engine.visualizer.mpv)
        self.cover = CoverWidget()
        self.cover.show_track(None, None)
        self.now_playing = QStackedWidget()
        self.now_playing.addWidget(self._build_music_page())
        for video in self.videos:
            self.now_playing.addWidget(video)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.browser)
        self.pages.addWidget(self.now_playing)

        self.queue_list = QListWidget()
        self.queue_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.queue_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.queue_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.queue_panel = QWidget()
        self.queue_panel.setMinimumWidth(170)
        self.queue_label = QLabel()
        layout = QVBoxLayout(self.queue_panel)
        layout.setContentsMargins(8, 12, 0, 0)
        layout.addWidget(self.queue_label)
        layout.addWidget(self.queue_list)

        # La versión, abajo a la izquierda, debajo de la biblioteca
        self.version_label = QLabel(f"Plaython {__version__}")
        self.version_label.setObjectName("version")
        self.version_label.setToolTip(tr("Versión de Plaython"))
        self.version_label.setOpenExternalLinks(True)
        # La memoria, abajo a la derecha
        self.memory_label = QLabel()
        self.memory_label.setObjectName("memory")
        self.memory_label.setToolTip(tr("Memoria RAM que usa Plaython"))
        self.private_label = QLabel(tr("Sesión privada"), objectName="private")
        self.private_label.setToolTip(tr("No se anota nada de lo que ves o escuchas"))
        self.private_label.hide()
        self.statusBar().addPermanentWidget(self.private_label)
        self.statusBar().addPermanentWidget(self.memory_label)
        left = QWidget()
        side = QVBoxLayout(left)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(0)
        side.addWidget(self.sidebar, 1)
        side.addWidget(self.version_label)

        self.splitter = QSplitter()
        for widget in (left, self.pages, self.queue_panel):
            self.splitter.addWidget(widget)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([200, 740, 240])

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.splitter, 1)
        layout.addWidget(self._build_transport())
        self.setCentralWidget(central)
        self.preview = PreviewBox(self)

    def _build_music_page(self) -> QWidget:
        """La carátula y, si está encendida, la visualización debajo con sus controles."""
        self.visual_name = QLabel()
        self.visual_name.setMinimumWidth(130)
        self.visual_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.visual_previous = tool_button("back", tr("Visualización anterior"), 14)
        self.visual_next = tool_button("forward", tr("Visualización siguiente (Ctrl+K)"), 14)
        self.visual_expand = tool_button("expand", tr("Ampliar la visualización"), 14)
        bar = QHBoxLayout()
        bar.setContentsMargins(8, 2, 8, 2)
        bar.addStretch()
        for widget in (self.visual_previous, self.visual_name, self.visual_next, self.visual_expand):
            bar.addWidget(widget)
        bar.addStretch()
        self.visual_panel = QWidget()
        layout = QVBoxLayout(self.visual_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.visual, 1)
        layout.addLayout(bar)
        self.visual_panel.hide()
        self.music_page = QWidget()
        layout = QVBoxLayout(self.music_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.lyrics = LyricsView()
        self.lyrics.hide()
        self.lyrics.line_chosen.connect(lambda start: self.engine.seek(start, exact=True))
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(self.cover, 1)
        row.addWidget(self.lyrics, 1)
        layout.addLayout(row, 2)
        layout.addWidget(self.visual_panel, 1)
        return self.music_page

    @property
    def video(self) -> VideoWidget:
        """La superficie del plato que suena."""
        return self.videos[self.engine.active]

    def _build_transport(self) -> QWidget:
        self.transport = QWidget()
        # Al tocar un tiempo, cambia por lo que falta
        self.elapsed = ClickLabel(tr("Tiempo transcurrido: toca para ver lo que falta"))
        self.total = ClickLabel(tr("Duración: toca para ver lo que falta"))
        self.seek = ClickSlider()
        self.seek.setRange(0, 0)
        self.seek.setAccessibleName(tr("Posición"))
        progress = QHBoxLayout()
        progress.addWidget(self.elapsed)
        progress.addWidget(self.seek, 1)
        progress.addWidget(self.total)

        self.thumb = ClickLabel(tr("Ver la canción en primer plano (Ctrl+2)"))
        self.thumb.setFixedSize(48, 48)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info = QLabel()
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setMinimumWidth(60)
        # Sin esto, en un vídeo sin sonido la carátula y el título quedaban en el medio
        self.info.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.sound_label = QLabel(objectName="sound")
        self.sound_label.setToolTip(tr("Canales de sonido que trae la pista"))
        self.sound_label.hide()
        self.quality_label = QLabel(objectName="quality")
        self.quality_label.setMinimumWidth(1)  # en una ventana estrecha se recorta en vez de empujar
        self.quality_label.hide()
        self._file_quality = (0, 0)

        self.shuffle_button = tool_button("shuffle", tr("Aleatorio"))
        self.previous_button = tool_button("previous", tr("Anterior"), 24)
        self.play_button = tool_button("play", tr("Reproducir"), 34)
        self.stop_button = tool_button("stop", tr("Detener"))
        self.next_button = tool_button("next", tr("Siguiente"), 24)
        self.repeat_button = tool_button("repeat", tr("Repetir: no"))
        self.mute_button = tool_button("volume", tr("Silenciar"))
        self.volume = ClickSlider(tip=lambda value: f"{value} %", snap=100)
        self.volume.setRange(0, VOLUME_MAX)
        self.volume.setMinimumWidth(64)  # cede sitio para que la ventana quepa en media pantalla
        self.volume.setMaximumWidth(130)
        self.volume.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.volume.setAccessibleName(tr("Volumen"))
        self.equalizer_button = sound_button("EQ", tr("Ecualizador (Ctrl+E)"))
        self.surround_button = sound_button("Surround", tr("Sonido envolvente"))
        self.codec_buttons = {family: sound_button(name, name) for family, name in CODEC_FAMILY_NAMES.items()}
        self.visualization_button = tool_button("visualization", tr("Mostrar la visualización"))
        self.queue_button = tool_button("queue", tr("Mostrar la cola"))
        self.float_button = tool_button("float", tr("Ventana flotante (Ctrl+4)"))
        self.mini_button = tool_button("mini", tr("Modo compacto"))
        self.fullscreen_button = tool_button("fullscreen", tr("Pantalla completa"))

        left, right = QWidget(), QWidget()
        side = QHBoxLayout(left)
        side.setContentsMargins(0, 0, 0, 0)
        side.addWidget(self.thumb)
        quality = QHBoxLayout()
        quality.setSpacing(6)
        quality.addWidget(self.sound_label)
        quality.addWidget(self.quality_label, 1)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addStretch()
        texts.addWidget(self.info)
        texts.addLayout(quality)
        texts.addStretch()
        side.addLayout(texts, 1)
        side = QHBoxLayout(right)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(3)  # son muchos botones: con letras anchas no cabían en media pantalla
        side.addStretch()
        for widget in (
            self.mute_button,
            self.volume,
            self.equalizer_button,
            self.surround_button,
            *self.codec_buttons.values(),
            self.visualization_button,
            self.queue_button,
            self.float_button,
            self.mini_button,
            self.fullscreen_button,
        ):
            side.addWidget(widget, 1 if widget is self.volume else 0)
        self._controls, self._track_info = right, left
        self._control_row = row = QHBoxLayout()
        row.addWidget(left, 1)
        for widget in (
            self.shuffle_button,
            self.previous_button,
            self.play_button,
            self.next_button,
            self.stop_button,
            self.repeat_button,
        ):
            row.addWidget(widget)
        row.addWidget(right, 1)
        layout = QVBoxLayout(self.transport)
        layout.setContentsMargins(12, 6, 12, 8)
        layout.addLayout(progress)
        layout.addLayout(row)
        return self.transport

    def _action(self, menu: QMenu, text: str, slot, shortcut: str = "", checkable: bool = False) -> QAction:
        action = QAction(text, self)
        action.setCheckable(checkable)
        if shortcut:
            action.setShortcuts([QKeySequence(key) for key in shortcut.split("; ")])
        if checkable:
            action.toggled.connect(slot)
        else:
            action.triggered.connect(lambda: slot())
        menu.addAction(action)
        # También en la ventana: los atajos deben valer con el menú oculto.
        self.addAction(action)
        return action

    def _choices(self, menu: QMenu, options: dict, current, slot) -> dict:
        group = QActionGroup(self)
        actions = {}
        for text, value in options.items():
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(value == current)
            action.triggered.connect(lambda _=False, v=value: slot(v))
            group.addAction(action)
            actions[value] = action
        return actions

    def _build_menus(self) -> None:
        bar = self.menuBar()
        menu = bar.addMenu(tr("&Archivo"))
        self._action(menu, tr("Abrir archivos…"), self.open_files, "Ctrl+O")
        self._action(menu, tr("Abrir carpeta…"), self.open_folder, "Ctrl+Shift+O")
        self._action(menu, tr("Abrir URL…"), self.open_url, "Ctrl+U")
        self.disc_menu = menu.addMenu(tr("Abrir disco"))
        self.disc_menu.aboutToShow.connect(self._fill_discs)
        menu.addSeparator()
        submenu = menu.addMenu(tr("Privado"))
        self._action(submenu, tr("Ver lo privado"), lambda: self.show_view("private"))
        self._action(submenu, tr("Guardar archivos en privado…"), self.choose_private)
        self.close_vault_action = self._action(submenu, tr("Cerrar lo privado"), self.close_vault)
        self.password_action = self._action(submenu, tr("Cambiar la contraseña…"), self.change_password)
        submenu.addSeparator()
        self.private_action = self._action(
            submenu, tr("Sesión privada (no anota nada)"), self.set_private_session, checkable=True
        )
        submenu.aboutToShow.connect(self._mark_vault)
        menu.addSeparator()
        self._action(menu, tr("Carpetas de la biblioteca…"), self.edit_folders)
        self._action(menu, tr("Actualizar biblioteca"), self.start_scan, "F5")
        menu.addSeparator()
        self._action(menu, tr("Nueva lista…"), self.new_playlist, "Ctrl+N")
        self._action(menu, tr("Importar lista M3U…"), self.import_playlist)
        self._action(menu, tr("Guardar la cola como lista…"), self.save_queue, "Ctrl+S")
        menu.addSeparator()
        self._action(menu, tr("Salir"), self.close, "Ctrl+Q")

        menu = bar.addMenu(tr("&Reproducción"))
        self._action(menu, tr("Reproducir / Pausa"), self.player.toggle, "Space; X")
        self._action(menu, tr("Detener"), self.player.stop, "V")
        self._action(menu, tr("Pausar"), self.player.pause, "C")
        self._action(menu, tr("Anterior"), self.player.previous, "Z; Ctrl+Left")
        self._action(menu, tr("Siguiente"), self.player.next, "B; Ctrl+Right")
        self._action(menu, tr("Retroceder 10 s"), lambda: self.skip(-10), "Shift+Left")
        self._action(menu, tr("Avanzar 10 s"), lambda: self.skip(10), "Shift+Right")
        menu.addSeparator()
        self._action(menu, tr("Subir volumen"), lambda: self.set_volume(self.volume.value() + 5), "Ctrl+Up")
        self._action(menu, tr("Bajar volumen"), lambda: self.set_volume(self.volume.value() - 5), "Ctrl+Down")
        self._action(menu, tr("Silenciar"), self.toggle_mute, "Ctrl+M")
        menu.addSeparator()
        speeds = {f"{speed:g}×": speed for speed in SPEEDS}
        self._choices(menu.addMenu(tr("Velocidad")), speeds, 1.0, self.engine.set_speed)
        saved = int(self.settings.value("crossfade", 0))
        self.player.crossfade = saved if saved in CROSSFADES else 0
        fades = {tr("{seconds} segundos").format(seconds=s) if s else tr("No (sin pausas)"): s for s in CROSSFADES}
        self._choices(menu.addMenu(tr("Fundido entre canciones")), fades, self.player.crossfade, self.set_crossfade)
        self._action(menu, tr("Repetir tramo A-B"), self.cycle_ab_loop, "Ctrl+R")
        self._action(menu, tr("Enviar a la tele…"), self.cast_to_tv, "Ctrl+T")
        self.sleep_actions = self._choices(menu.addMenu(tr("Apagado automático")), _keys(SLEEP), 0, self.set_sleep)

        menu = bar.addMenu(tr("&Sonido"))
        self._action(menu, tr("Ecualizador…"), self.show_equalizer, "Ctrl+E")
        self.device_menu = menu.addMenu(tr("Salida de sonido"))
        self.device_menu.aboutToShow.connect(self._fill_devices)
        self.engine.set_device(self.settings.value("audio_device", "auto"))
        saved = self.settings.value("leveling", "")
        saved = saved if saved in LEVELING.values() else ""
        self.player.set_leveling(saved)
        self._choices(menu.addMenu(tr("Volumen parejo entre canciones")), _keys(LEVELING), saved, self.set_leveling)
        saved = self.settings.value("surround", "")
        saved = saved if saved in SURROUND else ""
        self.engine.set_surround(saved)
        submenu = menu.addMenu(tr("Sonido envolvente"))
        self._choices(submenu, _keys(SURROUND_NAMES), saved, self.set_surround)
        self.surround_button.setMenu(submenu)  # el botón abre el mismo menú
        self._surround = saved
        both = self.settings.value("passthrough", "")  # hasta la 0.7 había un solo ajuste para los dos
        self._passthrough = {}
        self._codec_notes = {}
        for family, name in CODEC_FAMILY_NAMES.items():
            saved = self.settings.value(f"passthrough_{family}", both)
            self._passthrough[family] = saved = saved if saved in PASSTHROUGH else ""
            self.engine.set_passthrough(family, saved)
            submenu = menu.addMenu(name)
            self._codec_notes[family] = note = submenu.addAction("")
            note.setEnabled(False)
            submenu.addSeparator()
            options = PASSTHROUGH_NAMES | ATMOS_NAMES if family == "dolby" else PASSTHROUGH_NAMES
            choose = partial(self.set_passthrough, family)
            self._choices(submenu, {tr(text): mode for mode, text in options.items()}, saved, choose)
            self.codec_buttons[family].setMenu(submenu)
        self._mark_sound()

        menu = bar.addMenu(tr("&Vídeo"))
        self.audio_menu = menu.addMenu(tr("Pista de audio"))
        self.subtitle_menu = menu.addMenu(tr("Subtítulos"))
        self._choices(menu.addMenu(tr("Proporción")), _keys(ASPECTS), "-1", self.engine.set_aspect)
        turns = {tr("Normal"): 0, "90°": 90, "180°": 180, "270°": 270}
        self._choices(menu.addMenu(tr("Girar")), turns, 0, lambda v: self.engine.set_option("video-rotate", v))
        self.chapter_menu = menu.addMenu(tr("Capítulos"))
        self.chapter_menu.aboutToShow.connect(self._fill_chapters)
        menu.addSeparator()
        self._action(menu, tr("Aspecto de los subtítulos…"), self.show_subtitle_style)
        self._action(menu, tr("Imagen y sincronía…"), self.show_adjust, "Ctrl+I")
        self._action(
            menu, tr("Desentrelazar"), lambda on: self.engine.set_option("deinterlace", on), "D", checkable=True
        )
        self.resume_action = self._action(
            menu, tr("Seguir cada vídeo donde lo dejaste"), self.set_resume, checkable=True
        )
        self.resume_action.setChecked(self.settings.value("resume", True, type=bool))
        self.player.resume = self.resume_action.isChecked()
        self._action(menu, tr("Fotograma anterior"), lambda: self.engine.frame_step(True), ",")
        self._action(menu, tr("Fotograma siguiente"), self.engine.frame_step, ".")
        self._action(menu, tr("Capturar imagen"), self.take_screenshot, "Ctrl+P")
        menu.addSeparator()
        self.titles_action = self._action(menu, tr("Menú del disco"), self.show_disc_menu)
        menu.aboutToShow.connect(lambda: self.titles_action.setEnabled(self._disc is not None))
        self._action(menu, tr("Bloqueo para niños…"), self.lock_for_kids, "Ctrl+Shift+L")
        self.audio_menu.aboutToShow.connect(lambda: self._fill_streams("audio"))
        self.subtitle_menu.aboutToShow.connect(lambda: self._fill_streams("sub"))

        menu = bar.addMenu(tr("Ve&r"))
        self._action(menu, tr("Biblioteca"), self.show_library, "Ctrl+1")
        self._action(menu, tr("Reproducción en curso"), self.show_now_playing, "Ctrl+2")
        self._action(menu, tr("Buscar"), self.focus_search, "Ctrl+F")
        names = {tr("Ninguna (carátula)"): "", **{tr(name): name for name in VISUALIZATIONS}}
        saved = self.settings.value("visualization", "")
        self.player.visualization = saved if saved in VISUALIZATIONS else ""
        last = self.player.visualization or self.settings.value("last_visualization", "")
        self._last_visualization = last if last in VISUALIZATIONS else next(iter(VISUALIZATIONS))
        submenu = menu.addMenu(tr("Visualización"))
        self.visualization_actions = self._choices(submenu, names, self.player.visualization, self.set_visualization)
        submenu.addSeparator()
        self._action(submenu, tr("Siguiente visualización"), self.next_visualization, "Ctrl+K")
        submenu = menu.addMenu(tr("Tema"))
        self.theme_actions = self._choices(submenu, {tr(name): name for name in THEMES}, self._theme, self.set_theme)
        submenu.insertSeparator(self.theme_actions[LIGHT_THEMES[0]])
        names = {tr("El del tema"): "", **{tr(name): name for name in ACCENTS}}
        self.accent_actions = self._choices(menu.addMenu(tr("Color")), names, self._accent, self.set_accent)
        for name, shades in ACCENTS.items():
            self.accent_actions[name].setIcon(color_icon(shades[0]))
        names = {tr("El del sistema"): "", **{name: code for code, name in i18n.available().items()}}
        saved = self.settings.value("language", "")
        saved = saved if saved in names.values() else ""
        self.language_actions = self._choices(menu.addMenu(tr("Idioma")), names, saved, self.set_language)
        self._action(menu, tr("Información del archivo"), self.show_details, "Ctrl+J")
        self.online_action = self._action(
            menu, tr("Buscar carátulas en internet"), self.set_online_covers, checkable=True
        )
        self.online_action.setChecked(self.online_covers)
        self.lyrics_action = self._action(menu, tr("Letra de la canción"), self.set_lyrics, "Ctrl+5", checkable=True)
        self.lyrics_action.setChecked(self.settings.value("lyrics", True, type=bool))
        self.online_lyrics_action = self._action(
            menu, tr("Buscar letras en internet"), self.set_online_lyrics, checkable=True
        )
        self.online_lyrics_action.setChecked(self.online_lyrics)
        menu.addSeparator()
        self.queue_action = self._action(menu, tr("Cola"), self.queue_panel.setVisible, "Ctrl+L", checkable=True)
        self.queue_action.setChecked(True)
        self._action(menu, tr("Modo compacto"), self.toggle_mini, "Ctrl+3")
        self._action(menu, tr("Ventana flotante"), self.toggle_floating, "Ctrl+4")
        self._action(menu, tr("Pantalla completa"), self.toggle_fullscreen, "F11; F")
        leave = QAction(self)
        leave.setShortcut(QKeySequence("Esc"))
        leave.triggered.connect(self._on_escape)
        self.addAction(leave)

        menu = bar.addMenu(tr("A&yuda"))
        if integration.available():
            self._action(menu, tr("Instalar como aplicación"), self.install_app)
            self._action(menu, tr("Quitar del sistema"), self.uninstall_app)
            menu.addSeparator()
        self.notices_action = None
        if updates.channel() != "apt":  # con apt avisa y actualiza el propio sistema
            self._action(menu, tr("Buscar actualizaciones"), lambda: self.check_updates(asked=True))
            self.notices_action = self._action(
                menu, tr("Avisar de versiones nuevas"), self.set_update_notices, checkable=True
            )
            self.notices_action.setChecked(self.settings.value("update_notices", True, type=bool))
            menu.addSeparator()
        self._action(menu, tr("Privacidad"), self.privacy)
        self._action(menu, tr("Acerca de Plaython"), self.about)

    def _connect(self) -> None:
        self.sidebar.currentItemChanged.connect(self._on_sidebar)
        self.sidebar.itemClicked.connect(lambda item, _: self._on_sidebar(item))
        self.sidebar.customContextMenuRequested.connect(self._sidebar_menu)
        self.back.clicked.connect(self._go_back)
        self.folder_list.itemActivated.connect(lambda item: self.show_view("folders", item.data(ROLE)))
        self.folder_list.customContextMenuRequested.connect(self._folder_menu)
        self.search.textChanged.connect(self._on_search)
        self.table.doubleClicked.connect(lambda index: self._play_row(index.row()))
        self.table.activated.connect(self._on_activated)
        self.table.clicked.connect(self._on_cell_clicked)
        self.table.customContextMenuRequested.connect(self._track_menu)
        self.table.horizontalHeader().sortIndicatorChanged.connect(self.model.sort)
        self.groups.itemActivated.connect(self._open_group)
        self.radio.chosen.connect(self._play_station)
        self.radio.count_changed.connect(self._on_stations)
        self.engine.announced.connect(self._on_announced)
        self.empty_button.clicked.connect(self._on_empty_button)
        self.queue_list.itemDoubleClicked.connect(lambda item: self.player.jump(self.queue_list.row(item)))
        self.queue_list.customContextMenuRequested.connect(self._queue_menu)
        self.queue_list.model().rowsMoved.connect(self._on_queue_moved)
        for video in (*self.videos, self.visual):
            video.double_clicked.connect(self._on_double_click)
        for video in self.videos:
            video.wheel_turned.connect(lambda steps: self.set_volume(self.volume.value() + 5 * steps))
            video.dragged.connect(self._on_video_drag)
            video.drag_ended.connect(self._on_video_drag_end)
            video.moved.connect(lambda x, y: self._on_disc_pointer("mouse-move", x, y))
            video.clicked.connect(lambda x, y: self._on_disc_pointer("mouse-click", x, y))
        self.cover.double_clicked.connect(self._on_double_click)

        self.play_button.clicked.connect(self.player.toggle)
        self.stop_button.clicked.connect(self.player.stop)
        self.previous_button.clicked.connect(self.player.previous)
        self.next_button.clicked.connect(self.player.next)
        self.shuffle_button.clicked.connect(lambda: self.set_shuffle(not self.player.queue.shuffle))
        self.repeat_button.clicked.connect(self._cycle_repeat)
        self.mute_button.clicked.connect(self.toggle_mute)
        self.volume.valueChanged.connect(self._on_volume)
        self.equalizer_button.clicked.connect(self.show_equalizer)
        self.visualization_button.clicked.connect(self.toggle_visualization)
        self.visual_previous.clicked.connect(lambda: self.next_visualization(-1))
        self.visual_next.clicked.connect(lambda: self.next_visualization())
        self.visual_expand.clicked.connect(lambda: self._expand_visual(self.cover.isVisible()))
        self.thumb.clicked.connect(self.show_cover)
        self.queue_button.clicked.connect(self.queue_action.toggle)
        self.float_button.clicked.connect(self.toggle_floating)
        self.mini_button.clicked.connect(self.toggle_mini)
        self.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        self.seek.sliderReleased.connect(lambda: self.engine.seek(self.seek.value() / 1000))
        self.seek.sliderMoved.connect(lambda v: self._show_time(v / 1000))
        self.seek.hovered.connect(self._show_preview)
        self.seek.unhovered.connect(self._hide_preview)
        self.previews.ready.connect(self._on_preview)
        self.elapsed.clicked.connect(lambda: self._toggle_remaining("elapsed"))
        self.total.clicked.connect(lambda: self._toggle_remaining("total"))

        self.engine.position_changed.connect(self._on_position)
        self.engine.duration_changed.connect(self._on_duration)
        self.engine.loaded.connect(self._on_loaded)
        self.engine.tracks_changed.connect(self._show_sound_format)
        self.player.track_changed.connect(self._on_track)
        self.player.state_changed.connect(self._on_state)
        self.player.queue_changed.connect(self._fill_queue)
        self.player.resumed.connect(lambda text: self._notice(text, 5000))
        self.player.slept.connect(lambda: self.sleep_actions[0].setChecked(True))
        self._sleep_timer.timeout.connect(lambda: self.sleep_actions[0].setChecked(True))
        self.player.message.connect(lambda text: self.statusBar().showMessage(text, 6000))

        self._hide_timer = QTimer(self, singleShot=True, interval=2500)
        self._hide_timer.timeout.connect(self._hide_controls)
        self._memory_timer = QTimer(self, interval=2000)
        self._memory_timer.timeout.connect(self._show_memory)
        self._memory_timer.start()
        self._show_memory()
        self._cover_timer = QTimer(self, interval=0)
        self._cover_timer.timeout.connect(self._load_next_cover)

    # Barra lateral y vistas

    def _fill_sidebar(self) -> None:
        self.sidebar.blockSignals(True)
        self.sidebar.clear()

        def section(name: str) -> QTreeWidgetItem:
            item = QTreeWidgetItem(self.sidebar, [name])
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item.setForeground(0, QColor(theme["muted"]))
            item.setExpanded(True)
            return item

        now = QTreeWidgetItem(self.sidebar, [tr("Reproducción en curso")])
        now.setData(0, ROLE, ("now", None))
        library = section(tr("BIBLIOTECA"))
        playlists = section(tr("LISTAS"))
        entries = [(library, tr(name), (key, None)) for key, name in VIEW_NAMES.items()]
        entries += [(playlists, p["name"], ("playlist", p["id"])) for p in self.library.playlists()]
        for parent, name, key in entries:
            item = QTreeWidgetItem(parent, [name])
            item.setData(0, ROLE, key)
        self.sidebar.blockSignals(False)
        self._mark_sidebar()

    def _mark_sidebar(self) -> None:
        """Marca la vista abierta, se haya llegado como se haya llegado."""
        name, value = getattr(self, "view", ("", None))
        wanted = (name, value if name == "playlist" else None)
        found = QTreeWidgetItemIterator(self.sidebar)
        while item := found.value():
            if (key := item.data(0, ROLE)) and tuple(key) == wanted:
                self.sidebar.blockSignals(True)
                self.sidebar.setCurrentItem(item)
                self.sidebar.blockSignals(False)
                return
            found += 1

    def _on_sidebar(self, item, _previous=None) -> None:
        key = item.data(0, ROLE) if item else None
        if not key:
            return
        if key[0] == "now":
            self.show_now_playing()
        else:
            self.show_view(*key)

    def show_view(self, name: str, value=None) -> None:
        """Muestra una vista. En artist, album y genre, value es el grupo abierto."""
        if (name, value) != self.view:
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
            self.model.set_query("")
            self.table.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        if name == "folders" and value is None and len(tops := self.library.top_folders()) == 1:
            value = tops[0]["path"]  # con una sola carpeta, directo a lo que hay dentro
        self.view = (name, value)
        self._mark_sidebar()
        self.pages.setCurrentWidget(self.browser)
        self.folder_list.setVisible(name == "folders")
        self.table.show()
        self._pending_covers = []
        grouped = name in ("artist", "album", "genre")
        self.back.setVisible(grouped and value is not None or name == "folders" and self._parent_folder() != value)
        if grouped and value is None:
            self.heading.setText(tr(VIEW_NAMES[name]))
            self._fill_groups()
            return
        if grouped:
            tracks, title = self.library.group_tracks(name, value), value or tr(UNKNOWN)
        elif name == "folders":
            self.heading.setText(os.path.basename(value) or value if value else tr(VIEW_NAMES[name]))
            self._fill_folder()
            return
        elif name == "radio":
            self.heading.setText(tr(VIEW_NAMES[name]))
            self.model.set_tracks([])
            self.lists.setCurrentWidget(self.radio)
            self.radio.set_query(self.search.text())
            self.radio.open()
            return
        elif name == "private":
            tracks, title = self.vault.items(), tr(VIEW_NAMES[name])
        elif name == "playlist":
            tracks = self.library.playlist_tracks(value)
            title = next((p["name"] for p in self.library.playlists() if p["id"] == value), "")
        else:
            tracks, title = self.library.view(name), tr(VIEW_NAMES[name])
        self.heading.setText(title)
        self.model.set_tracks(tracks)
        self._show_list(self.table, bool(tracks))
        self._update_count()

    def refresh_view(self) -> None:
        page = self.pages.currentWidget()
        scroll = self.table.verticalScrollBar().value()
        self.show_view(*self.view)
        self.table.verticalScrollBar().setValue(scroll)
        self.pages.setCurrentWidget(page)

    def _show_list(self, widget: QWidget, has_content: bool) -> None:
        if has_content:
            self.lists.setCurrentWidget(self.table_page if widget is self.table else widget)
            return
        self.empty_button.setText(tr("Añadir una carpeta…"))
        if self.view[0] == "private":
            self._show_private_door()
            return
        has_folders = bool(self.library.folders())
        texts = {
            "favorites": tr("Marca pistas con ♥ y aparecerán aquí."),
            "most_played": tr("Aquí verás lo que más escuchas."),
            "playlist": tr("Lista vacía. Añade pistas con el botón derecho."),
        }
        default = tr("No hay nada por aquí todavía.") if has_folders else tr("Añade tu carpeta de música o de vídeos.")
        self.empty_label.setText(texts.get(self.view[0], default))
        self.empty_button.setVisible(self.view[0] not in texts)
        self.lists.setCurrentIndex(2)

    def _on_stations(self, count: int) -> None:
        if self.view[0] == "radio":
            self.count.setText(tr("{count} emisoras").format(count=count) if count else "")

    def _play_station(self, station: dict) -> None:
        if not self.player.private_session:
            self.radio.saved.heard(station)
        self.player.play_tracks([radio.track(station)])

    def _on_announced(self, text: str) -> None:
        """La radio dice qué canción empieza."""
        track = self.player.current
        if not track or not track.get("live") or not self.player.active:
            return
        song = radio.song(text, track["title"])
        if song != track.get("song"):
            track["song"] = song
            self._show_info(track)
            self._show_lyrics()
            self.desktop.update()

    def _update_count(self) -> None:
        rows = self.model.rows
        total = format_time(sum(t["duration"] or 0 for t in rows))
        self.count.setText(tr("{count} pistas · {time}").format(count=len(rows), time=total) if rows else "")

    # Carpetas, como están en el disco

    def _parent_folder(self) -> str | None:
        """La carpeta de encima, o None si es la lista de todas. Sin salir de las de la biblioteca."""
        value = self.view[1]
        tops = [folder["path"] for folder in self.library.top_folders()]
        if value in tops:
            return value if len(tops) == 1 else None
        return os.path.dirname(value) if value else None

    def _go_back(self) -> None:
        self.show_view(self.view[0], self._parent_folder() if self.view[0] == "folders" else None)

    def _fill_folder(self) -> None:
        """Las subcarpetas arriba y las pistas abajo. Al buscar, se mira también lo de dentro."""
        folder, query = self.view[1], self.search.text()
        if folder is None:
            folders, tracks = self.library.top_folders(), []
            if query:
                tracks = [track for top in folders for track in self.library.folder_tracks(top["path"])]
        elif query:
            folders, tracks = [], self.library.folder_tracks(folder)
        else:
            folders, tracks = self.library.folder(folder)
        folders = [] if query else folders
        self.folder_list.clear()
        for entry in folders:
            item = QListWidgetItem(icon("folder"), f"{entry['name']}   ({entry['count']})", self.folder_list)
            item.setData(ROLE, entry["path"])
        self.model.set_tracks(tracks)
        self.model.set_query(query)
        self.folder_list.setVisible(bool(folders))
        self.table.setVisible(bool(tracks) or bool(query))
        rows = self.folder_list.sizeHintForRow(0) * len(folders) + 6
        self.folder_list.setMaximumHeight(min(rows, max(120, self.lists.height() // 2)) if tracks else 16777215)
        self._show_list(self.table, bool(folders or tracks or query))
        self._update_count()

    def _folder_menu(self, position) -> None:
        item = self.folder_list.itemAt(position)
        if not item:
            return
        tracks = self.library.folder_tracks(item.data(ROLE))
        menu = QMenu(self)
        menu.addAction(tr("Reproducir"), lambda: self.player.play_tracks(tracks))
        menu.addAction(tr("Reproducir a continuación"), lambda: self.player.enqueue(tracks, True))
        menu.addAction(tr("Añadir a la cola"), lambda: self.player.enqueue(tracks))
        self._playlist_submenu(menu, tracks)
        menu.exec(self.folder_list.viewport().mapToGlobal(position))

    # Lo privado

    def _on_empty_button(self) -> None:
        if self.view[0] != "private":
            self.add_library_folder()
        elif self.vault.is_open:
            self.choose_private()
        elif self.unlock_vault():
            self.show_view("private")

    def _show_private_door(self) -> None:
        if self.vault.is_open:
            text, button = tr("Todavía no guardaste nada en privado."), tr("Guardar archivos en privado…")
        elif self.vault.exists:
            text, button = tr("Lo privado está cerrado."), tr("Abrir con la contraseña…")
        else:
            text = tr("Guarda aquí, cifrados y con contraseña, los vídeos y canciones que nadie más deba ver.")
            button = tr("Crear la contraseña…")
        self.empty_label.setText(text)
        self.empty_button.setText(button)
        self.empty_button.show()
        self.lists.setCurrentIndex(2)

    def _mark_vault(self) -> None:
        self.close_vault_action.setEnabled(self.vault.is_open)
        self.password_action.setEnabled(self.vault.exists)

    def unlock_vault(self) -> bool:
        """Pide la contraseña, o la crea la primera vez. False si se canceló."""
        if self.vault.is_open:
            return True
        dialog = PasswordDialog(self.vault.open if self.vault.exists else None, self)
        if dialog.exec() != PasswordDialog.DialogCode.Accepted:
            return False
        if not self.vault.is_open:
            try:
                self.vault.create(dialog.new.text())
            except (OSError, VaultError) as error:
                QMessageBox.warning(self, tr("Privado"), str(error))
                return False
        return True

    def change_password(self) -> None:
        dialog = PasswordDialog(None, self, old=True)
        dialog._check = lambda old: self.vault.change_password(old, dialog.new.text())
        if dialog.exec() == PasswordDialog.DialogCode.Accepted:
            self.statusBar().showMessage(tr("La contraseña de lo privado cambió"), 6000)

    def close_vault(self) -> None:
        """Olvida la llave y saca de la cola lo privado."""
        queue = self.player.queue.items
        self.player.remove([index for index, track in enumerate(queue) if track.get("private")])
        self.vault.close()
        if self.view[0] == "private":
            self.show_view("private")

    def _open_private(self, address: str):
        """Lo llama mpv, desde su hilo, al abrir privado://…"""
        try:
            return self.vault.reader(address)
        except (OSError, VaultError) as error:
            raise ValueError(str(error)) from error  # así sabe mpv que no se pudo

    def choose_private(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(MEDIA_EXTS))
        files, _ = QFileDialog.getOpenFileNames(
            self, tr("Guardar en privado"), "", tr("Multimedia ({patterns})").format(patterns=patterns)
        )
        self.make_private(files)

    def make_private(self, paths: list[str]) -> None:
        """Cifra los archivos y, cuando la copia está comprobada, borra los originales."""
        paths = [path for path in paths if not is_url(path) and os.path.isfile(path)]
        if not paths or self._vault_thread or not self.unlock_vault():
            return
        question = tr(
            "Se guarda una copia cifrada de {count} archivos, se comprueba y después se borran los originales."
            "<br><br>Solo se podrán ver aquí, con la contraseña. ¿Seguir?"
        )
        if (
            QMessageBox.question(self, tr("Guardar en privado"), question.format(count=len(paths)))
            != QMessageBox.StandardButton.Yes
        ):
            return
        queue = self.player.queue.items
        self.player.remove([index for index, track in enumerate(queue) if track["path"] in paths])

        def work(path: str):
            return lambda progress, cancelled: path if self.vault.add(path, progress, cancelled) else None

        self._run_vault([(os.path.basename(path), work(path)) for path in paths], self._on_hidden)

    def _on_hidden(self, path: str | None) -> None:
        if not path:
            return
        try:
            os.remove(path)
        except OSError:
            self._vault_errors.append(
                tr("{name}: la copia privada está lista, pero no se pudo borrar el original").format(
                    name=os.path.basename(path)
                )
            )
            return
        self.library.forget(path)
        forget_thumbnails(path)

    def _take_out(self, tracks: list[dict]) -> None:
        """Devuelve los archivos a una carpeta normal y los quita de lo privado."""
        folder = QFileDialog.getExistingDirectory(self, tr("¿Dónde los dejo?"))
        if not folder or self._vault_thread:
            return
        self._stop_private(tracks)

        def work(address: str):
            def run(progress, cancelled):
                target = free_name(folder, self.vault.file_name(address))
                return address if self.vault.extract(address, target, progress, cancelled) else None

            return run

        jobs = [(track["title"], work(track["path"])) for track in tracks]
        self._run_vault(jobs, lambda address: self.vault.remove(address) if address else None)

    def _delete_private(self, tracks: list[dict]) -> None:
        question = tr("¿Borrar {count} archivos de lo privado? No van a la papelera: no se pueden recuperar.")
        answer = QMessageBox.question(self, tr("Borrar"), question.format(count=len(tracks)))
        if answer == QMessageBox.StandardButton.Yes:
            self._stop_private(tracks)
            for track in tracks:
                self.vault.remove(track["path"])
            self.refresh_view()

    def _stop_private(self, tracks: list[dict]) -> None:
        paths = {track["path"] for track in tracks}
        self.player.remove([i for i, track in enumerate(self.player.queue.items) if track["path"] in paths])

    def _run_vault(self, jobs: list, done) -> None:
        self._vault_errors: list[str] = []
        box = QProgressDialog(tr("Preparando…"), tr("Cancelar"), 0, 100, self)
        box.setWindowTitle(tr("Privado"))
        box.setWindowModality(Qt.WindowModality.WindowModal)
        box.setMinimumDuration(300)
        box.setAutoReset(False)
        thread = self._vault_thread = VaultThread(jobs, self)

        def on_progress(percent: int, name: str) -> None:
            box.setLabelText(name)
            box.setValue(percent)

        def on_finished() -> None:
            self._vault_thread = None
            box.canceled.disconnect()
            box.close()
            box.deleteLater()
            self.refresh_view()
            if self._vault_errors:
                QMessageBox.warning(self, tr("Privado"), "\n".join(self._vault_errors))

        thread.progress.connect(on_progress)
        thread.one_done.connect(done)
        thread.failed.connect(lambda text: self._vault_errors.append(text))
        thread.finished.connect(on_finished)
        box.canceled.connect(thread.requestInterruption)
        thread.start()

    def set_private_session(self, on: bool) -> None:
        """Ni historial, ni por dónde ibas, ni búsquedas en internet. Al terminar se vacía la cola."""
        if on:
            self.player.save_position()  # lo de antes de empezar sí cuenta
            self._session_before = self._session()
        elif self.player.private_session:
            self.player.clear()
        self.player.private_session = on
        self.private_label.setVisible(on)

    def _fill_groups(self) -> None:
        field = self.view[0]
        albums = field == "album"
        query = fold(self.search.text())
        self.groups.clear()
        self.groups.setViewMode(QListWidget.ViewMode.IconMode if albums else QListWidget.ViewMode.ListMode)
        self.groups.setMovement(QListWidget.Movement.Static)
        self.groups.setIconSize(QSize(140, 140) if albums else QSize(36, 36))
        self.groups.setGridSize(QSize(168, 200) if albums else QSize())
        self.groups.setWordWrap(albums)
        self._pending_covers = []
        rows = self.library.groups(field)
        for row in rows:
            name = row["name"] or tr(UNKNOWN)
            if query not in fold(f"{name} {row['artist'] if albums else ''}"):
                continue
            text = f"{name}\n{row['artist'] or tr(UNKNOWN)}" if albums else f"{name}   ({row['count']})"
            item = QListWidgetItem(text, self.groups)
            item.setData(ROLE, row["name"])
            item.setToolTip(name)
            if not albums:
                item.setIcon(QIcon(placeholder_cover(name, 36)))
            elif row["path"] in self._covers:
                item.setIcon(self._covers[row["path"]])
            else:
                self._pending_covers.append((item, row))
        if self._pending_covers:
            self._cover_timer.start()
        self.count.setText(str(self.groups.count()) if rows else "")
        self._show_list(self.groups, bool(rows))

    def _load_next_cover(self) -> None:
        """Una carátula por vuelta del bucle, para no congelar la ventana."""
        if not self._pending_covers:
            self._cover_timer.stop()
            return
        item, row = self._pending_covers.pop(0)
        data = read_cover(row["path"])
        if not data and self.online_covers:
            data = covers.cached(self.cover_folder, {"artist": row["artist"] or "", "album": row["name"] or ""})
        self._covers[row["path"]] = QIcon(cover_pixmap(data, row["name"] or "", 140))
        item.setIcon(self._covers[row["path"]])

    def _open_group(self, item: QListWidgetItem) -> None:
        self.show_view(self.view[0], item.data(ROLE))

    def _on_search(self, text: str) -> None:
        if self.view[0] in ("artist", "album", "genre") and self.view[1] is None:
            self._fill_groups()
        elif self.view[0] == "folders":
            self._fill_folder()
        elif self.view[0] == "radio":
            self.radio.set_query(text)
        else:
            self.model.set_query(text)
            self._update_count()

    def focus_search(self) -> None:
        self.leave_floating()
        self.show_library()
        self.search.setFocus()
        self.search.selectAll()

    def show_library(self) -> None:
        self.leave_floating()
        self.pages.setCurrentWidget(self.browser)

    def show_now_playing(self) -> None:
        self.pages.setCurrentWidget(self.now_playing)

    def show_cover(self) -> None:
        """La canción que suena, con la carátula en primer plano."""
        if self._mini:
            self.toggle_mini()
        self._expand_visual(False)
        self.show_now_playing()

    def _expand_visual(self, expanded: bool) -> None:
        """Deja la visualización sola, sin la carátula, o vuelve a mostrar las dos."""
        self.cover.setVisible(not expanded)
        self._place_lyrics()
        tip = tr("Mostrar la carátula") if expanded else tr("Ampliar la visualización")
        self.visual_expand.setToolTip(tip)
        self.visual_expand.setAccessibleName(tip)

    # Pistas

    def _selected(self) -> list[dict]:
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [self.model.rows[row] for row in rows]

    def _play_row(self, row: int) -> None:
        self.player.play_tracks(self.model.rows, row)

    def _on_activated(self, index) -> None:
        # El doble clic ya llega por doubleClicked; aquí solo interesa la tecla Intro.
        if not QApplication.mouseButtons() and self.table.hasFocus() and self._enter_pressed:
            self._enter_pressed = False
            self._play_row(index.row())

    _enter_pressed = False

    def _on_cell_clicked(self, index) -> None:
        if index.column() == 0:
            self.set_favorite([self.model.rows[index.row()]])

    def set_favorite(self, tracks: list[dict]) -> None:
        tracks = [track for track in tracks if not track.get("private")]
        if not tracks:
            return
        favorite = not all(track["favorite"] for track in tracks)
        for track in tracks:
            self.library.set_favorite(track["path"], favorite)
            track["favorite"] = int(favorite)
        if self.view[0] == "favorites":
            self.refresh_view()
        self.model.repaint_all()

    def _track_menu(self, position) -> None:
        tracks = self._selected()
        if not tracks:
            return
        menu = QMenu(self)
        menu.addAction(tr("Reproducir"), lambda: self.player.play_tracks(tracks))
        menu.addAction(tr("Reproducir a continuación"), lambda: self.player.enqueue(tracks, True))
        menu.addAction(tr("Añadir a la cola"), lambda: self.player.enqueue(tracks))
        if self.view[0] == "private":
            menu.addSeparator()
            menu.addAction(tr("Sacar de lo privado…"), lambda: self._take_out(tracks))
            menu.addAction(tr("Borrar…"), lambda: self._delete_private(tracks))
            menu.exec(self.table.viewport().mapToGlobal(position))
            return
        self._playlist_submenu(menu, tracks)
        menu.addSeparator()
        text = tr("Quitar de favoritos") if all(t["favorite"] for t in tracks) else tr("Añadir a favoritos")
        menu.addAction(text, lambda: self.set_favorite(tracks))
        menu.addAction(tr("Editar información…"), lambda: self.edit_tags(tracks))
        menu.addAction(tr("Guardar en privado…"), lambda: self.make_private([track["path"] for track in tracks]))
        if self.view[0] == "playlist":
            menu.addSeparator()
            menu.addAction(tr("Quitar de la lista"), lambda: self._remove_from_playlist(tracks))
        menu.exec(self.table.viewport().mapToGlobal(position))

    def _playlist_submenu(self, menu: QMenu, tracks: list[dict]) -> None:
        paths = [track["path"] for track in tracks if not track.get("private")]
        if not paths:
            return
        submenu = menu.addMenu(tr("Añadir a una lista"))
        submenu.addAction(tr("Nueva lista…"), lambda: self.new_playlist(paths))
        submenu.addSeparator()
        for playlist in self.library.playlists():
            submenu.addAction(
                playlist["name"],
                lambda key=playlist["id"]: self._add_to_playlist(key, paths),
            )

    def edit_tags(self, tracks: list[dict]) -> None:
        paths = [track["path"] for track in tracks if not is_url(track["path"])]
        if not paths:
            return
        try:
            dialog = TagDialog(paths, self)
        except Exception as error:  # archivo borrado, dañado o sin etiquetas
            QMessageBox.warning(self, tr("No se puede editar"), str(error))
            return
        dialog.exec()
        for path in dialog.saved:
            fresh = self.library.refresh(path)
            for track in self.player.queue.items:
                if track["path"] == path:
                    track.update(fresh)
        if dialog.saved:
            self.refresh_view()
            self._fill_queue()
            self._show_info(self.player.current)

    # Listas

    def new_playlist(self, paths: list[str] | None = None) -> None:
        name, accepted = QInputDialog.getText(self, tr("Nueva lista"), tr("Nombre:"))
        if accepted and name.strip():
            playlist = self.library.create_playlist(name.strip())
            self.library.set_playlist(playlist, paths or [])
            self._fill_sidebar()

    def _add_to_playlist(self, playlist: int, paths: list[str]) -> None:
        self.library.add_to_playlist(playlist, paths)
        if self.view == ("playlist", playlist):
            self.refresh_view()

    def _remove_from_playlist(self, tracks: list[dict]) -> None:
        gone = {id(track) for track in tracks}
        kept = [track["path"] for track in self.model._all if id(track) not in gone]
        self.library.set_playlist(self.view[1], kept)
        self.refresh_view()

    def save_queue(self) -> None:
        if paths := [track["path"] for track in self.player.queue.items if not track.get("private")]:
            self.new_playlist(paths)

    def import_playlist(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, tr("Importar lista"), "", tr("Listas M3U ({patterns})").format(patterns="*.m3u *.m3u8")
        )
        if filename:
            playlist = self.library.create_playlist(Path(filename).stem)
            self.library.set_playlist(playlist, read_m3u(filename))
            self._fill_sidebar()

    def _sidebar_menu(self, position) -> None:
        item = self.sidebar.itemAt(position)
        key = item.data(0, ROLE) if item else None
        menu = QMenu(self)
        if key and key[0] == "playlist":
            playlist, name = key[1], item.text(0)
            menu.addAction(tr("Reproducir"), lambda: self.player.play_tracks(self.library.playlist_tracks(playlist)))
            menu.addAction(tr("Cambiar nombre…"), lambda: self._rename_playlist(playlist, name))
            menu.addAction(tr("Exportar a M3U…"), lambda: self._export_playlist(playlist, name))
            menu.addAction(tr("Eliminar lista"), lambda: self._delete_playlist(playlist, name))
        else:
            menu.addAction(tr("Nueva lista…"), lambda: self.new_playlist())
        menu.exec(self.sidebar.viewport().mapToGlobal(position))

    def _rename_playlist(self, playlist: int, name: str) -> None:
        new, accepted = QInputDialog.getText(self, tr("Cambiar nombre"), tr("Nombre:"), text=name)
        if accepted and new.strip():
            if not self.library.rename_playlist(playlist, new.strip()):
                QMessageBox.warning(self, tr("Nombre repetido"), tr("Ya existe una lista con ese nombre."))
            self._fill_sidebar()
            self.refresh_view()

    def _export_playlist(self, playlist: int, name: str) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, tr("Exportar lista"), f"{name}.m3u8", tr("Listas M3U ({patterns})").format(patterns="*.m3u8")
        )
        if filename:
            try:
                write_m3u(filename, self.library.playlist_tracks(playlist))
            except OSError as error:
                QMessageBox.warning(self, tr("No se pudo exportar"), str(error))

    def _delete_playlist(self, playlist: int, name: str) -> None:
        question = tr("¿Eliminar la lista «{name}»? Los archivos no se borran.").format(name=name)
        if QMessageBox.question(self, tr("Eliminar lista"), question) == QMessageBox.StandardButton.Yes:
            self.library.delete_playlist(playlist)
            if self.view == ("playlist", playlist):
                self.show_view("songs")
            self._fill_sidebar()

    # Cola

    def _fill_queue(self) -> None:
        items = self.player.queue.items
        self.queue_list.clear()
        for track in items:
            name = f"{track['artist']} – {track['title']}" if track["artist"] else track["title"]
            self.queue_list.addItem(name)
        self.queue_label.setText(tr("Cola ({count})").format(count=len(items)))
        self._mark_queue()

    def _mark_queue(self) -> None:
        for row in range(self.queue_list.count()):
            item = self.queue_list.item(row)
            current = row == self.player.queue.index
            item.setIcon(icon("play", True) if current else QIcon())
            if current:
                self.queue_list.scrollToItem(item)

    def _on_queue_moved(self, _parent, start: int, end: int, _target, row: int) -> None:
        if start == end:
            self.player.move(start, row - 1 if row > start else row)
        # Después de soltar: Qt aún está moviendo filas.
        QTimer.singleShot(0, self._fill_queue)

    def _queue_menu(self, position) -> None:
        rows = sorted({index.row() for index in self.queue_list.selectedIndexes()})
        menu = QMenu(self)
        if rows:
            tracks = [self.player.queue.items[row] for row in rows]
            menu.addAction(tr("Reproducir"), lambda: self.player.jump(rows[0]))
            menu.addAction(tr("Quitar de la cola"), lambda: self.player.remove(rows))
            self._playlist_submenu(menu, tracks)
            menu.addSeparator()
        menu.addAction(tr("Guardar como lista…"), self.save_queue)
        menu.addAction(tr("Vaciar la cola"), self.player.clear)
        menu.exec(self.queue_list.viewport().mapToGlobal(position))

    # Abrir archivos

    def open_files(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(MEDIA_EXTS | PLAYLIST_EXTS | {".iso"}))
        files, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Abrir archivos"),
            "",
            tr("Multimedia ({patterns});;Todos los archivos (*)").format(patterns=patterns),
        )
        self.open_paths(files)

    def open_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Abrir carpeta"))
        if folder:
            self.open_paths([folder])

    def open_url(self) -> None:
        url, accepted = QInputDialog.getText(self, tr("Abrir URL"), tr("Dirección (radio, vídeo o archivo):"))
        if accepted and is_url(url.strip()):
            self.open_paths([url.strip()])
        elif accepted and url.strip():
            QMessageBox.warning(
                self, tr("Dirección no válida"), tr("Escribe la dirección completa, con http:// o https://")
            )

    # Discos

    def _fill_discs(self) -> None:
        self.disc_menu.clear()
        for drive in discs.drives():
            self.disc_menu.addAction(tr("Lectora {name}").format(name=drive), lambda d=drive: self.open_disc(d))
        if not self.disc_menu.isEmpty():
            self.disc_menu.addSeparator()
        self.disc_menu.addAction(tr("Imagen .iso…"), self._choose_iso)
        self.disc_menu.addAction(tr("Carpeta de un disco…"), self._choose_disc_folder)

    def _choose_iso(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, tr("Abrir disco"), "", tr("Imágenes de disco ({patterns})").format(patterns="*.iso *.ISO")
        )
        if name:
            self.open_disc(name)

    def _choose_disc_folder(self) -> None:
        if folder := QFileDialog.getExistingDirectory(self, tr("Carpeta con VIDEO_TS o BDMV")):
            self.open_disc(folder)

    def open_disc(self, device: str) -> None:
        if self._disc_thread:
            return
        self.statusBar().showMessage(tr("Leyendo el disco…"))
        self._disc_thread = DiscThread(discs.root_of(device), self)
        self._disc_thread.read.connect(self._on_disc)
        self._disc_thread.finished.connect(lambda: setattr(self, "_disc_thread", None))
        self._disc_thread.start()

    def _on_disc(self, device: str, found: tuple[str, list[dict]] | None) -> None:
        self.statusBar().clearMessage()
        if not found:
            QMessageBox.warning(
                self,
                tr("No se puede abrir el disco"),
                tr(
                    "No es un DVD o Blu-ray de vídeo, no hay ninguno en la lectora, o está protegido contra copia y a"
                    " este sistema le falta lo necesario para leerlo."
                ),
            )
            return
        kind, titles = found
        self._disc = (kind, device, titles)
        if self.engine.disc_menus and kind == "dvd" and not discs.has_menu(device):
            self._play_title(discs.main_title(titles)) if len(titles) == 1 else self._choose_title()
        else:
            self.show_disc_menu()

    def show_disc_menu(self) -> None:
        """El menú del propio disco, si el motor sabe mostrarlo; si no, la lista de sus títulos."""
        if not self._disc:
            return
        kind, device, titles = self._disc
        if self.engine.disc_menus:
            self.player.play_tracks([self.library.track(discs.address(kind, device))])
        elif len(titles) == 1:
            self._play_title(0)
        else:
            self._choose_title()

    def _choose_title(self) -> None:
        _, device, titles = self._disc
        dialog = DiscDialog(os.path.basename(device) or device, titles, self)
        if dialog.exec() == DiscDialog.DialogCode.Accepted:
            self._play_title(dialog.chosen)

    def _play_title(self, index: int) -> None:
        kind, device, titles = self._disc
        tracks = []
        for title in titles:
            track = self.library.track(discs.address(kind, device, title["number"]))
            tracks.append({**track, "duration": title["duration"]})
        self.player.play_tracks(tracks, index)

    def _on_disc_pointer(self, action: str, x: float, y: float) -> None:
        if self.engine.disc_menu:
            self.engine.navigate(action, *self.engine.picture_point(x, y))

    # Enviar a la tele

    def cast_to_tv(self) -> None:
        track = self.player.current
        if self._cast:
            self._cast.raise_()
            self._cast.activateWindow()
            return
        if not track or not self.player.active:
            self.statusBar().showMessage(tr("Pon primero la canción o el vídeo que quieras enviar"), 6000)
            return
        if track.get("private") or is_url(track["path"]):
            self.statusBar().showMessage(tr("Solo se pueden enviar archivos normales de este equipo"), 6000)
            return
        self.leave_fullscreen()
        path = track["path"]
        self._cast = CastDialog(path, track["title"], self.engine.position, self)
        self._cast.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._cast.started.connect(self.player.pause)
        self._cast.ended.connect(lambda state, position: self._on_cast_ended(path, state, position))
        self._cast.finished.connect(lambda _: setattr(self, "_cast", None))
        self._cast.show()

    def _on_cast_ended(self, path: str, state: str, position: float) -> None:
        """Sigue aquí por donde iba en la tele."""
        current = self.player.current
        if state == "stopped" and self.player.active and current and current["path"] == path:
            self.engine.seek(min(position, max(0, self.engine.duration - 1)))

    # Bloqueo para niños

    def lock_for_kids(self) -> None:
        if self.kids.active:
            return
        dialog = PinDialog(parent=self)
        if dialog.exec() != PinDialog.DialogCode.Accepted:
            return
        if self._video_visible() and not self.isFullScreen():
            self.toggle_fullscreen()
        if self.isFullScreen():
            self.transport.hide()
        self._hide_preview()
        self.kids.lock(dialog.pin.text())

    def open_paths(self, arguments: list[str], enqueue: bool = False) -> None:
        if len(arguments) == 1:
            path = to_path(arguments[0])
            if not is_url(path) and (path.lower().endswith(".iso") or discs.kind_of(path)):
                self.open_disc(path)
                return
        paths = []
        for argument in arguments:
            path = to_path(argument)
            suffix = Path(path).suffix.lower()
            if not is_url(path) and os.path.isdir(path):
                paths += find_media(path)
            elif not is_url(path) and suffix in PLAYLIST_EXTS and os.path.isfile(path):
                paths += read_m3u(path)
            elif suffix in SUBTITLE_EXTS and self.player.active:
                self.engine.add_subtitle(path)
            else:
                paths.append(path)
        tracks = [self.library.track(path) for path in paths]
        if enqueue:
            self.player.enqueue(tracks)
        else:
            self.player.play_tracks(tracks)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        self.open_paths(
            [
                url.toString(url.ComponentFormattingOption.FullyDecoded) if not url.isLocalFile() else url.toLocalFile()
                for url in event.mimeData().urls()
            ]
        )

    # Biblioteca

    def add_library_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Añadir carpeta a la biblioteca"))
        if folder:
            self.library.add_folder(folder)
            self.start_scan()

    def edit_folders(self) -> None:
        dialog = FoldersDialog(self.library, self)
        dialog.exec()
        if dialog.changed:
            self.start_scan()

    def start_scan(self) -> None:
        if self._scan:
            self._scan_again = True
            return
        self._scan = ScanThread(self.library.filename, self)
        self._scan.progress.connect(
            lambda done, total: self.statusBar().showMessage(
                tr("Analizando la biblioteca: {done} de {total}").format(done=done, total=total)
            )
        )
        self._scan.done.connect(
            lambda changes: self.statusBar().showMessage(
                tr("Biblioteca al día ({changes} cambios)").format(changes=changes), 4000
            )
        )
        self._scan.finished.connect(self._on_scan_finished)
        self._scan.start()

    def _on_scan_finished(self) -> None:
        self._scan.deleteLater()
        self._scan = None
        self._covers.clear()
        self.refresh_view()
        if self._scan_again:
            self._scan_again = False
            self.start_scan()

    # Estado de la reproducción

    def _on_track(self, track: dict | None) -> None:
        self._hide_preview()
        self.previews.forget()
        self._drag_origin = None
        self._show_info(track)
        self._show_lyrics()
        self.model.set_playing(track["path"] if track else "")
        self.radio.set_playing(track["path"] if track else "")
        self._mark_queue()
        self.seek.setRange(0, int((track["duration"] if track else 0) * 1000))
        self.seek.setValue(0)
        self._show_time(0)
        self._show_surface()
        if track and track["kind"] == "video" and self.player.active:
            self.show_now_playing()

    def _show_info(self, track: dict | None) -> None:
        track = radio.on_air(track)
        self._file_quality = read_quality(track["path"]) if track else (0, 0)
        cover = read_cover(track["path"]) if track else None
        if track and not cover and self.online_covers and not self.player.private_session:
            cover = covers.cached(self.cover_folder, track)
            if not cover and covers.should_fetch(self.cover_folder, track):
                self._fetch_cover(track)
        self.cover.show_track(track, cover)
        if not track:
            self.info.clear()
            self.thumb.clear()
            self.setWindowTitle("Plaython")
            return
        who = " · ".join(part for part in (track["artist"], track.get("station")) if part)
        self.info.setText("\n".join(part for part in (track["title"], who) if part))
        self.info.setToolTip(track["title"])
        self.thumb.setPixmap(cover_pixmap(cover, track["album"] or track["title"], 48))
        self.setWindowTitle("Plaython" if track.get("private") else f"{track['title']} – Plaython")

    def _show_surface(self, has_video: bool = False) -> None:
        """El vídeo si lo hay; si no, la carátula, con la visualización debajo si está encendida."""
        track = self.player.current
        surface = self.music_page
        if self.player.active and track and (has_video or track["kind"] == "video"):
            surface = self.video
        # mpv exige que la superficie exista antes de abrir un archivo con imagen.
        self.video.prepare()
        visualizing = surface is self.music_page and self.player.visualizing
        if visualizing:
            self.visual.prepare()
        else:
            self._expand_visual(False)
        self.visual_panel.setVisible(visualizing)
        self.now_playing.setCurrentWidget(surface)

    def _on_loaded(self) -> None:
        track = self.player.current
        if track and is_url(track["path"]):
            streams = self.engine.streams("video")
            self._show_surface(any(not stream.get("albumart") for stream in streams))

    def _on_state(self) -> None:
        playing = self.player.playing
        self.play_button.setIcon(icon("pause" if playing else "play"))
        self.play_button.setToolTip(tr("Pausa") if playing else tr("Reproducir"))
        if not self.player.active:
            self.seek.setValue(0)
            self._show_time(0)
            self._show_surface()
            self._show_sound_format()

    def _mark_sound(self) -> None:
        """Ilumina los botones de sonido según los ajustes y la pista que suena."""
        on = self._eq["on"] and (any(self._eq["gains"]) or bool(self._eq["preamp"]))
        mark_button(
            self.equalizer_button,
            "set" if on else "",
            tr("Ecualizador (Ctrl+E): activado") if on else tr("Ecualizador (Ctrl+E)"),
        )
        name = tr(next(text for text, mode in SURROUND_NAMES.items() if mode == self._surround))
        mark_button(
            self.surround_button,
            "set" if self._surround else "",
            tr("Sonido envolvente: {name}").format(name=name.lower()),
        )
        active = self.player.active
        playing = self.engine.codec_family if active else ""
        for family, button in self.codec_buttons.items():
            title, mode = CODEC_FAMILY_NAMES[family], self._passthrough[family]
            if family == playing:
                note = tr("Suena: {sound}").format(sound=self.engine.sound_format())
            else:
                note = tr("La pista que suena no es {title}").format(title=title) if active else tr("No suena nada")
            self._codec_notes[family].setText(note)
            state = "playing" if family == playing else "set" if mode else ""
            mark_button(button, state, f"{title}: {tr(PASSTHROUGH_NAMES[mode]).lower()}\n{note}")

    def _show_sound_format(self) -> None:
        self._mark_sound()
        text = self.engine.sound_format() if self.player.active else ""
        self.sound_label.setText(text)
        self.sound_label.setVisible(bool(text))
        quality = self.engine.quality(*self._file_quality) if text else ""
        self.quality_label.setText(quality)
        self.quality_label.setToolTip(quality)
        self.quality_label.setVisible(bool(quality))

    def _on_position(self, position: float) -> None:
        if self.player.active and not self.seek.isSliderDown():
            self.seek.setValue(int(position * 1000))
            self._show_time(position)
            if self.lyrics.isVisible():
                self.lyrics.follow(position)
        # Si el archivo no declara su tasa, mpv tarda un momento en medirla.
        if self.quality_label.isVisible() and "kb/s" not in self.quality_label.text():
            self._show_sound_format()

    def _on_duration(self, duration: float) -> None:
        if self.player.active and not self.player.current.get("live"):
            self.seek.setRange(0, int(duration * 1000))
            self._show_time(self.seek.value() / 1000)

    def _show_time(self, position: float) -> None:
        """Transcurrido y duración; el que se tocó muestra en su lugar lo que falta, en negativo."""
        duration = self.seek.maximum() // 1000
        if self.player.active and self.player.current and self.player.current.get("live"):
            self.elapsed.setText(format_time(position))
            self.total.setText(tr("En vivo"))
            return
        remaining = f"−{format_time(duration - int(position))}" if duration else ""
        self.elapsed.setText(remaining if remaining and self._remaining == "elapsed" else format_time(position))
        self.total.setText(remaining if remaining and self._remaining == "total" else format_time(duration))

    def _toggle_remaining(self, side: str) -> None:
        self._remaining = "" if self._remaining == side else side
        self.settings.setValue("remaining", self._remaining)
        self._show_time(self.seek.value() / 1000)

    # Vídeo: avisos, arrastre y miniaturas

    def _video_visible(self) -> bool:
        return self.pages.currentWidget() is self.now_playing and self.now_playing.currentWidget() in self.videos

    def _notice(self, text: str, milliseconds: int = 1200) -> None:
        """Sobre el vídeo si se está viendo; si no, en la barra de estado."""
        if self._video_visible():
            self.engine.show_text(text, milliseconds)
        else:
            self.statusBar().showMessage(text, milliseconds)

    def _on_video_drag(self, fraction: float) -> None:
        """Arrastrar de lado a lado recorre dos minutos, o el vídeo entero si dura menos."""
        duration = self.engine.duration
        if not self.player.active or not duration:
            return
        if self._drag_origin is None:
            self._drag_origin = self.engine.position
            self._drag_clock.start()
        target = min(max(0, self._drag_origin + fraction * min(duration, 120)), max(0, duration - 1))
        self._drag_target = target
        change = round(target - self._drag_origin)
        sign = "+" if change >= 0 else "−"
        self._notice(f"{format_time(target)}  ({sign}{format_time(abs(change))})")
        if self._drag_clock.elapsed() > 120:  # imágenes de paso, sin saturar al decodificador
            self._drag_clock.restart()
            self.engine.seek(target)

    def _on_video_drag_end(self) -> None:
        if self._drag_origin is not None:
            self._drag_origin = None
            self.engine.seek(self._drag_target, exact=True)

    def _show_preview(self, value: int, x: int) -> None:
        track = self.player.current
        local = self.player.active and track and track["kind"] == "video" and not is_url(track["path"])
        if not local or self._mini or not self.seek.maximum():
            return
        self.seek.setToolTip("")  # el tiempo va en la miniatura
        self._preview_second, self._preview_x = value // 1000, x
        self.preview.set_time(format_time(value / 1000))
        self._place_preview()
        self.previews.request(track["path"], self._preview_second)

    def _place_preview(self) -> None:
        self.preview.adjustSize()
        point = self.seek.mapTo(self, QPoint(self._preview_x, 0))
        x = min(max(6, point.x() - self.preview.width() // 2), self.width() - self.preview.width() - 6)
        self.preview.move(x, max(0, point.y() - self.preview.height() - 8))
        self.preview.show()
        self.preview.raise_()

    def _on_preview(self, _second: int, image: QImage) -> None:
        if self.preview.isVisible():
            self.preview.set_image(image)
            self._place_preview()

    def _hide_preview(self) -> None:
        self.preview.hide()
        self.preview.clear()

    def set_resume(self, on: bool) -> None:
        self.player.set_resume(on)
        self.settings.setValue("resume", on)

    def skip(self, seconds: int) -> None:
        self.engine.seek(self.engine.position + seconds)

    def set_volume(self, value: int) -> None:
        self.volume.setValue(value)
        if self._video_visible():
            self._notice(tr("Volumen: {percent} %").format(percent=self.volume.value()))

    def _on_volume(self, value: int) -> None:
        self.engine.set_volume(value)
        if self.volume.property("boosted") != (value > 100):  # por encima del 100 % cambia de color
            self.volume.setProperty("boosted", value > 100)
            self.volume.style().unpolish(self.volume)
            self.volume.style().polish(self.volume)
        if self._muted:
            self.toggle_mute()

    def toggle_mute(self) -> None:
        self._muted = not self._muted
        self.engine.set_muted(self._muted)
        self.mute_button.setIcon(icon("muted" if self._muted else "volume"))

    def set_shuffle(self, enabled: bool) -> None:
        self.player.set_shuffle(enabled)
        self.set_shuffle_icon()

    def set_shuffle_icon(self) -> None:
        self.shuffle_button.setIcon(icon("shuffle", self.player.queue.shuffle))

    def _cycle_repeat(self) -> None:
        order = (REPEAT_OFF, REPEAT_ALL, REPEAT_ONE)
        self.set_repeat(order[(order.index(self.player.queue.repeat) + 1) % 3])

    def set_repeat(self, mode: str) -> None:
        self.player.set_repeat(mode)
        self.repeat_button.setIcon(
            {
                REPEAT_OFF: icon("repeat"),
                REPEAT_ALL: icon("repeat", True),
                REPEAT_ONE: icon("one", True),
            }[mode]
        )
        names = {REPEAT_OFF: tr("no"), REPEAT_ALL: tr("toda la cola"), REPEAT_ONE: tr("esta pista")}
        self.repeat_button.setToolTip(tr("Repetir: {mode}").format(mode=names[mode]))

    def set_visualization(self, name: str) -> None:
        if name:
            self._last_visualization = name
            self.settings.setValue("last_visualization", name)
        self.settings.setValue("visualization", name)
        self.visual.prepare()
        self.player.set_visualization(name)
        self._show_surface()
        self._mark_visualization()

    def toggle_visualization(self) -> None:
        """Enciende la última visualización elegida o la apaga y deja solo la carátula."""
        self.set_visualization("" if self.player.visualization else self._last_visualization)

    def next_visualization(self, step: int = 1) -> None:
        """Cambia de visualización; si está apagada, la enciende."""
        if not self.player.visualization:
            self.toggle_visualization()
            return
        order = list(VISUALIZATIONS)
        self.set_visualization(order[(order.index(self.player.visualization) + step) % len(order)])

    def _mark_visualization(self) -> None:
        name = self.player.visualization
        if name in self.visualization_actions:
            self.visualization_actions[name].setChecked(True)
        self.visualization_button.setIcon(icon("visualization", bool(name)))
        self.visualization_button.setToolTip(
            tr("Quitar la visualización ({name})").format(name=tr(name).lower())
            if name
            else tr("Mostrar la visualización")
        )
        self.visual_name.setText(tr(name) if name else "")

    def set_theme(self, name: str) -> None:
        self._theme = name
        self.settings.setValue("theme", name)
        self._apply_theme()

    def set_accent(self, name: str) -> None:
        """Cambia el color de los controles sin cambiar de tema; vacío, el propio del tema."""
        self._accent = name
        self.settings.setValue("accent", name)
        self._apply_theme()

    def _apply_theme(self) -> None:
        QApplication.instance().setStyleSheet(stylesheet(self._theme, self._accent))
        for button in self.findChildren(QToolButton):
            if name := button.property("icon_name"):  # Qt añade a la ventana botones suyos
                button.setIcon(icon(name))
        self.mute_button.setIcon(icon("muted" if self._muted else "volume"))
        self._mark_visualization()
        self.set_shuffle_icon()
        self.set_repeat(self.player.queue.repeat)
        self._fill_sidebar()
        self._on_state()
        self._mark_queue()
        self.cover.update()

    def set_language(self, code: str) -> None:
        """Se guarda ya y se ve al volver a abrir Plaython; vacío, el del sistema."""
        self.settings.setValue("language", code)
        self.statusBar().showMessage(tr("El idioma cambia al volver a abrir Plaython"), 8000)

    def set_online_covers(self, on: bool) -> None:
        self.online_covers = on
        self.settings.setValue("online_covers", on)
        self._covers.clear()
        self._show_info(self.player.current)
        self._refresh_album_covers()

    def _fetch_cover(self, track: dict) -> None:
        """Una búsqueda a la vez; si cambia la pista mientras tanto, después se busca la última."""
        if self._cover_thread and self._cover_thread.isRunning():
            self._cover_wanted = track
            return
        self._cover_wanted = None
        self._cover_thread = CoverThread(self.cover_folder, track, self)
        self._cover_thread.found.connect(self._on_cover_found)
        self._cover_thread.finished.connect(self._on_cover_thread_done)
        self._cover_thread.start()

    def _on_cover_found(self, path: str) -> None:
        current = self.player.current
        if current and current["path"] == path:
            self._show_info(current)
        self._covers.clear()
        self._refresh_album_covers()

    def _refresh_album_covers(self) -> None:
        if self.view == ("album", None):
            self._fill_groups()

    def _on_cover_thread_done(self) -> None:
        if self._cover_wanted:
            self._fetch_cover(self._cover_wanted)

    # Letras

    def _show_lyrics(self) -> None:
        track, lines = radio.on_air(self.player.current), []
        if track and track.get("live") and not track.get("song"):
            track = None  # es el nombre de la emisora, no una canción
        if track and track["kind"] == "audio" and self.lyrics_action.isChecked():
            lines = lyrics.local(track["path"])
            if not lines and self.online_lyrics and not self.player.private_session:
                lines = lyrics.cached(self.lyrics_folder, track)
                if not lines and lyrics.should_fetch(self.lyrics_folder, track):
                    self._fetch_lyrics(track)
            if track.get("live"):  # no se sabe por dónde va la canción: la letra, sin seguirla
                lines = [(None, text) for _, text in lines]
        self.lyrics.set_lines(lines)
        self._place_lyrics()

    def _place_lyrics(self) -> None:
        """Junto a la carátula, si hay letra y caben las dos."""
        fits = self.pages.width() >= 480 and not self._floating
        self.lyrics.setVisible(self.lyrics.count() > 0 and fits and not self.cover.isHidden())

    def _fetch_lyrics(self, track: dict) -> None:
        """Una búsqueda a la vez, como con las carátulas."""
        if self._lyrics_thread and self._lyrics_thread.isRunning():
            self._lyrics_wanted = track
            return
        self._lyrics_wanted = None
        self._lyrics_thread = LyricsThread(self.lyrics_folder, track, self)
        self._lyrics_thread.found.connect(self._on_lyrics_found)
        self._lyrics_thread.missing.connect(self._on_lyrics_missing)
        self._lyrics_thread.finished.connect(self._on_lyrics_done)
        self._lyrics_thread.start()

    def _on_lyrics_found(self, path: str) -> None:
        if self.player.current and self.player.current["path"] == path:
            self._show_lyrics()

    def _on_lyrics_missing(self, path: str, reason: str) -> None:
        if self.player.current and not self.player.current.get("live") and self.player.current["path"] == path:
            self.statusBar().showMessage(reason, 6000)

    def _on_lyrics_done(self) -> None:
        if self._lyrics_wanted:
            self._fetch_lyrics(self._lyrics_wanted)

    def set_lyrics(self, on: bool) -> None:
        self.settings.setValue("lyrics", on)
        self._show_lyrics()

    def set_online_lyrics(self, on: bool) -> None:
        self.online_lyrics = on
        self.settings.setValue("online_lyrics", on)
        if on and self.player.current:  # si lo vuelven a encender, se busca otra vez
            lyrics.retry(self.lyrics_folder, self.player.current)
        self._show_lyrics()

    # Salida de sonido y volumen parejo

    def _fill_devices(self) -> None:
        self.device_menu.clear()
        chosen = self.settings.value("audio_device", "auto")
        devices = [("auto", tr("La del sistema")), *self.engine.devices()]
        if chosen not in [name for name, _ in devices]:
            text = tr("{name} (no está conectada)").format(name=self.settings.value("audio_device_name", chosen))
            devices.append((chosen, text))
        group = QActionGroup(self.device_menu)
        for name, text in devices:
            action = self.device_menu.addAction(text.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(name == chosen)
            action.triggered.connect(lambda _=False, n=name, t=text: self.set_device(n, t))
            group.addAction(action)

    def set_device(self, name: str, text: str = "") -> None:
        self.settings.setValue("audio_device", name)
        self.settings.setValue("audio_device_name", text)
        self.engine.set_device(name)

    def set_leveling(self, mode: str) -> None:
        self.settings.setValue("leveling", mode)
        self.player.set_leveling(mode)

    def set_crossfade(self, seconds: int) -> None:
        self.player.crossfade = seconds
        self.settings.setValue("crossfade", seconds)

    def set_surround(self, mode: str) -> None:
        self.engine.set_surround(mode)
        self.settings.setValue("surround", mode)
        self._surround = mode
        self._mark_sound()

    def set_passthrough(self, family: str, mode: str) -> None:
        self.engine.set_passthrough(family, mode)
        self.settings.setValue(f"passthrough_{family}", mode)
        self._passthrough[family] = mode
        self._mark_sound()
        if mode:
            name = CODEC_FAMILY_NAMES[family]
            self.statusBar().showMessage(
                tr("Con {name} directo, el volumen, el ecualizador y el envolvente se ajustan en el receptor").format(
                    name=name
                ),
                8000,
            )

    def cycle_ab_loop(self) -> None:
        if self.player.active:
            self.statusBar().showMessage(self.engine.cycle_ab_loop(), 4000)

    def set_sleep(self, minutes: int) -> None:
        """0 lo desactiva y -1 para al acabar la pista actual."""
        self.player.set_stop_after_current(minutes < 0)
        if minutes > 0:
            self._sleep_timer.start(minutes * 60_000)
        else:
            self._sleep_timer.stop()

    def show_details(self) -> None:
        if self.player.active:
            rows = "".join(
                f"<tr><td><b>{tr(label)}</b>&nbsp;&nbsp;</td><td>{html.escape(value)}</td></tr>"
                for label, value in self.engine.details().items()
            )
            path = html.escape(self.player.current["path"])
            QMessageBox.information(self, tr("Información del archivo"), f"{path}<br><br><table>{rows}</table>")

    def show_adjust(self) -> None:
        if not self._adjust:
            self._adjust = AdjustDialog(self)
            self._adjust.changed.connect(self.engine.set_option)
        self._adjust.show()
        self._adjust.raise_()

    def show_subtitle_style(self) -> None:
        if not self._subtitle_look:
            self._subtitle_look = SubtitleStyleDialog(self._subtitle_style, self)
            self._subtitle_look.changed.connect(self._on_subtitle_style)
        self._subtitle_look.show()
        self._subtitle_look.raise_()

    def _on_subtitle_style(self, style: dict) -> None:
        self._subtitle_style = style
        self.settings.setValue("subtitle_style", json.dumps(style))
        self.engine.set_subtitle_style(mpv_style(style, self.engine.ass_override))

    def search_subtitles(self) -> None:
        track = self.player.current
        if not track or is_url(track["path"]):
            return
        self.leave_fullscreen()
        folder = os.path.join(os.path.dirname(self.library.filename), "subtitulos")
        dialog = self._subtitle_search = SubtitleSearchDialog(track["path"], folder, self.settings, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.downloaded.connect(lambda path: self._on_subtitle(track["path"], path))
        dialog.show()

    def _on_subtitle(self, video: str, path: str) -> None:
        if self.player.active and self.player.current and self.player.current["path"] == video:
            self.engine.add_subtitle(path)

    def show_equalizer(self) -> None:
        if not self._equalizer:
            self._equalizer = EqualizerDialog(self._eq, self)
            self._equalizer.changed.connect(self._on_equalizer)
        self._equalizer.show()
        self._equalizer.raise_()

    def _on_equalizer(self, state: dict) -> None:
        self._eq = state
        self.engine.set_equalizer(state)
        self.settings.setValue("equalizer", json.dumps(state))
        self._mark_sound()

    # Vídeo

    def _fill_streams(self, kind: str) -> None:
        menu = self.audio_menu if kind == "audio" else self.subtitle_menu
        menu.clear()
        streams = self.engine.streams(kind)
        for stream in streams:
            parts = (stream.get("title"), stream.get("lang"), stream.get("codec"))
            action = menu.addAction(f"{stream['id']}. " + " · ".join(part for part in parts if part))
            action.setCheckable(True)
            action.setChecked(bool(stream.get("selected")))
            action.triggered.connect(lambda _=False, key=stream["id"]: self.engine.select_stream(kind, key))
        if kind == "sub":
            action = menu.addAction(tr("Sin subtítulos"), lambda: self.engine.select_stream("sub", None))
            action.setCheckable(True)
            action.setChecked(not any(stream.get("selected") for stream in streams))
            menu.addSeparator()
            menu.addAction(tr("Cargar archivo…"), self.load_subtitle).setEnabled(self.player.active)
            track = self.player.current
            local = self.player.active and track["kind"] == "video" and not is_url(track["path"])
            menu.addAction(tr("Buscar en internet…"), self.search_subtitles).setEnabled(local)
        elif not streams:
            menu.addAction(tr("Ninguna")).setEnabled(False)

    def _fill_chapters(self) -> None:
        self.chapter_menu.clear()
        chapters = self.engine.chapters()
        for index, chapter in enumerate(chapters):
            title = chapter.get("title") or tr("Capítulo {number}").format(number=index + 1)
            self.chapter_menu.addAction(
                f"{format_time(chapter['time'])}  {title}", lambda key=index: self.engine.set_chapter(key)
            )
        if not chapters:
            self.chapter_menu.addAction(tr("Ninguno")).setEnabled(False)

    def load_subtitle(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(SUBTITLE_EXTS))
        filename, _ = QFileDialog.getOpenFileName(
            self, tr("Cargar subtítulos"), "", tr("Subtítulos ({patterns})").format(patterns=patterns)
        )
        if filename:
            self.engine.add_subtitle(filename)

    def take_screenshot(self) -> None:
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        path = Path(folder) / f"plaython-{datetime.now():%Y%m%d-%H%M%S}.png"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.engine.screenshot(str(path))
            self.statusBar().showMessage(tr("Captura guardada en {path}").format(path=path), 6000)
        except Exception:  # mpv lanza SystemError si no hay imagen que capturar
            self.statusBar().showMessage(tr("No hay ninguna imagen que capturar"), 4000)

    # Modos de ventana

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.leave_fullscreen()
            return
        if self._mini:
            self.toggle_mini()
        self.leave_floating()
        self._was_maximized = self.isMaximized()
        self.show_now_playing()
        for widget in (self.menuBar(), self.statusBar(), self.sidebar, self.queue_panel):
            widget.hide()
        self.showFullScreen()
        self._hide_timer.start()

    def leave_fullscreen(self) -> None:
        if not self.isFullScreen():
            return
        self._hide_timer.stop()
        self.unsetCursor()
        for widget in (self.menuBar(), self.statusBar(), self.sidebar, self.transport):
            widget.show()
        self.queue_panel.setVisible(self.queue_action.isChecked())
        self.showMaximized() if self._was_maximized else self.showNormal()

    def _hide_controls(self) -> None:
        if not (self.isFullScreen() or self._floating) or self.transport.underMouse() or self.seek.isSliderDown():
            return
        self._hide_preview()
        self.transport.hide()
        if self.isFullScreen():
            self.setCursor(Qt.CursorShape.BlankCursor)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Los controles van centrados; con menos ancho se corren un poco, para no encoger el volumen
        left, right = (1, 1) if self.width() > 1400 else (2, 3)
        self._control_row.setStretch(0, left)
        self._control_row.setStretch(self._control_row.count() - 1, right)
        self._place_lyrics()

    def toggle_mini(self) -> None:
        self.leave_fullscreen()
        self.leave_floating()
        self._mini = not self._mini
        if self._mini:
            self._normal_geometry = self.saveGeometry()
            self.showNormal()
        for widget in (self.menuBar(), self.statusBar(), self.splitter):
            widget.setVisible(not self._mini)
        for button in (self.surround_button, *self.codec_buttons.values()):  # no caben; siguen al salir
            button.setVisible(not self._mini)
        if self._mini:
            for widget in (self._controls, self.transport, self.centralWidget(), self):
                widget.layout().activate()  # sin los botones ocultos cabe en menos ancho: que cuente ya
            height = self.transport.sizeHint().height()
            self.setFixedHeight(height)
            self.resize(720, height)
        else:
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            self.restoreGeometry(self._normal_geometry)

    def toggle_floating(self) -> None:
        """Ventana pequeña con el vídeo (o la carátula) que se queda encima de las demás."""
        if self._floating:
            self.leave_floating()
            return
        if self._mini:
            self.toggle_mini()
        self.leave_fullscreen()
        self._normal_geometry = self.saveGeometry()
        self._floating = True
        self.showNormal()
        self.show_now_playing()
        for widget in self._not_floating():
            widget.hide()
        self.float_button.setToolTip(tr("Volver a la ventana completa (Esc)"))
        self.splitter.updateGeometry()  # sin los paneles ocultos cabe en menos ancho: que cuente ya
        for widget in (self._controls, self.transport, self.centralWidget(), self):
            widget.layout().activate()
        if geometry := self.settings.value("floating"):
            self.restoreGeometry(geometry)
        else:
            self.resize(480, 360)
            corner = self.screen().availableGeometry().bottomRight()
            self.move(corner.x() - self.frameGeometry().width() - 24, corner.y() - self.frameGeometry().height() - 24)
        self._stay_on_top(True)
        self._place_lyrics()
        self._hide_timer.start()

    def _not_floating(self) -> tuple[QWidget, ...]:
        """Lo que no cabe en la ventana flotante."""
        return (
            self.menuBar(),
            self.statusBar(),
            self.sidebar.parentWidget(),
            self.queue_panel,
            self._track_info,
            self.equalizer_button,
            self.surround_button,
            *self.codec_buttons.values(),
            self.visualization_button,
            self.queue_button,
            self.mini_button,
        )

    def _stay_on_top(self, on: bool) -> None:
        # En la ventana del sistema y no en el widget: cambiarlo ahí la volvería a crear y cortaría el vídeo.
        self.windowHandle().setFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        if on and QApplication.platformName().startswith("wayland"):
            # Wayland no deja que un programa se ponga encima por su cuenta
            self._notice(tr("Para dejarla siempre encima, usa el menú de la ventana (Alt+Espacio)"), 6000)

    def leave_floating(self) -> None:
        if not self._floating:
            return
        self._hide_timer.stop()
        self._floating = False
        self.settings.setValue("floating", self.saveGeometry())
        self._stay_on_top(False)
        for widget in (*self._not_floating(), self.transport):
            widget.show()
        self.queue_panel.setVisible(self.queue_action.isChecked())
        self.float_button.setToolTip(tr("Ventana flotante (Ctrl+4)"))
        self.restoreGeometry(self._normal_geometry)

    def _on_escape(self) -> None:
        self.leave_floating()
        self.leave_fullscreen()

    def _on_double_click(self) -> None:
        if self._floating:
            self.leave_floating()
        else:
            self.toggle_fullscreen()

    def bring_to_front(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Resize and watched is self.music_page:
            self._place_lyrics()
        if event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) and self.engine.disc_menu:
            if self._video_visible() and self.isActiveWindow() and event.key() in DISC_KEYS:
                if event.type() == QEvent.Type.KeyPress and watched.isWidgetType():
                    self.engine.navigate(DISC_KEYS[event.key()])
                event.accept()
                return watched.isWidgetType()
        if self.kids.active:
            return super().eventFilter(watched, event)
        if event.type() == QEvent.Type.MouseMove and (self.isFullScreen() or self._floating):
            self.transport.show()
            self.unsetCursor()
            self._hide_timer.start()
        elif event.type() == QEvent.Type.KeyPress and watched is self.table:
            self._enter_pressed = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        return super().eventFilter(watched, event)

    def welcome(self) -> None:
        """La primera vez, la bienvenida. Hasta aceptarla no se busca nada en internet por cuenta propia."""
        if self.settings.value("welcomed", False, type=bool):
            self.check_updates()
            self.offer_install()
            return
        notices = self.notices_action.isChecked() if self.notices_action else None
        box = WelcomeDialog(self.online_covers, notices, self)
        self._pause_online_covers()
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.accepted.connect(lambda: self._on_welcomed(box))
        box.open()  # sin bloquear: la canción que se abrió puede ir sonando

    def _pause_online_covers(self) -> None:
        """Apaga la búsqueda sin guardarlo: si se cierra la bienvenida sin aceptar, se pregunta la próxima vez."""
        self.online_covers = False
        self.online_action.blockSignals(True)
        self.online_action.setChecked(False)
        self.online_action.blockSignals(False)

    def _on_welcomed(self, box: WelcomeDialog) -> None:
        self.settings.setValue("welcomed", True)
        self.online_action.setChecked(box.covers.isChecked())
        self.settings.setValue("online_covers", box.covers.isChecked())
        if box.updates:
            self.notices_action.setChecked(box.updates.isChecked())
        self.check_updates()
        self.offer_install()

    def offer_install(self) -> None:
        """La AppImage pregunta una vez si se instala; después, solo al abrir una más nueva que la instalada."""
        if not integration.available() or not integration.pending():
            return
        asked = self.settings.value("install_asked", "")
        if asked == __version__ or (asked and not integration.installed()):
            return
        self.settings.setValue("install_asked", __version__)
        old = integration.installed()
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Plaython")
        box.setText(
            tr("¿Actualizar Plaython {old} a {version}?").format(old=old, version=__version__)
            if old
            else tr("¿Instalar Plaython como aplicación?")
        )
        box.setInformativeText(
            tr("Se cambia la copia instalada por esta.")
            if old
            else tr(
                "Aparecerá en el menú y en «Abrir con…» de tus canciones y vídeos. No pide contraseña y se quita"
                " en el menú Ayuda."
            )
        )
        yes = box.addButton(tr("Actualizar") if old else tr("Instalar"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("Ahora no"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(yes)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        yes.clicked.connect(self.install_app)
        box.open()  # sin bloquear: la canción que se abrió ya está sonando

    def install_app(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            integration.install()
        except OSError as error:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, tr("No se pudo instalar"), str(error))
            return
        QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(tr("Plaython está instalado: búscalo en el menú o en «Abrir con…»"), 8000)

    def uninstall_app(self) -> None:
        if not integration.installed():
            self.statusBar().showMessage(tr("Plaython no está instalado en el sistema"), 6000)
            return
        question = tr("¿Quitar Plaython del sistema? La biblioteca y los ajustes se conservan.")
        if QMessageBox.question(self, tr("Quitar del sistema"), question) != QMessageBox.StandardButton.Yes:
            return
        try:
            integration.uninstall()
        except OSError as error:
            QMessageBox.warning(self, tr("No se pudo quitar"), str(error))
            return
        self.statusBar().showMessage(tr("Plaython ya no está instalado en el sistema"), 6000)

    def set_update_notices(self, on: bool) -> None:
        self.settings.setValue("update_notices", on)

    def check_updates(self, asked: bool = False) -> None:
        """Busca una versión nueva: al pedirlo, o sola una vez al día."""
        if self._update_thread and self._update_thread.isRunning():
            return
        if not asked:
            recent = time.time() - float(self.settings.value("update_checked", 0)) < 24 * 3600
            if updates.channel() == "apt" or not self.settings.value("update_notices", True, type=bool):
                return
            if recent:  # sin conectarse otra vez, recuerda lo que ya se sabía
                self._show_update(self.settings.value("update_found", ""))
                return
        self._update_thread = UpdateThread(self)
        self._update_thread.checked.connect(lambda version: self._on_update_checked(version, asked))
        self._update_thread.start()

    def _on_update_checked(self, version: str, asked: bool) -> None:
        if version:
            self.settings.setValue("update_checked", time.time())
            self.settings.setValue("update_found", version)
            self._show_update(version)
        if asked and not version:
            self.statusBar().showMessage(tr("No se pudo comprobar si hay una versión nueva"), 6000)
        elif asked and not updates.newer(version):
            self.statusBar().showMessage(tr("Tienes la última versión ({version})").format(version=__version__), 6000)

    def _show_update(self, version: str) -> None:
        if updates.newer(version):
            notice = tr("Hay una versión nueva: {version}").format(version=html.escape(version))
            self.version_label.setText(
                f'Plaython {__version__}<br><a style="color:{theme["accent"]}" href="{updates.DOWNLOADS}">{notice}</a>'
            )

    def _show_memory(self) -> None:
        if not self.isMinimized() and (used := memory_in_use()):
            self.memory_label.setText(f"RAM {used} MB")

    def privacy(self) -> None:
        own_updates = updates.channel() != "apt"  # con apt no pregunta nada: avisa el propio sistema
        box = QMessageBox(self)
        box.setWindowTitle(tr("Privacidad"))
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(tr(PRIVACY).format(updates=tr(PRIVACY_UPDATES) if own_updates else ""))
        box.exec()

    def about(self) -> None:
        def link(url: str, text: str) -> str:
            return f'<a style="color:{theme["accent"]}" href="{url}">{text}</a>'

        lines = (
            f"<b>Plaython {__version__}</b>",
            tr("Reproductor de música y vídeo de código abierto."),
            "",
            tr("Hecho por {author}").format(author="<b>Oldtheone</b>")
            + " · "
            + link(AUTHOR, tr("sus otros programas")),
            tr("Web: {link}").format(link=link(WEB, "george0884.github.io/Plaython")),
            tr("Código: {link}").format(link=link(CODE, "github.com/george0884/Plaython")),
            "",
            "© 2026 Oldtheone",
            tr("Software libre con licencia GPL-3.0: úsalo, cámbialo y compártelo."),
            "",
            tr("Funciona gracias a {projects}.").format(projects="mpv, FFmpeg, Qt, PySide6, python-mpv, mutagen"),
            tr("Carátulas de internet: {projects}.").format(projects="MusicBrainz, Cover Art Archive"),
            tr("Letras: {lyrics}. Subtítulos: {subtitles}.").format(lyrics="LRCLIB", subtitles="OpenSubtitles"),
            tr("Radios: {projects}.").format(projects="Radio Browser"),
            link(CREDITS, tr("Créditos y licencias")),
            "",
            "<small>"
            + tr("Dolby, DTS y los demás nombres son marcas de sus propietarios, sin relación con este proyecto.")
            + "</small>",
        )
        box = QMessageBox(self)
        box.setWindowTitle(tr("Acerca de Plaython"))
        box.setIconPixmap(self.windowIcon().pixmap(64))
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText("<br>".join(lines))
        donate = box.addButton(tr("Donar"), QMessageBox.ButtonRole.ActionRole)
        donate.setToolTip(tr("Abre la web, con PayPal, tarjeta o cripto"))
        box.setDefaultButton(box.addButton(tr("Cerrar"), QMessageBox.ButtonRole.RejectRole))
        box.exec()
        if box.clickedButton() is donate:
            QDesktopServices.openUrl(QUrl(DONATE.get(i18n.language, WEB + "en/#donar")))

    # Sesión

    def _restore(self) -> None:
        settings = self.settings
        if geometry := settings.value("geometry"):
            self.restoreGeometry(geometry)
        if sizes := settings.value("splitter"):
            self.splitter.restoreState(sizes)
        self.volume.setValue(min(100, int(settings.value("volume", 70))))  # sin sustos al abrir
        self._on_volume(self.volume.value())
        self.engine.set_equalizer(self._eq)
        self.set_repeat(settings.value("repeat", REPEAT_OFF))
        self._fill_queue()
        self.show_view("songs")
        self._fill_sidebar()

    def restore_session(self) -> None:
        session = json.loads(self.settings.value("session", "{}"))
        session["paths"] = [path for path in session.get("paths", ()) if not path.startswith(f"{SCHEME}://")]
        if session.get("paths"):
            tracks = [self.radio.saved.find(path) or self.library.track(path) for path in session["paths"]]
            self.player.restore(tracks, session["index"], session["position"])
            self.show_library()
        self.set_shuffle(self.settings.value("shuffle", "false") in (True, "true"))

    def _save(self) -> None:
        settings, queue = self.settings, self.player.queue
        self.leave_fullscreen()
        self.leave_floating()
        settings.setValue("geometry", self._normal_geometry if self._mini else self.saveGeometry())
        settings.setValue("splitter", self.splitter.saveState())
        settings.setValue("volume", self.volume.value())
        settings.setValue("repeat", queue.repeat)
        settings.setValue("shuffle", queue.shuffle)
        session = self._session_before if self.player.private_session else self._session()
        settings.setValue("session", json.dumps(session))
        settings.sync()

    def _session(self) -> dict:
        """Lo que se recupera al volver a abrir. Ni lo privado ni los discos, que pueden no estar."""
        queue = self.player.queue
        kept = [i for i, t in enumerate(queue.items) if not t.get("private") and not discs.is_disc(t["path"])]
        here = queue.index in kept
        return {
            "paths": [queue.items[index]["path"] for index in kept],
            "index": kept.index(queue.index) if here else 0,
            "position": self.engine.position if here and not queue.current.get("live") else 0,
        }

    def closeEvent(self, event) -> None:
        if self.engine.closed:
            return
        QApplication.instance().removeEventFilter(self)
        self._save()
        self.player.save_position()
        self.previews.close()
        self._cover_timer.stop()
        if self._cover_thread:
            self._cover_wanted = None
            self._cover_thread.found.disconnect()
            self._cover_thread.finished.disconnect()
            self._cover_thread.wait()
        self.radio.close_thread()
        if self._cast:
            self._cast.close()
        if self._vault_thread:
            self._vault_thread.requestInterruption()
            self._vault_thread.wait()
        if self._disc_thread:
            self._disc_thread.read.disconnect()
            self._disc_thread.wait()
        if self._lyrics_thread:
            self._lyrics_wanted = None
            self._lyrics_thread.found.disconnect()
            self._lyrics_thread.missing.disconnect()
            self._lyrics_thread.finished.disconnect()
            self._lyrics_thread.wait()
        if self._update_thread:
            self._update_thread.checked.disconnect()
            self._update_thread.wait()
        if self._scan:
            self._scan.finished.disconnect()
            self._scan.requestInterruption()
            self._scan.wait()
        self.desktop.inhibit(False)
        for video in (*self.videos, self.visual):
            video.release()
        self.player.leveler.close()
        self.engine.close()
        self.vault.close()
        self.library.close()
        super().closeEvent(event)
