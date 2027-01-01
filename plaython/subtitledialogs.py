"""Ventanas de los subtítulos: su aspecto y la búsqueda en internet."""

import json
import webbrowser

from PySide6.QtCore import QRectF, QSettings, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFontComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from . import i18n, subtitles
from .i18n import N_, tr
from .widgets import theme

ROLE = Qt.ItemDataRole.UserRole
STYLE = {
    "font": "",  # vacía: la de mpv
    "scale": 10,  # décimas
    "pos": 100,
    "bold": False,
    "color": "#ffffff",
    "border": "#000000",
    "width": 30,  # décimas
    "box": False,
    "force": False,
}


def read_style(text: str) -> dict:
    """El aspecto guardado; lo que falte o no valga, como viene."""
    try:
        saved = json.loads(text or "{}")
    except ValueError:
        saved = {}
    style = dict(STYLE)
    if isinstance(saved, dict):
        style.update({k: v for k, v in saved.items() if k in STYLE and type(v) is type(STYLE[k])})
    for name in ("color", "border"):
        if not QColor(style[name]).isValid():
            style[name] = STYLE[name]
    return style


def mpv_style(style: dict, ass_default: str = "yes") -> dict:
    """Las opciones de mpv. Algunas cambiaron de nombre en la 0.38: van los dos."""
    border, box = style["border"], style["box"]
    return {
        "sub-font": style["font"] or "sans-serif",
        "sub-scale": style["scale"] / 10,
        "sub-pos": style["pos"],
        "sub-bold": style["bold"],
        "sub-color": style["color"],
        "sub-border-color": border,
        "sub-outline-color": border,
        "sub-border-size": style["width"] / 10,
        "sub-outline-size": style["width"] / 10,
        "sub-back-color": f"#B0{QColor(border).name()[1:]}" if box else "#00000000",
        "sub-border-style": "background-box" if box else "outline-and-shadow",
        "sub-ass-override": "force" if style["force"] else ass_default,
    }


class _Sample(QWidget):
    """Una frase de muestra, para ver el aspecto sin tener un vídeo abierto."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.style_now = dict(STYLE)

    def paintEvent(self, _event) -> None:
        style, painter = self.style_now, QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        sky = QLinearGradient(0, 0, 0, self.height())
        for stop, color in ((0, "#37426b"), (0.6, "#b5675a"), (1, "#4a3547")):
            sky.setColorAt(stop, QColor(color))
        painter.fillRect(self.rect(), sky)
        font = QFont(style["font"]) if style["font"] else QFont(self.font())
        font.setPixelSize(max(8, round(2.4 * style["scale"])))
        font.setBold(style["bold"])
        text, metrics = tr("Así se ven los subtítulos"), QFontMetricsF(font)
        x = (self.width() - metrics.horizontalAdvance(text)) / 2
        y = (self.height() + metrics.ascent() - metrics.descent()) / 2
        if style["box"]:
            back = QColor(style["border"])
            back.setAlpha(176)
            area = QRectF(x - 8, y - metrics.ascent() - 3, metrics.horizontalAdvance(text) + 16, metrics.height() + 6)
            painter.fillRect(area, back)
        path = QPainterPath()
        path.addText(x, y, font, text)
        if style["width"] and not style["box"]:
            pen = QPen(QColor(style["border"]), style["width"] / 10 * style["scale"] / 10)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.strokePath(path, pen)
        painter.fillPath(path, QColor(style["color"]))


class SubtitleStyleDialog(QDialog):
    """Letra, tamaño, color y borde. Se ve al momento y se recuerda."""

    changed = Signal(dict)

    def __init__(self, style: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Aspecto de los subtítulos"))
        self.setMinimumWidth(460)
        self.style_now = dict(style)
        self.sample = _Sample()
        self.font_box = QFontComboBox()
        self.font_box.setEditable(False)
        self.default_font = QCheckBox(tr("La de siempre"))
        row = QHBoxLayout()
        row.addWidget(self.font_box, 1)
        row.addWidget(self.default_font)
        form = QFormLayout()
        form.addRow(tr("Letra"), row)
        self.sliders, self.numbers = {}, {}
        for name, label, low, high, divisor in (
            ("scale", N_("Tamaño"), 5, 30, 10),
            ("width", N_("Grosor del borde"), 0, 80, 10),
            ("pos", N_("Altura en la imagen"), 0, 100, 1),
        ):
            slider, number = QSlider(Qt.Orientation.Horizontal), QLabel()
            slider.setRange(low, high)
            slider.setAccessibleName(tr(label))
            number.setMinimumWidth(36)
            slider.valueChanged.connect(lambda v, n=name, d=divisor: self._on_slider(n, v, d))
            line = QHBoxLayout()
            line.addWidget(slider)
            line.addWidget(number)
            form.addRow(tr(label), line)
            self.sliders[name], self.numbers[name] = slider, (number, divisor)
        self.colors = {}
        line = QHBoxLayout()
        for name, label in (("color", N_("Color de la letra…")), ("border", N_("Color del borde…"))):
            button = QPushButton(tr(label))
            button.clicked.connect(lambda _=False, n=name: self._pick(n))
            line.addWidget(button)
            self.colors[name] = button
        form.addRow(tr("Color"), line)
        self.checks = {}
        for name, label in (
            ("bold", N_("Negrita")),
            ("box", N_("Sobre un fondo, en vez del borde")),
            ("force", N_("Usar este aspecto aunque los subtítulos traigan el suyo")),
        ):
            check = QCheckBox(tr(label))
            check.toggled.connect(lambda on, n=name: self._set(n, on))
            form.addRow("", check)
            self.checks[name] = check
        self.font_box.currentFontChanged.connect(lambda font: self._set("font", font.family()))
        self.default_font.toggled.connect(self._on_default_font)
        reset = QPushButton(tr("Restablecer"))
        reset.clicked.connect(self.reset)
        layout = QVBoxLayout(self)
        layout.addWidget(self.sample)
        layout.addLayout(form)
        layout.addWidget(reset, alignment=Qt.AlignmentFlag.AlignRight)
        self._show()

    def _show(self) -> None:
        """Pone los controles como está el aspecto, sin avisar de cada uno."""
        style = self.style_now
        widgets = (self.font_box, self.default_font, *self.sliders.values(), *self.checks.values())
        for widget in widgets:
            widget.blockSignals(True)
        self.default_font.setChecked(not style["font"])
        self.font_box.setEnabled(bool(style["font"]))
        if style["font"]:
            self.font_box.setCurrentFont(QFont(style["font"]))
        for name, slider in self.sliders.items():
            slider.setValue(style[name])
        for name, check in self.checks.items():
            check.setChecked(style[name])
        for widget in widgets:
            widget.blockSignals(False)
        self._refresh()

    def _refresh(self) -> None:
        for name, (number, divisor) in self.numbers.items():
            number.setText(f"{self.style_now[name] / divisor:g}")
        for name, button in self.colors.items():
            color = QColor(self.style_now[name])
            ink = "#000000" if color.lightness() > 128 else "#ffffff"
            button.setStyleSheet(f"background: {color.name()}; color: {ink};")
        self.sliders["width"].setEnabled(not self.style_now["box"])
        self.sample.style_now = self.style_now
        self.sample.update()

    def _set(self, name: str, value) -> None:
        self.style_now[name] = value
        self._refresh()
        self.changed.emit(dict(self.style_now))

    def _on_slider(self, name: str, value: int, _divisor: int) -> None:
        self._set(name, value)

    def _on_default_font(self, on: bool) -> None:
        self.font_box.setEnabled(not on)
        self._set("font", "" if on else self.font_box.currentFont().family())

    def _pick(self, name: str) -> None:
        color = QColorDialog.getColor(QColor(self.style_now[name]), self, self.colors[name].text().rstrip("…"))
        if color.isValid():
            self._set(name, color.name())

    def reset(self) -> None:
        self.style_now = dict(STYLE)
        self._show()
        self.changed.emit(dict(self.style_now))


class _Job(QThread):
    """Una consulta a OpenSubtitles sin congelar la ventana."""

    done = Signal(object)
    failed = Signal(str)

    def __init__(self, work, parent=None):
        super().__init__(parent)
        self._work = work

    def run(self) -> None:
        try:
            self.done.emit(self._work())
        except subtitles.SubtitleError as error:
            self.failed.emit(str(error))


class SubtitleSearchDialog(QDialog):
    """Busca el subtítulo del vídeo abierto, lo baja y lo carga."""

    downloaded = Signal(str)  # ruta del archivo

    def __init__(self, video: str, folder: str, settings: QSettings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Buscar subtítulos en internet"))
        self.resize(560, 480)
        self.video, self.folder, self.settings = video, folder, settings
        self._job: _Job | None = None
        self._client: subtitles.Client | None = None
        self.query = QLineEdit(subtitles.guess_title(video))
        self.language = QComboBox()
        for code, name in subtitles.LANGUAGES.items():
            self.language.addItem(tr(name), code)
        saved = settings.value("subtitle_language", "") or i18n.language
        self.language.setCurrentIndex(max(0, self.language.findData(saved)))
        self.search_button = QPushButton(tr("Buscar"))
        self.search_button.setDefault(True)
        row = QHBoxLayout()
        row.addWidget(self.query, 1)
        row.addWidget(self.language)
        row.addWidget(self.search_button)
        self.key = QLineEdit(settings.value("opensubtitles_key", ""))
        self.user = QLineEdit(settings.value("opensubtitles_user", ""))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText(tr("No se guarda"))
        account = QFormLayout()
        self._own_key = not subtitles.APP_KEY
        if self._own_key:
            account.addRow(tr("Clave de API"), self.key)
        account.addRow(tr("Usuario (opcional)"), self.user)
        account.addRow(tr("Contraseña"), self.password)
        self.results = QListWidget()
        self.load_button = QPushButton(tr("Descargar y usar"))
        self.load_button.setEnabled(False)
        link = f'<a style="color:{theme["accent"]}" href="{subtitles.SITE}">opensubtitles.com</a>'
        text = tr("Envía el título y una huella del archivo a {link}. El vídeo no se envía.")
        if self._own_key:
            text += " " + tr("Ese servicio pide una clave de API, que es gratis: se crea ahí, en tu cuenta.")
        note = QLabel(text.format(link=link))
        note.setWordWrap(True)
        note.linkActivated.connect(webbrowser.open)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(note)
        layout.addLayout(row)
        layout.addWidget(self.results, 1)
        layout.addLayout(account)
        layout.addWidget(self.status)
        layout.addWidget(self.load_button, alignment=Qt.AlignmentFlag.AlignRight)
        self.search_button.clicked.connect(self.search)
        self.load_button.clicked.connect(self.load)
        self.results.itemDoubleClicked.connect(lambda _: self.load())
        self.results.currentRowChanged.connect(lambda row: self.load_button.setEnabled(row >= 0 and not self._job))

    def _run(self, work, done) -> None:
        self._job = _Job(work, self)
        self.search_button.setEnabled(False)
        self.load_button.setEnabled(False)
        self._job.done.connect(done)
        self._job.failed.connect(self.status.setText)
        self._job.finished.connect(self._on_finished)
        self._job.start()

    def _on_finished(self) -> None:
        self._job = None
        self.search_button.setEnabled(True)
        self.load_button.setEnabled(self.results.currentRow() >= 0)

    def _connection(self) -> subtitles.Client:
        key, user = self.key.text().strip(), self.user.text().strip()
        self.settings.setValue("opensubtitles_key", key)
        self.settings.setValue("opensubtitles_user", user)
        self._client = subtitles.Client(key)
        return self._client

    def search(self) -> None:
        if self._job:
            return
        if self._own_key and not self.key.text().strip():
            self.status.setText(tr("Falta la clave de API."))
            self.key.setFocus()
            return
        language, query = self.language.currentData(), self.query.text().strip()
        self.settings.setValue("subtitle_language", language)
        client = self._connection()
        self.results.clear()
        self.status.setText(tr("Buscando…"))
        self._run(lambda: client.search(query, language, subtitles.movie_hash(self.video)), self._show)

    def _show(self, found: list[dict]) -> None:
        for entry in found:
            mark = "★ " if entry["exact"] else ""
            item = QListWidgetItem(f"{mark}{entry['name']}   ({entry['downloads']})", self.results)
            item.setData(ROLE, entry)
            if entry["exact"]:
                item.setToolTip(tr("Hecho para este mismo archivo"))
        if found:
            self.results.setCurrentRow(0)
            self.status.setText(
                tr("{count} encontrados. Con ★, los hechos para este mismo archivo.").format(count=len(found))
            )
        else:
            self.status.setText(tr("No hay ninguno con ese título. Prueba con menos palabras."))

    def load(self) -> None:
        item = self.results.currentItem()
        if self._job or not item:
            return
        entry, user, password = item.data(ROLE), self.user.text().strip(), self.password.text()
        client = self._client

        def work() -> str:
            if user and password:
                client.login(user, password)
            data = client.download(entry["file"])
            return str(subtitles.save(self.video, self.language_code, data, self.folder))

        self.language_code = entry["language"]
        self.status.setText(tr("Descargando…"))
        self._run(work, self._on_downloaded)

    def _on_downloaded(self, path: str) -> None:
        self.status.setText(tr("Listo: {path}").format(path=path))
        self.downloaded.emit(path)

    def done(self, result: int) -> None:
        if self._job:
            self._job.wait()
        super().done(result)
