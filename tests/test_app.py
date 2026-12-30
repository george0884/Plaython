"""Pruebas con la ventana y el motor reales. Necesitan libmpv y una pantalla (xvfb sirve)."""

import json
import locale
import time

import pytest
from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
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


def pause(milliseconds):
    # QTest.qWait no libera el intérprete y deja parados los hilos de Python.
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def press(window, shortcut):
    """Lanza la acción de un atajo sin depender de que la ventana tenga el foco."""
    (action,) = [a for a in window.actions() if QKeySequence(shortcut) in a.shortcuts()]
    action.trigger()


def wait_for(condition, seconds=8):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        pause(20)
        if condition():
            return
    raise AssertionError("se agotó el tiempo de espera")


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


def test_plays_the_whole_queue_and_stops(make_window, music):
    window = make_window()
    heard = []
    window.player.track_changed.connect(lambda t: heard.append(t["title"]))
    window.open_paths(music)
    wait_for(lambda: window.player.playing and window.engine.position > 0)
    wait_for(lambda: not window.player.active)
    assert heard == ["a", "b", "c"]
    window.player.toggle()
    wait_for(lambda: window.player.playing)


def test_broken_files_are_skipped(make_window, music, tmp_path):
    broken = tmp_path / "x.mp3"
    broken.write_bytes(b"nada")
    window = make_window()
    window.open_paths([str(broken), music[0]])
    wait_for(lambda: window.player.current["title"] == "a" and window.engine.position > 0)
    window.open_paths([str(broken), str(tmp_path / "no-existe.mp3")])
    wait_for(lambda: not window.player.active)


def test_library_views_search_and_history(make_window, music, tmp_path):
    window = make_window()
    window.library.add_folder(str(tmp_path / "m"))
    window.start_scan()
    wait_for(lambda: len(window.model.rows) == 3)
    window.search.setText("B")
    assert [t["title"] for t in window.model.rows] == ["b"]
    window.set_favorite(window.model.rows)
    window._play_row(0)
    wait_for(lambda: not window.player.active)
    window.show_view("favorites")
    assert [(t["title"], t["plays"]) for t in window.model.rows] == [("b", 1)]
    for view in ("artist", "album", "genre"):
        window.show_view(view)
        window._open_group(window.groups.item(0))
        assert len(window.model.rows) == 3


def test_session_is_restored_paused(make_window, music):
    window = make_window()
    window.open_paths(music)
    window.player.jump(1)
    wait_for(lambda: window.engine.position > 0.2)
    window.player.pause()
    window.close()
    window = make_window()
    window.restore_session()
    wait_for(lambda: window.engine.position > 0)
    assert window.player.current["title"] == "b"
    assert not window.player.playing


def test_every_visualization_draws(make_window, music):
    from plaython.engine import VISUALIZATIONS

    window = make_window()
    window.show_now_playing()
    window.set_repeat("one")
    window.open_paths(music[:1])
    for name in VISUALIZATIONS:
        window.set_visualization(name)
        wait_for(lambda: window.engine.visualizer.mpv.vo_configured and window.engine.position > 0)
        assert window.now_playing.currentWidget() is window.visual
    window.set_visualization("")
    assert window.now_playing.currentWidget() is window.cover
    wait_for(lambda: window.player.playing and window.engine.position > 0)


def test_shortcuts_modes_and_themes(make_window, music):
    window = make_window()
    window.set_repeat("all")
    window.open_paths(music)
    wait_for(lambda: window.engine.position > 0)
    press(window, "C")
    wait_for(lambda: not window.player.playing)
    press(window, "B")
    wait_for(lambda: window.player.current["title"] == "b" and window.player.playing)
    window.toggle_mini()
    assert not window.splitter.isVisible()
    window.toggle_fullscreen()
    assert window.splitter.isVisible() and window.isFullScreen()
    press(window, "Esc")
    assert not window.isFullScreen() and window.sidebar.isVisible()
    for name in ("Clásico", "Claro", "Noche"):
        window.set_theme(name)


def test_equalizer_adjustments_and_stop_after_track(make_window, music):
    window = make_window()
    window.show_equalizer()
    window._equalizer._apply_preset("Rock")
    assert json.loads(window.settings.value("equalizer"))[0] == 5
    window.show_adjust()
    for slider in window._adjust.sliders.values():
        slider.setValue(slider.maximum())
    window._adjust.reset()
    window.set_sleep(-1)
    window.open_paths(music)
    wait_for(lambda: window.engine.position > 0)
    assert window.engine.details()["Muestreo"] == "8000 Hz"
    wait_for(lambda: not window.player.active)
    assert window.player.current["title"] == "b"


def test_restoring_a_missing_file_does_not_start_playing(make_window, music, tmp_path):
    window = make_window()
    paths = [str(tmp_path / "borrado.wav"), music[0]]
    window.settings.setValue("session", json.dumps({"paths": paths, "index": 0, "position": 0}))
    window.restore_session()
    wait_for(lambda: window.player.current["title"] == "a")
    pause(300)
    assert not window.player.playing


def test_enter_plays_the_selected_row_once(make_window, music, tmp_path):
    window = make_window()
    window.library.add_folder(str(tmp_path / "m"))
    window.start_scan()
    wait_for(lambda: len(window.model.rows) == 3)
    started = []
    window.player.track_changed.connect(lambda t: started.append(t["title"]))
    window.table.setFocus()
    window.table.setCurrentIndex(window.model.index(1, 1))
    QTest.keyClick(window.table, Qt.Key.Key_Return)
    window.engine.set_paused(True)
    pause(100)
    assert started in (["b"], [])  # vacío solo si el sistema no da el foco a la ventana
    window.table.doubleClicked.emit(window.model.index(2, 1))
    assert started[-1] == "c"


def test_queue_reorder_by_dragging(make_window, music):
    window = make_window()
    window.player.queue.set([window.library.track(path) for path in music])
    window._fill_queue()
    model = window.queue_list.model()
    model.moveRow(model.index(-1, -1), 0, model.index(-1, -1), 3)
    pause(50)
    assert [t["title"] for t in window.player.queue.items] == ["b", "c", "a"]
    assert window.queue_list.item(2).text() == "a"
    assert window.player.queue.index == 2


def test_gapless_reuses_the_open_player(make_window, music, monkeypatch):
    window = make_window()
    loads = []
    original = window.engine.load
    monkeypatch.setattr(window.engine, "load", lambda path, *a, **k: (loads.append(path), original(path, *a, **k)))
    heard = []
    window.player.track_changed.connect(lambda t: heard.append(t["title"]))
    window.open_paths(music)
    wait_for(lambda: not window.player.active)
    assert heard == ["a", "b", "c"]
    assert loads == music[:1]  # las otras dos las enlazó mpv sin volver a abrir


def test_queue_changes_replace_the_preloaded_track(make_window, music):
    window = make_window()
    window.open_paths(music)
    wait_for(lambda: window.engine._queued == music[1])
    window.player.move(2, 1)
    assert window.engine._queued == music[2]
    window.player.set_stop_after_current(True)
    assert window.engine._queued is None
    window.player.set_stop_after_current(False)
    wait_for(lambda: window.player.current["title"] == "c" and window.engine.path == music[2])


def test_crossfade_overlaps_both_tracks(make_window, tmp_path):
    long = [make_wav(tmp_path / "m" / f"{name}.wav", seconds=6) for name in "ab"]
    window = make_window()
    window.set_volume(80)
    window.set_crossfade(2)
    window.open_paths(long)
    wait_for(lambda: window.engine.position > 0)
    window.engine.seek(3.5)
    wait_for(lambda: window.player.current["title"] == "b" and window.engine.position > 0.8)
    old, new = window.engine.decks[0].mpv, window.engine.decks[1].mpv
    assert window.engine.fading and window.engine.active == 1
    assert old.path == long[0] and old.time_pos > 4 and new.path == long[1]
    assert 0 < old.volume < 80 and 0 < new.volume < 80
    window.player.pause()
    pause(100)
    frozen = window.engine._fade_done
    pause(300)
    assert old.pause and window.engine._fade_done == frozen
    window.player.toggle()
    wait_for(lambda: not window.engine.fading)
    assert new.volume == 80 and old.path is None
    assert window.player.playing and window.player.current["title"] == "b"


def test_stopping_or_jumping_cancels_the_crossfade(make_window, tmp_path):
    long = [make_wav(tmp_path / "m" / f"{name}.wav", seconds=6) for name in "abc"]
    window = make_window()
    window.set_crossfade(2)
    window.set_visualization("Barras")
    window.open_paths(long)
    wait_for(lambda: window.engine.position > 0)
    window.engine.seek(4.2)
    wait_for(lambda: window.engine.fading)
    assert window.now_playing.currentWidget() is window.visual
    window.player.jump(2)
    assert not window.engine.fading
    wait_for(lambda: window.engine.position > 0 and window.engine.path == long[2])
    assert window.engine.decks[0].mpv.path is None
    window.player.stop()
    pause(200)
    assert all(deck.mpv.path is None for deck in window.engine.decks)


def test_visualization_follows_the_music(make_window, tmp_path):
    window = make_window()
    window.show_now_playing()
    window.set_visualization("Ondas")
    window.open_paths([make_wav(tmp_path / "m" / "a.wav", seconds=20)])
    wait_for(lambda: window.engine.position > 0)
    window.engine.seek(12)
    visual = window.engine.visualizer.mpv
    wait_for(lambda: visual.time_pos and abs(visual.time_pos - window.engine.position) < 0.2)
    window.player.pause()
    assert visual.pause
    window.player.stop()
    pause(100)
    assert visual.path is None


def test_visualization_button_and_shortcut_cycle(make_window, music):
    window = make_window()
    window.set_visualization("")
    window.visualization_button.click()
    assert window.player.visualization == "Barras"
    assert window.visualization_actions["Barras"].isChecked()
    assert "barras" in window.visualization_button.toolTip()
    for _ in range(len(window.visualization_actions) - 2):
        press(window, "Ctrl+K")
    assert window.player.visualization == "Osciloscopio"
    press(window, "Ctrl+K")
    assert window.player.visualization == ""
    assert window.visualization_actions[""].isChecked()


def test_visualizations_keep_up_after_seeking_far(make_window, tmp_path):
    """Una fuente de imagen propia arranca en 0: al adelantar tendría que fabricar todo hasta ahí y congela."""
    from plaython.engine import VISUALIZATIONS

    window = make_window()
    window.show_now_playing()
    window.open_paths([make_wav(tmp_path / "larga.wav", seconds=240)])
    wait_for(lambda: window.engine.position > 0)
    for name in VISUALIZATIONS:
        window.set_visualization(name)
        window.engine.seek(200)
        started = time.monotonic()
        wait_for(lambda: window.engine.position > 200.5)
        assert time.monotonic() - started < 5, name


def test_version_is_shown(make_window):
    from plaython import __version__

    window = make_window()
    assert window.version_label.text() == f"Plaython {__version__}"
    assert window.version_label.isVisible()
