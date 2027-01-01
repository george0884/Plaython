"""Ventanas auxiliares: bienvenida, imagen y sincronía, etiquetas y carpetas."""

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from .discs import main_title
from .i18n import N_, tr
from .library import Library
from .media import format_time, read_tags, write_tags
from .widgets import theme

LICENSE = "https://github.com/george0884/Plaython/blob/main/LICENSE"


class WelcomeDialog(QDialog):
    """La primera vez: licencia, privacidad y a qué se puede conectar. Hasta pulsar Empezar no se conecta a nada."""

    def __init__(self, covers: bool, updates: bool | None, parent=None):
        """Con updates en None no se ofrece avisar de versiones nuevas: ya lo hace el sistema."""
        super().__init__(parent)
        self.setWindowTitle(tr("Te damos la bienvenida a Plaython"))
        self.setFixedWidth(500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)
        title = tr("Te damos la bienvenida")
        layout.addWidget(self._text(f'<span style="font-size:15pt; font-weight:600">{title}</span>'))
        link = f'<a style="color:{theme["accent"]}" href="{LICENSE}">GPL-3.0</a>'
        use = tr(
            "<b>Uso</b><br>Plaython es software libre, con licencia {link}. Puedes usarlo para lo que quieras,"
            " estudiarlo, cambiarlo y compartirlo. Se ofrece sin ninguna garantía."
        )
        layout.addWidget(self._text(use.format(link=link)))
        layout.addWidget(
            self._text(
                tr(
                    "<b>Privacidad</b><br>No recoge datos: no tiene métricas, publicidad, cuentas ni rastreadores."
                    " Tu biblioteca, tus listas y tus ajustes se quedan en tu equipo."
                )
            )
        )
        layout.addWidget(
            self._text(tr("<b>Conexión a internet</b><br>Tú decides. Se puede cambiar después en el menú."))
        )
        self.covers = self._option(
            tr("Buscar las carátulas que faltan"),
            tr("Envía el artista y el álbum (o el título) a MusicBrainz, y baja la imagen de Cover Art Archive."),
            covers,
        )
        self.updates = None
        if updates is not None:
            self.updates = self._option(
                tr("Avisar de versiones nuevas"), tr("Pregunta a GitHub, una vez al día, cuál es la última."), updates
            )
        start = QPushButton(tr("Empezar"))
        start.setDefault(True)
        start.setStyleSheet(
            f"background: {theme['accent']}; border-color: {theme['accent']}; color: {theme['base']};"
            " font-weight: 600; padding: 7px 20px;"
        )
        start.clicked.connect(self.accept)
        layout.addSpacing(6)
        layout.addWidget(start, alignment=Qt.AlignmentFlag.AlignRight)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Qt reserva alto de más para los textos de varias líneas: aquí se ajusta al que ocupan
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))

    def _text(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setOpenExternalLinks(True)
        return label

    def _option(self, text: str, detail: str, on: bool) -> QCheckBox:
        box = QCheckBox(text)
        box.setChecked(on)
        box.setAccessibleDescription(detail)
        note = self._text(detail)
        note.setStyleSheet(f"color: {theme['muted']}; margin-left: 22px;")
        row = QVBoxLayout()
        row.setSpacing(2)
        row.addWidget(box)
        row.addWidget(note)
        self.layout().addLayout(row)
        return box


class AdjustDialog(QDialog):
    """Ajustes de imagen, subtítulos y sincronía. Duran hasta cerrar el programa."""

    changed = Signal(str, float)
    # etiqueta, opción de mpv, mínimo, máximo, valor inicial, divisor
    OPTIONS = (
        (N_("Brillo"), "brightness", -100, 100, 0, 1),
        (N_("Contraste"), "contrast", -100, 100, 0, 1),
        (N_("Saturación"), "saturation", -100, 100, 0, 1),
        ("Gamma", "gamma", -100, 100, 0, 1),
        (N_("Tono"), "hue", -100, 100, 0, 1),
        (N_("Zoom"), "video-zoom", -100, 200, 0, 100),
        (N_("Retraso de subtítulos (s)"), "sub-delay", -100, 100, 0, 10),
        (N_("Retraso de audio (s)"), "audio-delay", -100, 100, 0, 10),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Imagen y sincronía"))
        self.setMinimumWidth(460)
        self.sliders: dict[str, QSlider] = {}
        form = QFormLayout()
        for label, option, low, high, initial, divisor in self.OPTIONS:
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(low, high)
            slider.setValue(initial)
            slider.setAccessibleName(tr(label))
            value = QLabel(f"{initial / divisor:g}")
            value.setMinimumWidth(40)

            def on_change(raw, option=option, divisor=divisor, value=value):
                value.setText(f"{raw / divisor:g}")
                self.changed.emit(option, raw / divisor)

            slider.valueChanged.connect(on_change)
            row = QHBoxLayout()
            row.addWidget(slider)
            row.addWidget(value)
            form.addRow(tr(label), row)
            self.sliders[option] = slider
        reset = QPushButton(tr("Restablecer"))
        reset.clicked.connect(self.reset)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(reset, alignment=Qt.AlignmentFlag.AlignRight)

    def reset(self) -> None:
        for _, option, _, _, initial, _ in self.OPTIONS:
            self.sliders[option].setValue(initial)


class DiscDialog(QDialog):
    """Los títulos de un DVD o un Blu-ray, para elegir por dónde empezar."""

    def __init__(self, name: str, titles: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Títulos del disco"))
        self.resize(420, 360)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"<b>{html.escape(name)}</b>"))
        self.list = QListWidget()
        for number, title in enumerate(titles, 1):
            chapters = tr("{count} capítulos").format(count=title["chapters"])
            text = tr("Título {number}").format(number=number)
            self.list.addItem(f"{text}   ·   {format_time(title['duration'])}   ·   {chapters}")
        self.list.setCurrentRow(main_title(titles))
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        layout.addWidget(self.list)
        play = QPushButton(tr("Reproducir"))
        play.setDefault(True)
        play.clicked.connect(self.accept)
        layout.addWidget(play, alignment=Qt.AlignmentFlag.AlignRight)

    @property
    def chosen(self) -> int:
        return max(0, self.list.currentRow())


class TagDialog(QDialog):
    """Edita las etiquetas de una o varias pistas; con varias, solo lo que se cambie."""

    LABELS = {
        "title": N_("Título"),
        "artist": N_("Artista"),
        "album": N_("Álbum"),
        "genre": N_("Género"),
        "date": N_("Año"),
        "tracknumber": N_("Pista"),
    }

    def __init__(self, paths: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Editar información"))
        self.setMinimumWidth(420)
        self.paths = paths
        self.saved: list[str] = []
        self.fields: dict[str, QLineEdit] = {}
        first = read_tags(paths[0])
        form = QFormLayout()
        for name, label in self.LABELS.items():
            if len(paths) > 1 and name in ("title", "tracknumber"):
                continue
            field = QLineEdit(first[name] if len(paths) == 1 else "")
            if len(paths) > 1:
                field.setPlaceholderText(tr("Sin cambios"))
            self.fields[name] = field
            form.addRow(tr(label), field)
        buttons = QDialogButtonBox()
        buttons.addButton(tr("Guardar"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(tr("Cancelar"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        if len(paths) > 1:
            layout.addWidget(QLabel(tr("Se cambiarán {count} archivos.").format(count=len(paths))))
        layout.addLayout(form)
        layout.addWidget(buttons)

    def save(self) -> None:
        values = {name: field.text() for name, field in self.fields.items() if field.isModified()}
        errors = []
        for path in self.paths if values else []:
            try:
                write_tags(path, values)
                self.saved.append(path)
            except Exception as error:  # permisos, formato sin etiquetas, archivo dañado...
                errors.append(f"{path}\n{error}")
        if errors:
            QMessageBox.warning(self, tr("No se pudo guardar"), "\n\n".join(errors[:5]))
        self.accept()


class FoldersDialog(QDialog):
    def __init__(self, library: Library, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Carpetas de la biblioteca"))
        self.resize(520, 300)
        self.library = library
        self.changed = False
        self.list = QListWidget()
        self.list.addItems(library.folders())
        add, remove, close = QPushButton(tr("Añadir…")), QPushButton(tr("Quitar")), QPushButton(tr("Cerrar"))
        add.clicked.connect(self._add)
        remove.clicked.connect(self._remove)
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch()
        row.addWidget(close)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("Quitar una carpeta no borra sus archivos.")))
        layout.addWidget(self.list)
        layout.addLayout(row)

    def _add(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Añadir carpeta"))
        if folder:
            self.library.add_folder(folder)
            self._reload()

    def _remove(self) -> None:
        for item in self.list.selectedItems():
            self.library.remove_folder(item.text())
        self._reload()

    def _reload(self) -> None:
        self.changed = True
        self.list.clear()
        self.list.addItems(self.library.folders())
