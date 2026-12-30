"""Punto de entrada: plaython [archivos, carpetas, listas o URL]."""

import argparse
import getpass
import json
import locale
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from . import __version__
from .media import to_path


def send_to_running(name: str, paths: list[str]) -> bool:
    """Entrega los archivos a un Plaython ya abierto, si lo hay."""
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(300):
        return False
    socket.write(json.dumps(paths).encode() + b"\n")
    socket.waitForBytesWritten(1000)
    socket.disconnectFromServer()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(prog="plaython", description="Reproductor de música y vídeo")
    parser.add_argument("paths", nargs="*", metavar="ARCHIVO", help="archivos, carpetas, listas M3U o URL")
    parser.add_argument("--version", action="version", version=f"Plaython {__version__}")
    args = parser.parse_args()
    paths = [to_path(path) for path in args.paths]

    app = QApplication(sys.argv[:1])
    app.setApplicationName("plaython")
    app.setDesktopFileName("plaython")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("plaython.svg"))))
    locale.setlocale(locale.LC_NUMERIC, "C")  # libmpv lo exige; Qt pone el del sistema

    server_name = f"plaython-{getpass.getuser()}"
    if send_to_running(server_name, paths):
        return 0
    try:
        from .library import Library
        from .mainwindow import MainWindow
    except OSError as error:  # el módulo mpv no encuentra la biblioteca del sistema
        print(f"Falta libmpv: {error}", file=sys.stderr, flush=True)
        QMessageBox.critical(
            None, "Falta libmpv", f"Instala libmpv con el gestor de paquetes de tu sistema.\n\n{error}"
        )
        return 1

    data = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    data.mkdir(parents=True, exist_ok=True)
    window = MainWindow(Library(str(data / "library.db")), QSettings("plaython", "plaython"))

    QLocalServer.removeServer(server_name)  # resto de un cierre inesperado
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def on_connection() -> None:
        socket = server.nextPendingConnection()

        def read() -> None:
            if socket.canReadLine():
                received = json.loads(bytes(socket.readLine()).decode())
                window.bring_to_front()
                if received:
                    window.open_paths(received)

        socket.readyRead.connect(read)
        socket.disconnected.connect(socket.deleteLater)
        read()

    server.newConnection.connect(on_connection)
    server.listen(server_name)

    window.show()
    if paths:
        window.open_paths(paths)
    else:
        window.restore_session()
    window.start_scan()
    window.check_updates()
    window.offer_install()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
