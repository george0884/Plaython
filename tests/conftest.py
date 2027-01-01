"""Lo que comparten las pruebas de la ventana."""

import locale

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from plaython.library import Library
from plaython.mainwindow import MainWindow
from tests.test_core import make_wav


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    if application.platformName() in ("offscreen", "minimal"):
        pytest.skip("hace falta una pantalla con OpenGL")
    locale.setlocale(locale.LC_NUMERIC, "C")
    return application


@pytest.fixture
def music(tmp_path):
    return [make_wav(tmp_path / "m" / f"{name}.wav") for name in "abc"]


@pytest.fixture
def make_window(app, tmp_path):
    windows = []

    def make():
        settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
        window = MainWindow(Library(str(tmp_path / "lib.db")), settings, ao="null")
        windows.append(window)
        window.show()
        return window

    yield make
    for window in windows:
        window.close()
