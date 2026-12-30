"""Ventanas auxiliares: imagen y sincronía, etiquetas y carpetas."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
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

from .library import Library
from .media import read_tags, write_tags


class AdjustDialog(QDialog):
    """Ajustes de imagen, subtítulos y sincronía. Duran hasta cerrar el programa."""

    changed = Signal(str, float)
    # etiqueta, opción de mpv, mínimo, máximo, valor inicial, divisor
    OPTIONS = (
        ("Brillo", "brightness", -100, 100, 0, 1),
        ("Contraste", "contrast", -100, 100, 0, 1),
        ("Saturación", "saturation", -100, 100, 0, 1),
        ("Gamma", "gamma", -100, 100, 0, 1),
        ("Tono", "hue", -100, 100, 0, 1),
        ("Zoom", "video-zoom", -100, 200, 0, 100),
        ("Tamaño de subtítulos", "sub-scale", 5, 30, 10, 10),
        ("Posición de subtítulos", "sub-pos", 0, 100, 100, 1),
        ("Retraso de subtítulos (s)", "sub-delay", -100, 100, 0, 10),
        ("Retraso de audio (s)", "audio-delay", -100, 100, 0, 10),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Imagen, subtítulos y sincronía")
        self.setMinimumWidth(460)
        self.sliders: dict[str, QSlider] = {}
        form = QFormLayout()
        for label, option, low, high, initial, divisor in self.OPTIONS:
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(low, high)
            slider.setValue(initial)
            slider.setAccessibleName(label)
            value = QLabel(f"{initial / divisor:g}")
            value.setMinimumWidth(40)

            def on_change(raw, option=option, divisor=divisor, value=value):
                value.setText(f"{raw / divisor:g}")
                self.changed.emit(option, raw / divisor)

            slider.valueChanged.connect(on_change)
            row = QHBoxLayout()
            row.addWidget(slider)
            row.addWidget(value)
            form.addRow(label, row)
            self.sliders[option] = slider
        reset = QPushButton("Restablecer")
        reset.clicked.connect(self.reset)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(reset, alignment=Qt.AlignmentFlag.AlignRight)

    def reset(self) -> None:
        for _, option, _, _, initial, _ in self.OPTIONS:
            self.sliders[option].setValue(initial)


class TagDialog(QDialog):
    """Edita las etiquetas de una o varias pistas; con varias, solo lo que se cambie."""

    LABELS = {
        "title": "Título",
        "artist": "Artista",
        "album": "Álbum",
        "genre": "Género",
        "date": "Año",
        "tracknumber": "Pista",
    }

    def __init__(self, paths: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar información")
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
                field.setPlaceholderText("Sin cambios")
            self.fields[name] = field
            form.addRow(label, field)
        buttons = QDialogButtonBox()
        buttons.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        if len(paths) > 1:
            layout.addWidget(QLabel(f"Se cambiarán {len(paths)} archivos."))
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
            QMessageBox.warning(self, "No se pudo guardar", "\n\n".join(errors[:5]))
        self.accept()


class FoldersDialog(QDialog):
    def __init__(self, library: Library, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Carpetas de la biblioteca")
        self.resize(520, 300)
        self.library = library
        self.changed = False
        self.list = QListWidget()
        self.list.addItems(library.folders())
        add, remove, close = QPushButton("Añadir…"), QPushButton("Quitar"), QPushButton("Cerrar")
        add.clicked.connect(self._add)
        remove.clicked.connect(self._remove)
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch()
        row.addWidget(close)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Quitar una carpeta no borra sus archivos."))
        layout.addWidget(self.list)
        layout.addLayout(row)

    def _add(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Añadir carpeta")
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
