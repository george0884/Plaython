"""Piezas de la interfaz: iconos, vídeo, controles y modelo de pistas."""

import mpv
from PySide6.QtCore import QAbstractTableModel, QByteArray, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QOpenGLContext, QPainter, QPixmap
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QSlider, QStyle, QStyleOptionSlider, QToolButton, QWidget

from .library import matches
from .media import format_time

STYLE = """
* { font-size: 10pt; }
QWidget { background: @base; color: @text; }
QMenuBar, QStatusBar { background: @frame; }
QMenu { background: @raised; border: 1px solid @line; }
QMenu::item { padding: 5px 26px; }
QMenu::item:selected, QMenuBar::item:selected { background: @select; }
QMenu::item:disabled { color: @muted; }
QMenu::separator { height: 1px; background: @line; margin: 4px 8px; }
QTreeWidget, QListWidget, QTableView { background: @panel; border: none; outline: 0;
    alternate-background-color: @stripe; selection-background-color: @select; selection-color: @seltext; }
QTreeWidget::item { padding: 5px 2px; }
QLabel#memory { background: transparent; color: @muted; font-size: 8pt; padding: 0 10px; }
QLabel#version { background: @panel; color: @muted; font-size: 8pt; padding: 4px 10px 6px; }
QLabel#sound { color: @accent; border: 1px solid @accent; border-radius: 4px; font-size: 7pt; padding: 0 4px; }
QLabel#quality { color: @muted; font-size: 7pt; }
QLabel#eqvalue { font-size: 7.5pt; }
QLabel#eqname { color: @muted; font-size: 7.5pt; }
QTreeWidget::item:selected, QListWidget::item:selected { background: @select; color: @seltext; }
QHeaderView::section { background: @raised; color: @muted; border: none; padding: 6px; }
QLineEdit, QComboBox { background: @raised; border: 1px solid @line; border-radius: 5px; padding: 5px 8px; }
QLineEdit:focus { border-color: @accent; }
QPushButton { background: @raised; border: 1px solid @line; border-radius: 5px; padding: 6px 12px; }
QPushButton:hover { background: @hover; }
QPushButton:disabled { color: @handle; }
QCheckBox { spacing: 7px; }
QCheckBox::indicator { width: 13px; height: 13px; border: 1px solid @muted; border-radius: 4px; background: @raised; }
QCheckBox::indicator:hover { border-color: @accent; }
QCheckBox::indicator:checked { background: @accent; border-color: @accent; }
QToolButton { border: none; border-radius: 5px; padding: 5px; background: transparent; }
QToolButton:hover { background: @hover; }
QToolButton#sound { background: @raised; border: 1px solid @line; border-radius: 9px; padding: 2px 8px;
    font-size: 8pt; font-weight: 600; }
QToolButton#sound:hover { border-color: @accent; }
QToolButton#sound[state="set"] { color: @accent; border-color: @accent; }
QToolButton#sound[state="playing"] { color: @base; background: @accent; border-color: @accent; }
QToolButton#sound::menu-indicator { image: none; width: 0; }
QSplitter::handle { background: @frame; }
QSlider::groove:horizontal { height: 5px; background: @line; border-radius: 2px; }
QSlider::sub-page:horizontal { background: @accent; border-radius: 2px; }
QSlider::handle:horizontal { width: 13px; margin: -4px 0; border-radius: 6px; background: @knob; }
QSlider::groove:vertical { width: 5px; background: @line; border-radius: 2px; }
QSlider::add-page:vertical { background: @accent; border-radius: 2px; }
QSlider::handle:vertical { height: 13px; margin: 0 -4px; border-radius: 6px; background: @knob; }
QScrollBar:vertical { background: transparent; width: 11px; }
QScrollBar::handle:vertical { background: @handle; border-radius: 5px; min-height: 28px; }
QScrollBar:horizontal { background: transparent; height: 11px; }
QScrollBar::handle:horizontal { background: @handle; border-radius: 5px; min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
"""

THEMES = {
    "Noche": dict(
        base="#14181f",
        panel="#171c24",
        stripe="#1a2029",
        frame="#0f1217",
        raised="#1f2630",
        line="#2f3a48",
        hover="#2c3847",
        handle="#334050",
        text="#dfe6ee",
        muted="#9fb0c3",
        accent="#3aa0ff",
        select="#26415e",
        seltext="#ffffff",
        knob="#ffffff",
    ),
    "Clásico": dict(
        base="#23233a",
        panel="#000000",
        stripe="#0a0a0a",
        frame="#1a1a2c",
        raised="#33334f",
        line="#50506e",
        hover="#45456a",
        handle="#50506e",
        text="#00e200",
        muted="#a5a5c0",
        accent="#f0a800",
        select="#0000c6",
        seltext="#ffffff",
        knob="#c8c8d8",
    ),
    "Claro": dict(
        base="#f4f6f9",
        panel="#ffffff",
        stripe="#f6f8fb",
        frame="#e6ebf1",
        raised="#ffffff",
        line="#c5ced9",
        hover="#dde5ee",
        handle="#b4bfcc",
        text="#1c242e",
        muted="#5a6878",
        accent="#1573d1",
        select="#cfe3f8",
        seltext="#0c1a2a",
        knob="#1573d1",
    ),
}
theme = dict(THEMES["Noche"])  # colores en uso


def stylesheet(name: str) -> str:
    """Activa un tema y devuelve su hoja de estilo."""
    theme.update(THEMES[name])
    style = STYLE
    for key in sorted(theme, key=len, reverse=True):
        style = style.replace(f"@{key}", theme[key])
    return style


_SHAPES = {
    "play": '<path d="M7 4l13 8-13 8z"/>',
    "pause": '<path d="M6 4h4v16H6zM14 4h4v16h-4z"/>',
    "stop": '<path d="M5 5h14v14H5z"/>',
    "next": '<path d="M5 5l10 7-10 7zM16 5h3v14h-3z"/>',
    "previous": '<path d="M19 5L9 12l10 7zM5 5h3v14H5z"/>',
    "shuffle": '<g fill="none" stroke="C" stroke-width="2"><path d="M3 7h4l9 10h4M3 17h4l3-3.3M13 10l3-3h4"/>'
    '<path d="M18 4l3 3-3 3M18 14l3 3-3 3"/></g>',
    "repeat": '<g fill="none" stroke="C" stroke-width="2"><path d="M4 12V9a2 2 0 0 1 2-2h13M20 12v3a2 2 0 0 1-2 2H5"/>'
    '<path d="M16 4l3 3-3 3M8 14l-3 3 3 3"/></g>',
    "one": '<g fill="none" stroke="C" stroke-width="2"><path d="M4 12V9a2 2 0 0 1 2-2h13M20 12v3a2 2 0 0 1-2 2H5"/>'
    '<path d="M16 4l3 3-3 3M8 14l-3 3 3 3"/></g><path d="M11.2 9.5h1.8v5h-1.8z"/>',
    "volume": '<path d="M3 9h4l5-4v14l-5-4H3z"/><path d="M15 9q3 3 0 6M17.5 6.5q5.5 5.5 0 11" fill="none"'
    ' stroke="C" stroke-width="2"/>',
    "muted": '<path d="M3 9h4l5-4v14l-5-4H3z"/><path d="M15 9l6 6M21 9l-6 6" stroke="C" stroke-width="2"/>',
    "fullscreen": '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" fill="none" stroke="C" stroke-width="2"/>',
    "equalizer": '<path d="M5 4v16M12 4v16M19 4v16" stroke="C" stroke-width="2"/>'
    '<circle cx="5" cy="15" r="3"/><circle cx="12" cy="8" r="3"/><circle cx="19" cy="13" r="3"/>',
    "visualization": '<path d="M2 11h2v2H2zM6 8h2v8H6zM10 4h2v16h-2zM14 7h2v10h-2zM18 10h2v4h-2z"/>',
    "queue": '<path d="M3 5h18v2H3zM3 11h11v2H3zM3 17h11v2H3zM17 11l5 4-5 4z"/>',
    "mini": '<path d="M3 5h18v14H3z" fill="none" stroke="C" stroke-width="2"/><path d="M11 12h8v5h-8z"/>',
    "forward": '<path d="M10 5l7 7-7 7" fill="none" stroke="C" stroke-width="2.5"/>',
    "expand": '<path d="M7 10l5-5 5 5M7 14l5 5 5-5" fill="none" stroke="C" stroke-width="2"/>',
    "back": '<path d="M14 5l-7 7 7 7" fill="none" stroke="C" stroke-width="2.5"/>',
}


def icon(name: str, active: bool = False) -> QIcon:
    color = theme["accent" if active else "text"]
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{color}">{_SHAPES[name]}</svg>'
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.replace('"C"', f'"{color}"').encode())).render(painter)
    painter.end()
    return QIcon(pixmap)


def tool_button(name: str, tip: str, size: int = 20) -> QToolButton:
    button = QToolButton()
    button.setIcon(icon(name))
    button.setProperty("icon_name", name)
    button.setIconSize(QSize(size, size))
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return button


def sound_button(text: str, tip: str) -> QToolButton:
    """Botón con texto para los ajustes de sonido; mark_button() lo ilumina."""
    button = QToolButton(objectName="sound")
    button.setText(text)
    button.setToolTip(tip)
    button.setAccessibleName(tip)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    return button


def mark_button(button: QToolButton, state: str, tip: str) -> None:
    """'set' si el ajuste está activado, 'playing' si lo usa la pista que suena, o vacío."""
    button.setToolTip(tip)
    if button.property("state") != state:
        button.setProperty("state", state)
        button.style().unpolish(button)
        button.style().polish(button)


def placeholder_cover(text: str, size: int) -> QPixmap:
    """Carátula de relleno con la inicial, siempre del mismo color para el mismo texto."""
    hue = sum(ord(char) * 7 for char in text) % 360
    pixmap = QPixmap(size, size)
    painter = QPainter(pixmap)
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0, QColor.fromHsv(hue, 130, 130))
    gradient.setColorAt(1, QColor.fromHsv((hue + 40) % 360, 160, 70))
    painter.fillRect(pixmap.rect(), gradient)
    painter.setPen(QColor(255, 255, 255, 200))
    font = QFont()
    font.setPixelSize(size // 2)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, (text.strip()[:1] or "♪").upper())
    painter.end()
    return pixmap


def cover_pixmap(data: bytes | None, text: str, size: int) -> QPixmap:
    pixmap = QPixmap()
    if not data or not pixmap.loadFromData(data):
        return placeholder_cover(text, size)
    return pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


class VideoWidget(QOpenGLWidget):
    """Superficie donde mpv dibuja los vídeos y las visualizaciones."""

    double_clicked = Signal()
    clicked = Signal()
    _frame_ready = Signal()

    def __init__(self, player: mpv.MPV, parent=None):
        super().__init__(parent)
        self._mpv = player
        self._context = None
        self._get_address = mpv.MpvGlGetProcAddressFn(self._proc_address)
        self._frame_ready.connect(self.update)
        self.setMouseTracking(True)
        self.setMinimumSize(160, 90)

    @staticmethod
    def _proc_address(_, name: bytes) -> int:
        context = QOpenGLContext.currentContext()
        return int(context.getProcAddress(QByteArray(name)) or 0) if context else 0

    def prepare(self) -> None:
        """Crea el contexto aunque el widget esté oculto; mpv lo exige antes de abrir un vídeo."""
        if self._context is None:
            self.grabFramebuffer()

    def initializeGL(self) -> None:
        self.release()
        renderer = str(self.context().functions().glGetString(0x1F01)).lower()  # GL_RENDERER
        if "llvmpipe" in renderer or "softpipe" in renderer:
            # Sin aceleración gráfica el escalado fino de mpv es lento y deja la imagen en negro.
            for option in ("scale", "dscale", "cscale"):
                self._mpv[option] = "bilinear"
        self._context = mpv.MpvRenderContext(
            self._mpv, "opengl", opengl_init_params={"get_proc_address": self._get_address}
        )
        self._context.update_cb = self._frame_ready.emit
        self.context().aboutToBeDestroyed.connect(self.release)

    def paintGL(self) -> None:
        if self._context:
            ratio = self.devicePixelRatioF()
            size = {"w": round(self.width() * ratio), "h": round(self.height() * ratio)}
            self._context.render(flip_y=True, opengl_fbo={**size, "fbo": self.defaultFramebufferObject()})

    def release(self) -> None:
        if self._context:
            self.makeCurrent()
            self._context.free()
            self._context = None
            self.doneCurrent()

    def mouseDoubleClickEvent(self, event) -> None:
        self.double_clicked.emit()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


class ClickLabel(QLabel):
    """Etiqueta que se puede pulsar, como la carátula pequeña."""

    clicked = Signal()

    def __init__(self, tip: str, parent=None):
        super().__init__(parent)
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()


class CoverWidget(QWidget):
    """Carátula grande con los datos de la pista, para la música."""

    double_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._title = self._detail = ""
        self.setMouseTracking(True)

    def show_track(self, track: dict | None, data: bytes | None) -> None:
        self._title = track["title"] if track else "Plaython"
        parts = (track["artist"], track["album"]) if track else ("Elige algo para reproducir",)
        self._detail = "  ·  ".join(part for part in parts if part)
        self._pixmap = cover_pixmap(data, (track["album"] or track["title"]) if track else "♪", 600)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#0b0e12"))
        side = max(60, min(self.width() - 60, self.height() - 150, 600))
        picture = self._pixmap.size().scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio)
        top = (self.height() - side - 90) // 2
        painter.drawPixmap(
            (self.width() - picture.width()) // 2,
            top + (side - picture.height()) // 2,
            picture.width(),
            picture.height(),
            self._pixmap,
        )
        width = self.width() - 40
        for text, size, y, color in (
            (self._title, 22, top + side + 20, "white"),
            (self._detail, 14, top + side + 56, "#9fb0c3"),
        ):
            font = QFont(self.font())
            font.setPixelSize(size)
            painter.setFont(font)
            painter.setPen(QColor(color))
            line = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width)
            painter.drawText(QRectF(20, y, width, 32), Qt.AlignmentFlag.AlignCenter, line)

    def mouseDoubleClickEvent(self, event) -> None:
        self.double_clicked.emit()


class ClickSlider(QSlider):
    """Barra que salta al punto donde se hace clic."""

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def value_at(self, x: float) -> int:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self
        )
        span = self.width() - handle.width()
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), round(x - handle.width() / 2), span)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.setSliderPosition(self.value_at(event.position().x()))

    def mouseMoveEvent(self, event) -> None:
        if self.isSliderDown():
            self.setSliderPosition(self.value_at(event.position().x()))
        else:
            self.setToolTip(format_time(self.value_at(event.position().x()) / 1000))

    def mouseReleaseEvent(self, event) -> None:
        self.setSliderDown(False)


class TrackModel(QAbstractTableModel):
    COLUMNS = (
        ("♥", "favorite"),
        ("Título", "title"),
        ("Artista", "artist"),
        ("Álbum", "album"),
        ("Género", "genre"),
        ("Año", "year"),
        ("Duración", "duration"),
        ("Veces", "plays"),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all: list[dict] = []
        self.rows: list[dict] = []
        self._query = ""
        self._sort: tuple[str, bool] | None = None
        self.playing_path = ""

    def set_tracks(self, tracks: list[dict]) -> None:
        self._all = tracks
        self._refresh()

    def set_query(self, query: str) -> None:
        self._query = query
        self._refresh()

    def sort(self, column: int, order=Qt.SortOrder.AscendingOrder) -> None:
        self._sort = (self.COLUMNS[column][1], order == Qt.SortOrder.DescendingOrder) if column >= 0 else None
        self._refresh()

    def _refresh(self) -> None:
        self.beginResetModel()
        self.rows = [t for t in self._all if matches(t, self._query)] if self._query else list(self._all)
        if self._sort:
            field, descending = self._sort
            self.rows.sort(
                key=lambda t: t[field].casefold() if isinstance(t[field], str) else t[field] or 0,
                reverse=descending,
            )
        self.endResetModel()

    def set_playing(self, path: str) -> None:
        self.playing_path = path
        self.repaint_all()

    def repaint_all(self) -> None:
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, len(self.COLUMNS) - 1))

    def rowCount(self, parent=None) -> int:
        return 0 if parent and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None) -> int:
        return 0 if parent and parent.isValid() else len(self.COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.COLUMNS[section][0]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        track = self.rows[index.row()]
        field = self.COLUMNS[index.column()][1]
        if role == Qt.ItemDataRole.DisplayRole:
            if field == "favorite":
                return "♥" if track["favorite"] else "♡"
            if field == "duration":
                return format_time(track["duration"]) if track["duration"] else ""
            return str(track[field] or "")
        if role == Qt.ItemDataRole.ForegroundRole:
            if track["path"] == self.playing_path or (field == "favorite" and track["favorite"]):
                return QColor(theme["accent"])
        if role == Qt.ItemDataRole.TextAlignmentRole and field in ("favorite", "year", "duration", "plays"):
            return Qt.AlignmentFlag.AlignCenter
        if role == Qt.ItemDataRole.ToolTipRole and field == "title":
            return track["path"]
        return None
