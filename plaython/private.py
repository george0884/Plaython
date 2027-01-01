"""Ventanas de lo privado: contraseñas, guardado con cifrado y bloqueo para niños."""

import errno

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from .i18n import tr
from .vault import MIN_PASSWORD, VaultError
from .widgets import icon, theme


def _password_field() -> QLineEdit:
    field = QLineEdit()
    field.setEchoMode(QLineEdit.EchoMode.Password)
    return field


class PasswordDialog(QDialog):
    """Pide la contraseña, o la crea. check(contraseña) dice si es la buena."""

    def __init__(self, check=None, parent=None, old: bool = False):
        """Sin check, se crea una. Con old, además pide la actual, para cambiarla."""
        super().__init__(parent)
        self._check = check
        self.creating = check is None or old
        self.setMinimumWidth(420)
        self.setWindowTitle(
            tr("Cambiar la contraseña")
            if old
            else tr("Crear la contraseña de lo privado")
            if self.creating
            else tr("Abrir lo privado")
        )
        layout, form = QVBoxLayout(self), QFormLayout()
        self.old = _password_field() if check else None
        self.new, self.again = _password_field(), _password_field()
        self.understood = None
        if self.old:
            form.addRow(tr("Contraseña actual") if old else tr("Contraseña"), self.old)
        if self.creating:
            form.addRow(tr("Contraseña nueva"), self.new)
            form.addRow(tr("Otra vez"), self.again)
        if self.creating and not old:
            text = QLabel(
                tr(
                    "Lo que guardes aquí queda cifrado en tu equipo: solo se ve con esta contraseña.<br><br>"
                    "<b>Si la olvidas, no hay forma de recuperarlo.</b> "
                    "Plaython no la guarda ni puede cambiarla por ti."
                )
            )
            text.setWordWrap(True)
            layout.addWidget(text)
        layout.addLayout(form)
        if self.creating and not old:
            self.understood = QCheckBox(tr("Entiendo que sin la contraseña se pierde"))
            layout.addWidget(self.understood)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet(f"color: {theme['accent']};")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        buttons.addButton(tr("Aceptar"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(tr("Cancelar"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if self.creating:
            if len(self.new.text()) < MIN_PASSWORD:
                self.error.setText(tr("Tiene que tener al menos {count} caracteres.").format(count=MIN_PASSWORD))
                return
            if self.new.text() != self.again.text():
                self.error.setText(tr("Las dos contraseñas no son iguales."))
                return
            if self.understood and not self.understood.isChecked():
                self.error.setText(tr("Marca la casilla para seguir."))
                return
        if self._check:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                good = self._check(self.old.text())
            except VaultError:
                self.error.setText(tr("No se puede leer la llave de lo privado: el archivo está dañado."))
                return
            finally:
                QApplication.restoreOverrideCursor()
            if not good:
                self.error.setText(tr("Esa no es la contraseña."))
                self.old.selectAll()
                self.old.setFocus()
                return
        self.accept()


class VaultThread(QThread):
    """Cifra o saca archivos sin congelar la ventana."""

    progress = Signal(int, str)  # de 0 a 100 y el nombre
    one_done = Signal(object)  # lo que devolvió cada trabajo
    failed = Signal(str)

    def __init__(self, jobs: list[tuple[str, object]], parent=None):
        """Cada trabajo es un nombre y una función que recibe (progreso, cancelado)."""
        super().__init__(parent)
        self._jobs = jobs

    def run(self) -> None:
        for number, (name, work) in enumerate(self._jobs):
            last = -1

            def show(done: int, total: int, number=number, name=name) -> None:
                nonlocal last
                percent = int(100 * (number + done / max(1, total)) / len(self._jobs))
                if percent != last:
                    last = percent
                    self.progress.emit(percent, name)

            try:
                result = work(show, self.isInterruptionRequested)
            except OSError as error:
                full = error.errno == errno.ENOSPC
                reason = tr("no hay espacio en el disco") if full else error.strerror or str(error)
                self.failed.emit(f"{name}: {reason}")
                continue
            except VaultError:
                self.failed.emit(tr("{name}: no se pudo leer bien").format(name=name))
                continue
            if self.isInterruptionRequested():
                return
            self.one_done.emit(result)


class PinDialog(QDialog):
    """Pide el PIN del bloqueo para niños, o lo elige."""

    def __init__(self, expected: str = "", parent=None):
        super().__init__(parent)
        self._expected = expected
        self.setWindowTitle(tr("Bloqueo para niños"))
        self.setMinimumWidth(340)
        text = QLabel(
            tr("Escribe el PIN para desbloquear.")
            if expected
            else tr(
                "El vídeo sigue, y el teclado y el ratón no hacen nada en Plaython hasta que toques el candado y"
                " escribas este PIN.<br><br>No impide cambiar a otro programa ni apagar el equipo."
            )
        )
        text.setWordWrap(True)
        self.pin = QLineEdit()
        self.pin.setMaxLength(12)
        self.pin.setAccessibleName("PIN")
        self.pin.setPlaceholderText(tr("De 4 a 12 cifras"))
        if expected:
            self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.error = QLabel()
        buttons = QDialogButtonBox()
        buttons.addButton(tr("Desbloquear") if expected else tr("Bloquear"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(tr("Cancelar"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        for widget in (text, self.pin, self.error, buttons):
            layout.addWidget(widget)

    def _on_accept(self) -> None:
        pin = self.pin.text()
        if self._expected and pin != self._expected:
            self.error.setText(tr("Ese no es el PIN."))
            self.pin.clear()
        elif not self._expected and not (len(pin) >= 4 and pin.isdecimal()):
            self.error.setText(tr("Son de 4 a 12 cifras."))
        else:
            self.accept()


class KidsLock(QObject):
    """Mientras está puesto, la ventana no atiende el teclado ni el ratón; solo el candado."""

    changed = Signal(bool)
    BLOCKED = frozenset(
        (
            QEvent.Type.KeyPress,
            QEvent.Type.KeyRelease,
            QEvent.Type.Shortcut,
            QEvent.Type.ShortcutOverride,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick,
            QEvent.Type.Wheel,
            QEvent.Type.ContextMenu,
            QEvent.Type.TouchBegin,
            QEvent.Type.TouchUpdate,
            QEvent.Type.TouchEnd,
            QEvent.Type.DragEnter,
            QEvent.Type.Drop,
        )
    )

    def __init__(self, window):
        super().__init__(window)
        self._window = window
        self._pin = ""
        self._asking: PinDialog | None = None
        self.button = QPushButton(window)
        self.button.setFixedSize(52, 52)
        self.button.setIconSize(QSize(26, 26))
        self.button.setToolTip(tr("Desbloquear"))
        self.button.setAccessibleName(tr("Desbloquear"))
        self.button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.button.clicked.connect(self.ask)
        self.button.hide()
        self._timer = QTimer(self, singleShot=True, interval=2500)
        self._timer.timeout.connect(self._rest)

    @property
    def active(self) -> bool:
        return bool(self._pin)

    def lock(self, pin: str) -> None:
        self._pin = pin
        self.button.setIcon(icon("lock"))
        QApplication.instance().installEventFilter(self)  # el último en ponerse es el primero en mirar
        self._show()
        self.changed.emit(True)

    def unlock(self) -> None:
        QApplication.instance().removeEventFilter(self)
        self._pin = ""
        self._timer.stop()
        self.button.hide()
        self._window.unsetCursor()
        self.changed.emit(False)

    def _show(self) -> None:
        self.button.move(self._window.width() - self.button.width() - 18, 18)
        self.button.show()
        self.button.raise_()
        self._window.unsetCursor()
        self._timer.start()

    def _rest(self) -> None:
        if self._asking or self.button.underMouse():
            self._timer.start()
            return
        self.button.hide()
        self._window.setCursor(Qt.CursorShape.BlankCursor)

    def ask(self) -> None:
        if self._asking or not self.active:
            return
        self._asking = PinDialog(self._pin, self._window)
        self._asking.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._asking.finished.connect(self._on_asked)
        self._asking.open()

    def _on_asked(self, result: int) -> None:
        self._asking = None
        if result == QDialog.DialogCode.Accepted:
            self.unlock()

    def _allowed(self, watched: QObject) -> bool:
        """El candado y la ventana del PIN siguen atendiendo."""
        if self._asking:
            popup = QApplication.activePopupWidget()
            own = (self._asking, self._asking.windowHandle(), popup)
            if watched in own or (hasattr(watched, "window") and watched.window() is self._asking):
                return True
        if watched is self.button:
            return True
        # Qt entrega primero el evento a la ventana del sistema y después al widget: esa no se toca
        return not watched.isWidgetType()

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind == QEvent.Type.MouseMove or kind == QEvent.Type.MouseButtonPress:
            self._show()
        if kind == QEvent.Type.Close and watched is self._window and not QGuiApplication.instance().isSavingSession():
            event.ignore()
            return True
        if kind == QEvent.Type.Shortcut and not self._asking:
            return True
        if kind in self.BLOCKED and not self._allowed(watched):
            if kind == QEvent.Type.ShortcutOverride:
                event.accept()  # si no, la ventana ejecutaría el atajo
            return True
        return False
