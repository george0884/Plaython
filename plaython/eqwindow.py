"""Ventana del ecualizador: curva, un control por banda, preamplificador y ajustes propios."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from . import equalizer
from .equalizer import BANDS, LIMIT, PRESETS, STEP
from .i18n import N_, decimal, tr
from .widgets import theme

CUSTOM = N_("Personalizado")
GRID = (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000)


def decibels(gain: float) -> str:
    return decimal(f"{gain:+g}").replace("-", "−") if gain else "0"


class Fader(QSlider):
    """Control vertical en pasos de medio decibelio, pintado como el de una mesa de mezclas."""

    CAP = 11  # medio alto del mando

    def __init__(self, name: str, gain: float = 0):
        super().__init__(Qt.Orientation.Vertical)
        self.setRange(round(-LIMIT / STEP), round(LIMIT / STEP))
        self.setPageStep(4)
        self.setValue(round(gain / STEP))
        self.setAccessibleName(name)
        self.setMinimumSize(22, 150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lit = True

    @property
    def gain(self) -> float:
        return self.value() * STEP

    def set_gain(self, gain: float) -> None:
        self.setValue(round(gain / STEP))

    def _y(self, value: float) -> float:
        travel = self.height() - 2 * self.CAP
        return self.CAP + travel * (self.maximum() - value) / (self.maximum() - self.minimum())

    def _follow(self, y: float) -> None:
        travel = self.height() - 2 * self.CAP
        self.setValue(round(self.maximum() - (y - self.CAP) / travel * (self.maximum() - self.minimum())))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._follow(event.position().y())

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._follow(event.position().y())

    def mouseReleaseEvent(self, event) -> None:
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        self.setValue(0)

    def wheelEvent(self, event) -> None:
        steps = event.angleDelta().y()
        if steps:
            self.setValue(self.value() + (1 if steps > 0 else -1))
        event.accept()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle = self.width() / 2
        accent = QColor(theme["accent"] if self.lit else theme["muted"])
        painter.setPen(QPen(QColor(theme["line"]), 1))
        reach = min(9.0, middle - 1)
        for mark in range(self.minimum(), self.maximum() + 1, 6):  # una raya cada 3 dB, más larga en el cero
            size = reach if mark == 0 else reach * 0.6
            y = self._y(mark)
            painter.drawLine(QPointF(middle - size, y), QPointF(middle + size, y))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme["line"]))
        painter.drawRoundedRect(QRectF(middle - 2, self.CAP, 4, self.height() - 2 * self.CAP), 2, 2)
        y, zero = self._y(self.value()), self._y(0)
        painter.setBrush(accent)
        painter.drawRect(QRectF(middle - 2, min(y, zero), 4, abs(y - zero)))
        half = min(9.0, middle - 1.5)
        cap = QRectF(middle - half, y - self.CAP + 1, 2 * half, 2 * self.CAP - 2)
        shade = QLinearGradient(cap.topLeft(), cap.bottomLeft())
        shade.setColorAt(0, QColor(theme["hover"]).lighter(125))
        shade.setColorAt(1, QColor(theme["raised"]))
        painter.setBrush(shade)
        painter.setPen(QPen(accent if self.hasFocus() else QColor(theme["muted"]), 1))
        painter.drawRoundedRect(cap, 4, 4)
        painter.setPen(QPen(accent, 2))
        painter.drawLine(QPointF(cap.left() + 3, y), QPointF(cap.right() - 3, y))


class Curve(QWidget):
    """La respuesta real del ecualizador. Arrastrando sobre ella se dibuja la curva."""

    drawn = Signal(int, float)  # banda, ganancia
    TOP = 15.0  # dB que se ven hacia cada lado

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(170)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip(tr("Arrastra para dibujar la curva"))
        self.gains: list[float] = [0.0] * 31
        self.filters: list[float] = [0.0] * 31
        self.lit = True
        self._last: tuple[int, float] | None = None

    def show_curve(self, gains, filters, lit: bool) -> None:
        self.gains, self.filters, self.lit = list(gains), list(filters), lit
        self.update()

    # Cada banda queda justo encima de su control: las columnas tienen todas el mismo ancho

    def _x(self, freq: float) -> float:
        bands = BANDS[len(self.gains)]
        column = self.width() / len(bands)
        return column / 2 + math.log(freq / bands[0]) / math.log(bands[-1] / bands[0]) * (self.width() - column)

    def _freq(self, x: float) -> float:
        bands = BANDS[len(self.gains)]
        column = self.width() / len(bands)
        return bands[0] * (bands[-1] / bands[0]) ** ((x - column / 2) / (self.width() - column))

    def _y(self, gain: float) -> float:
        return self.height() / 2 * (1 - max(-self.TOP, min(self.TOP, gain)) / self.TOP)

    def _draw_at(self, position) -> None:
        count = len(self.gains)
        band = max(0, min(count - 1, int(position.x() / self.width() * count)))
        gain = equalizer.rounded((1 - position.y() / (self.height() / 2)) * self.TOP)
        first, start = self._last or (band, gain)
        step = 1 if band >= first else -1
        for index in range(first, band + step, step):  # un movimiento rápido se salta bandas: se completan
            part = 1 if band == first else (index - first) / (band - first)
            self.drawn.emit(index, equalizer.rounded(start + (gain - start) * part))
        self._last = (band, gain)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._last = None
            self._draw_at(event.position())

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._draw_at(event.position())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        frame = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(frame, 8, 8)
        painter.setClipPath(shape)
        painter.fillPath(shape, QColor(theme["panel"]))

        small = QFont(self.font())
        small.setPointSizeF(7.5)
        painter.setFont(small)
        grid, muted = QColor(theme["line"]), QColor(theme["muted"])
        faint = QColor(grid)
        faint.setAlpha(120)
        for freq in GRID:
            x = self._x(freq)
            if 0 < x < self.width():
                painter.setPen(QPen(faint, 1))
                painter.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        for gain in (-12, -6, 0, 6, 12):
            y = self._y(gain)
            painter.setPen(QPen(grid if gain == 0 else faint, 1))
            painter.drawLine(QPointF(0, y), QPointF(self.width(), y))
            painter.setPen(muted)
            painter.drawText(QPointF(6, y - 3), decibels(gain) + (" dB" if gain == 12 else ""))

        width = self.width()
        points = max(80, min(260, width // 4))
        places = [width * i / (points - 1) for i in range(points)]
        freqs = [max(10.0, min(23500.0, self._freq(x))) for x in places]
        curve = QPainterPath()
        for i, (x, gain) in enumerate(zip(places, equalizer.response(self.filters, freqs), strict=True)):
            if i:
                curve.lineTo(x, self._y(gain))
            else:
                curve.moveTo(x, self._y(gain))
        accent = QColor(theme["accent"] if self.lit else theme["muted"])
        fill = QPainterPath(curve)
        fill.lineTo(width, self._y(0))
        fill.lineTo(0, self._y(0))
        fill.closeSubpath()
        glow = QLinearGradient(0, 0, 0, self.height())
        strong, soft = QColor(accent), QColor(accent)
        strong.setAlpha(120)
        soft.setAlpha(12)
        glow.setColorAt(0, strong)
        glow.setColorAt(0.5, soft)
        glow.setColorAt(1, strong)
        painter.fillPath(fill, glow)
        painter.setPen(QPen(accent, 2.2))
        painter.drawPath(curve)
        column = width / len(self.gains)
        painter.setBrush(QColor(theme["panel"]))
        painter.setPen(QPen(accent, 1.6))
        for i, gain in enumerate(self.gains):
            painter.drawEllipse(QPointF(column * (i + 0.5), self._y(gain)), 3, 3)
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(grid, 1))
        painter.drawRoundedRect(frame, 8, 8)


class EqualizerDialog(QDialog):
    changed = Signal(dict)

    def __init__(self, state: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Ecualizador"))
        self.state = state
        self._loading = False
        self.faders: list[Fader] = []
        self._values: list[QLabel] = []

        self.on = QCheckBox(tr("Activado"))
        self.on.setToolTip(tr("Apágalo y enciéndelo para comparar con el sonido original"))
        self.on.setChecked(state["on"])
        self.presets = QComboBox()
        self.presets.setMinimumWidth(170)
        self.presets.setAccessibleName(tr("Ajuste"))
        self.save = QPushButton(tr("Guardar…"))
        self.save.setToolTip(tr("Guarda esta curva con un nombre"))
        self.delete = QPushButton(tr("Eliminar"))
        self.count = QComboBox()
        for count in reversed(BANDS):
            self.count.addItem(tr("{count} bandas").format(count=count), count)
        self.count.setCurrentIndex(self.count.findData(len(state["gains"])))
        self.count.setAccessibleName(tr("Cantidad de bandas"))
        reset = QPushButton(tr("Restablecer"))
        reset.setToolTip(tr("Todas las bandas y el preamplificador a cero"))
        top = QHBoxLayout()
        top.setSpacing(8)
        for widget in (self.on, self.presets, self.save, self.delete):
            top.addWidget(widget)
        top.addStretch()
        top.addWidget(self.count)
        top.addWidget(reset)

        self.curve = Curve()
        self.bands = QWidget()
        self._columns = QHBoxLayout(self.bands)
        self._columns.setContentsMargins(0, 0, 0, 0)
        self._columns.setSpacing(0)
        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(self.curve, 3)
        right.addWidget(self.bands, 4)

        self.preamp = Fader(tr("Preamplificador"), state["preamp"])
        self.preamp.setMinimumWidth(56)
        self._preamp_value = self._small(decibels(state["preamp"]))
        left = QVBoxLayout()
        left.setSpacing(4)
        left.addWidget(self._small(tr("Preamp"), "eqname"))
        left.addWidget(self._preamp_value)
        left.addWidget(self.preamp, 1)
        left.addWidget(self._small("dB", "eqname"))
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addLayout(left)
        body.addLayout(right, 1)

        self.auto = QCheckBox(tr("Evitar distorsión"))
        self.auto.setToolTip(tr("Baja el volumen justo lo que sube la curva"))
        self.auto.setChecked(state["auto"])
        self.level = QLabel()
        self.level.setObjectName("eqname")
        hint = QLabel(tr("Doble clic en un control: a cero"))
        hint.setObjectName("eqname")
        bottom = QHBoxLayout()
        bottom.addWidget(self.auto)
        bottom.addWidget(self.level)
        bottom.addStretch()
        bottom.addWidget(hint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(12)
        layout.addLayout(top)
        layout.addLayout(body, 1)
        layout.addLayout(bottom)

        # Al arrastrar llegan muchos cambios seguidos: el sonido se ajusta como mucho 20 veces por segundo
        self._timer = QTimer(self, singleShot=True, interval=50)
        self._timer.timeout.connect(lambda: self.changed.emit(self.state))
        self._build_bands()
        self._fill_presets()
        self._refresh()
        self.resize(1080, 560)

        self.on.toggled.connect(self._on_option)
        self.auto.toggled.connect(self._on_option)
        self.preamp.valueChanged.connect(self._on_option)
        self.curve.drawn.connect(lambda band, gain: self.faders[band].set_gain(gain))
        self.presets.activated.connect(lambda _: self._apply_preset(self.presets.currentData()))
        self.count.activated.connect(lambda _: self.set_count(self.count.currentData()))
        self.save.clicked.connect(self._save)
        self.delete.clicked.connect(self._delete)
        reset.clicked.connect(self.reset)

    @staticmethod
    def _small(text: str, name: str = "eqvalue") -> QLabel:
        label = QLabel(text)
        label.setObjectName(name)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumWidth(1)  # con 31 bandas manda el ancho de la columna, no el del texto
        return label

    def _build_bands(self) -> None:
        while item := self._columns.takeAt(0):
            item.widget().deleteLater()
        self.faders, self._values = [], []
        for freq, gain in zip(BANDS[len(self.state["gains"])], self.state["gains"], strict=True):
            name = equalizer.label(freq)
            fader = Fader(f"{name} Hz", gain)
            fader.setToolTip(f"{name}Hz" if name.endswith("k") else f"{name} Hz")
            value = self._small(decibels(gain))
            column = QWidget()
            box = QVBoxLayout(column)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(4)
            box.addWidget(value)
            box.addWidget(fader, 1)
            box.addWidget(self._small(name, "eqname"))
            self._columns.addWidget(column, 1)
            fader.valueChanged.connect(self._on_band)
            self.faders.append(fader)
            self._values.append(value)

    def _on_band(self) -> None:
        if not self._loading:
            self.state["gains"] = [fader.gain for fader in self.faders]
            self._changed()

    def _on_option(self) -> None:
        self.state["on"] = self.on.isChecked()
        self.state["auto"] = self.auto.isChecked()
        self.state["preamp"] = self.preamp.gain
        self._changed()

    def _changed(self) -> None:
        self._refresh()
        if not self._timer.isActive():
            self._timer.start()

    def _refresh(self) -> None:
        """Pone al día la curva, los números y el nombre del ajuste."""
        gains, lit = self.state["gains"], self.state["on"]
        filters = equalizer.design(gains)
        self.curve.show_curve(gains, filters, lit)
        for fader, value, gain in zip(self.faders, self._values, gains, strict=True):
            value.setText(decibels(gain))
            fader.lit = lit
            fader.update()
        self.preamp.lit = lit
        self.preamp.update()
        self._preamp_value.setText(decibels(self.state["preamp"]))
        level = equalizer.volume(self.state, filters) if lit else 0.0
        self.level.setText(tr("Volumen previo: {gain} dB").format(gain=decibels(round(level, 1) + 0.0)))
        own = self.state["presets"]
        name = next((n for n in PRESETS if equalizer.preset(n, len(gains)) == gains), None)
        name = name or next((n for n, g in own.items() if equalizer.convert(g, len(gains)) == gains), CUSTOM)
        self.presets.setCurrentIndex(self.presets.findData(name))
        self.delete.setEnabled(name in own)

    def _fill_presets(self) -> None:
        self.presets.clear()
        for name in PRESETS:
            self.presets.addItem(tr(name), name)
        if self.state["presets"]:
            self.presets.insertSeparator(self.presets.count())
            for name in sorted(self.state["presets"], key=str.casefold):
                self.presets.addItem(name, name)
        self.presets.insertSeparator(self.presets.count())
        self.presets.addItem(tr(CUSTOM), CUSTOM)

    def _set_gains(self, gains) -> None:
        self.state["gains"] = list(gains)
        self._loading = True
        for fader, gain in zip(self.faders, gains, strict=True):
            fader.set_gain(gain)
        self._loading = False
        self._changed()

    def _apply_preset(self, name: str) -> None:
        count = len(self.faders)
        if name in PRESETS:
            self._set_gains(equalizer.preset(name, count))
        elif name in self.state["presets"]:
            self._set_gains(equalizer.convert(self.state["presets"][name], count))
        else:
            self._refresh()

    def set_count(self, count: int) -> None:
        """Cambia la cantidad de bandas y conserva la forma de la curva."""
        if count != len(self.faders):
            self.state["gains"] = equalizer.convert(self.state["gains"], count)
            self.count.setCurrentIndex(self.count.findData(count))
            self._build_bands()
            self._changed()

    def reset(self) -> None:
        self.preamp.setValue(0)
        self._set_gains([0.0] * len(self.faders))

    def _save(self) -> None:
        name, accepted = QInputDialog.getText(self, tr("Guardar ajuste"), tr("Nombre:"))
        name = name.strip()
        if accepted and name:
            self.save_preset(name)

    def save_preset(self, name: str) -> None:
        if name in {text for own in (*PRESETS, CUSTOM) for text in (own, tr(own))}:
            QMessageBox.warning(self, tr("Nombre ocupado"), tr("Ese nombre es de un ajuste incluido. Elige otro."))
            return
        self.state["presets"][name] = list(self.state["gains"])
        self._fill_presets()
        self._changed()

    def _delete(self) -> None:
        name = self.presets.currentData()
        if self.state["presets"].pop(name, None) is not None:
            self._fill_presets()
            self._changed()
