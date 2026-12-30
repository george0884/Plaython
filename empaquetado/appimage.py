"""Arranque de la AppImage: libmpv va dentro, no hay que buscarla en el sistema."""

import ctypes.util
import os
import sys

_find = ctypes.util.find_library
_inside = os.path.join(sys._MEIPASS, "libmpv.so.2")
ctypes.util.find_library = lambda name: _inside if name == "mpv" else _find(name)

# El sonido y la aceleración de vídeo dependen de cada equipo: mejor sus bibliotecas. Si falta alguna, la nuestra.
_spare = os.path.join(sys._MEIPASS, "respaldo")


def _load(path: str) -> bool:
    try:
        ctypes.CDLL(path, ctypes.RTLD_GLOBAL)
    except OSError:
        return False
    return True


_missing = [name for name in sorted(os.listdir(_spare)) if not _load(name)]
while _missing:  # unas dependen de otras: se repite mientras se vaya cargando alguna
    _left = [name for name in _missing if not _load(os.path.join(_spare, name))]
    if len(_left) == len(_missing):
        break
    _missing = _left

# Los programas que abra Plaython (el navegador, por ejemplo) tienen que usar las bibliotecas del sistema
_path = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
os.environ.pop("LD_LIBRARY_PATH", None)
if _path:
    os.environ["LD_LIBRARY_PATH"] = _path

from plaython.__main__ import main  # noqa: E402

sys.exit(main())
