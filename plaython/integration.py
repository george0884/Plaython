"""Instala la AppImage como una aplicación más del usuario: menú, icono y «Abrir con…».

Los demás paquetes ya lo hacen al instalarse. Todo queda en la carpeta personal, sin permisos de administrador.
"""

import contextlib
import os
import shutil
import subprocess
from pathlib import Path

from . import __version__, updates

HERE = Path(__file__).parent
SYSTEM = (Path("/usr/share/applications/plaython.desktop"), Path("/usr/local/share/applications/plaython.desktop"))
MARK = "X-AppImage-Version="  # distingue lo que se instaló desde aquí


def _share() -> Path:
    # Las rutas relativas no valen, según la especificación
    path = os.environ.get("XDG_DATA_HOME", "")
    return Path(path) if os.path.isabs(path) else Path.home() / ".local/share"


def binary() -> Path:
    return Path.home() / ".local/bin/plaython"


def launcher() -> Path:
    return _share() / "applications/plaython.desktop"


def icon() -> Path:
    return _share() / "icons/hicolor/scalable/apps/plaython.svg"


def available() -> bool:
    """Solo la AppImage lo necesita, y no si ya hay un paquete del sistema."""
    return (
        updates.channel() == "appimage"
        and os.path.isfile(os.environ.get("APPIMAGE", ""))
        and not any(path.exists() for path in SYSTEM)
    )


def installed() -> str:
    """Versión instalada desde una AppImage; vacío si no hay."""
    try:
        lines = launcher().read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return ""
    version = next((line.removeprefix(MARK) for line in lines if line.startswith(MARK)), "")
    return version if binary().is_file() else ""


def pending() -> bool:
    """Verdadero si no está instalada o si la abierta es más nueva que la instalada."""
    version = installed()
    return not version or updates.newer(__version__, version)


def quoted(path: Path) -> str:
    """Ruta para la línea Exec: entre comillas y con lo especial escapado."""
    text = str(path)
    for char in '\\"`$':
        text = text.replace(char, "\\" + char)
    # Al leer el archivo se quita antes otra capa de barras invertidas
    return '"' + text.replace("\\", "\\\\").replace("%", "%%") + '"'


def _replace(target: Path, write) -> None:
    """Escribe al lado y cambia de golpe: ni queda a medias ni pisa el destino de un enlace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f".{target.name}.{os.getpid()}")
    try:
        write(partial)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def _refresh() -> None:
    with contextlib.suppress(OSError, subprocess.SubprocessError):  # KDE no la necesita; puede no estar
        subprocess.run(
            ["update-desktop-database", str(launcher().parent)],
            timeout=20,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def install() -> None:
    """Copia la AppImage y la agrega al menú. Lanza OSError si no se puede."""
    source = Path(os.environ["APPIMAGE"])
    target = binary()

    def copy(path: Path) -> None:
        shutil.copyfile(source, path)
        path.chmod(0o755)

    if not (target.exists() and target.samefile(source)):
        _replace(target, copy)
    _replace(icon(), lambda path: shutil.copyfile(HERE / "plaython.svg", path))
    lines = []
    for line in (HERE / "plaython.desktop").read_text(encoding="utf-8").splitlines():
        if line.startswith("Exec="):
            line = f"Exec={quoted(target)} %U"
        lines.append(line)
    text = "\n".join([*lines, MARK + __version__, ""])
    _replace(launcher(), lambda path: path.write_text(text, encoding="utf-8"))
    _refresh()


def uninstall() -> None:
    """Quita lo que puso install(). La biblioteca y los ajustes se conservan."""
    if not installed():
        return
    for path in (launcher(), icon(), binary()):
        path.unlink(missing_ok=True)
    _refresh()
