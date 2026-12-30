"""Arranque de la AppImage: libmpv va dentro, no hay que buscarla en el sistema."""

import contextlib
import ctypes.util
import os
import sys

_find = ctypes.util.find_library
_inside = os.path.join(sys._MEIPASS, "libmpv.so.2")
ctypes.util.find_library = lambda name: _inside if name == "mpv" else _find(name)

# El sonido y la aceleración de vídeo dependen de cada equipo: mejor sus bibliotecas. Si falta alguna, la nuestra.
_spare = os.path.join(sys._MEIPASS, "respaldo")
for _name in sorted(os.listdir(_spare)):
    try:
        ctypes.CDLL(_name, ctypes.RTLD_GLOBAL)
    except OSError:
        with contextlib.suppress(OSError):
            ctypes.CDLL(os.path.join(_spare, _name), ctypes.RTLD_GLOBAL)

from plaython.__main__ import main  # noqa: E402

sys.exit(main())
