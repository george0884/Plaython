"""Pruebas con la ventana y el motor reales. Necesitan libmpv y una pantalla (xvfb sirve)."""

import json
import locale
import shutil
import subprocess
import time

import pytest
from PySide6.QtCore import QEventLoop, QPoint, QSettings, Qt, QTimer
from PySide6.QtGui import QImage, QKeySequence, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from plaython import equalizer
from plaython.dialogs import WelcomeDialog
from plaython.library import Library
from plaython.mainwindow import MainWindow
from plaython.widgets import ACCENTS, THEMES, theme, theme_colors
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
        assert window.now_playing.currentWidget() is window.music_page and not window.visual_panel.isHidden()
    window.set_visualization("")
    assert window.cover.isVisible() and window.visual_panel.isHidden()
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
    for name in THEMES:
        window.set_theme(name)


def test_every_theme_and_color_is_readable():
    def contrast(one, other):
        def light(color):
            parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
            parts = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
            return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

        high, low = sorted((light(one), light(other)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    for name in THEMES:
        for accent in ("", *ACCENTS):
            c = theme_colors(name, accent)
            pairs = [("text", "base"), ("text", "panel"), ("text", "raised"), ("muted", "base"), ("muted", "panel")]
            for front, back in (*pairs, ("seltext", "select"), ("accent", "base")):
                assert contrast(c[front], c[back]) >= 4.5, (name, accent, front, back)


def test_color_variant_is_remembered(make_window):
    window = make_window()
    window.set_theme("Claro")
    window.set_accent("Rosa")
    assert theme["accent"] == ACCENTS["Rosa"][1]
    window.set_theme("Bosque")
    assert theme["accent"] == ACCENTS["Rosa"][0]
    window.close()
    window = make_window()
    assert window.theme_actions["Bosque"].isChecked() and window.accent_actions["Rosa"].isChecked()
    window.set_accent("")
    assert theme["accent"] == THEMES["Bosque"]["accent"]
    window.set_theme("Noche")


def test_about_shows_the_author_and_the_web(make_window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "about", lambda parent, title, text: shown.append(text))
    make_window().about()
    assert "© 2026 Oldtheone<br>" in shown[0] and 'href="https://george0884.github.io/Plaython/"' in shown[0]


def test_equalizer_adjustments_and_stop_after_track(make_window, music):
    window = make_window()
    window.show_equalizer()
    dialog = window._equalizer
    dialog._apply_preset("Rock")
    wait_for(lambda: "equalizer=" in window.engine._equalizer)
    assert json.loads(window.settings.value("equalizer"))["gains"][0] == 5
    assert len(dialog.faders) == 31
    dialog.save_preset("El mío")
    dialog.set_count(15)
    assert len(dialog.faders) == 15 and dialog.presets.currentText() == "Rock"
    dialog.faders[3].setFocus()
    QTest.keyClick(dialog.faders[3], Qt.Key.Key_Up)
    assert dialog.presets.currentText() == "Personalizado"
    middle = dialog.curve.rect().center()
    QTest.mousePress(dialog.curve, Qt.MouseButton.LeftButton, pos=QPoint(middle.x(), 0))
    assert dialog.faders[7].gain == 12  # dibujada con el ratón
    window.open_paths([music[0]])  # a 8 kHz, por debajo de casi todas las bandas
    wait_for(lambda: window.engine.position > 0.1)
    assert window.engine.mpv.audio_out_params["samplerate"] == 44100
    dialog.on.click()
    wait_for(lambda: not window.engine._equalizer)
    dialog.reset()
    assert not any(dialog.state["gains"]) and "El mío" in dialog.state["presets"]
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
    assert window.now_playing.currentWidget() is window.music_page and not window.visual_panel.isHidden()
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


def test_visualization_button_and_controls(make_window, music):
    window = make_window()
    window.set_repeat("one")
    window.open_paths(music[:1])
    wait_for(lambda: window.engine.position > 0)
    QTest.mouseClick(window.thumb, Qt.MouseButton.LeftButton)
    assert window.cover.isVisible() and not window.visual_panel.isVisible()
    window.visualization_button.click()
    assert window.player.visualization == window.visual_name.text() == "Barras"
    assert window.visualization_actions["Barras"].isChecked()
    assert window.cover.isVisible() and window.visual.isVisible()
    press(window, "Ctrl+K")
    window.visual_next.click()
    assert window.player.visualization == "Espectro"
    for _ in range(3):
        window.visual_previous.click()
    assert window.player.visualization == "Osciloscopio"
    window.visual_expand.click()
    assert not window.cover.isVisible() and window.visual.isVisible()
    window.show_library()
    QTest.mouseClick(window.thumb, Qt.MouseButton.LeftButton)
    assert window.cover.isVisible() and window.visual.isVisible()
    window.visual_expand.click()
    window.visualization_button.click()  # al apagarla queda solo la carátula
    assert window.player.visualization == ""
    assert window.visualization_actions[""].isChecked()
    assert window.cover.isVisible() and not window.visual_panel.isVisible()
    window.close()
    window = make_window()
    window.visualization_button.click()  # recuerda la última
    assert window.player.visualization == "Osciloscopio"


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


def test_touching_a_time_shows_what_is_left(make_window, tmp_path):
    def touch(label):
        QTest.mouseClick(label, Qt.MouseButton.LeftButton)
        return window.elapsed.text(), window.total.text()

    window = make_window()
    assert touch(window.total) == ("0:00", "0:00")  # sin nada abierto no hay resta
    touch(window.total)
    window.open_paths([make_wav(tmp_path / "larga.wav", seconds=240)])
    wait_for(lambda: window.engine.position > 0)
    window.player.toggle()
    window.engine.seek(69.5)
    wait_for(lambda: window.elapsed.text() == "1:09")
    assert window.total.text() == "4:00"
    assert touch(window.elapsed) == ("−2:51", "4:00")
    assert touch(window.total) == ("1:09", "−2:51")
    window._show_time(100)  # también al arrastrar la barra
    assert (window.elapsed.text(), window.total.text()) == ("1:40", "−2:20")
    assert make_window()._remaining == "total"
    assert touch(window.total) == ("1:09", "4:00")


@pytest.fixture
def movie(tmp_path):
    """Vídeo de tres minutos que cambia de color a la mitad."""
    if not shutil.which("ffmpeg"):
        pytest.skip("hace falta ffmpeg para crear el vídeo")
    path = str(tmp_path / "película.mp4")
    picture = "color=red:s=320x180:r=5:d=90[a];color=blue:s=320x180:r=5:d=90[b];[a][b]concat=n=2[v]"
    command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=180", "-filter_complex", picture]
    command += ["-map", "[v]", "-map", "0:a", "-g", "25", "-c:v", "mpeg4", "-c:a", "aac", path]
    subprocess.run(command, check=True)
    return path


def open_movie(window, path):
    window.open_paths([path])
    wait_for(lambda: window.player.playing and window.engine.position > 0 and window.player._watching)


def test_videos_resume_where_they_were_left(make_window, movie, music):
    window = make_window()
    open_movie(window, movie)
    window.engine.seek(100, exact=True)
    wait_for(lambda: window.engine.position > 100)
    window.open_paths(music[:1])  # ver otra cosa no lo olvida
    wait_for(lambda: window.engine.path == music[0] and window.engine.position > 0)
    assert 100 <= window.library.position(movie) < 104

    notices = []
    window.player.resumed.connect(notices.append)
    open_movie(window, movie)
    assert 99 < window.engine.position < 105 and "1:4" in notices[0]
    window.close()

    window = make_window()  # tampoco cerrar el programa
    open_movie(window, movie)
    assert window.engine.position > 99
    window.player.previous()
    wait_for(lambda: window.engine.position < 5)
    window.player.stop()
    assert window.library.position(movie) == 0  # en el principio no hay nada que recordar


def test_a_finished_video_starts_over(make_window, movie):
    window = make_window()
    window.library.set_position(movie, 60)
    open_movie(window, movie)
    window.engine.seek(178.5, exact=True)
    wait_for(lambda: not window.player.active)
    assert window.library.position(movie) == 0


def test_resuming_can_be_turned_off(make_window, movie):
    window = make_window()
    window.library.set_position(movie, 60)
    window.resume_action.setChecked(False)
    assert window.library.position(movie) == 0
    open_movie(window, movie)
    window.engine.seek(100)
    wait_for(lambda: window.engine.position > 90)
    window.player.stop()
    assert window.library.position(movie) == 0
    assert not make_window().player.resume


def test_volume_goes_up_to_200(make_window, music):
    window = make_window()
    window.open_paths(music)
    window.set_volume(150)
    for deck in window.engine.decks:
        assert deck.mpv.volume == 100
        wait_for(lambda deck=deck: "alimiter" in deck.filters and "volume=10.57dB" in deck.filters)
    wait_for(lambda: window.engine.position > 0)
    assert window.volume.property("boosted")
    window.set_volume(500)
    assert window.volume.value() == 200
    window.set_volume(100)
    assert window.engine.mpv.volume == 100 and not any(deck.filters for deck in window.engine.decks)
    window.set_volume(180)
    window.close()
    assert make_window().volume.value() == 100  # no se abre a todo volumen


def test_mouse_over_the_video(make_window, movie):
    window = make_window()
    open_movie(window, movie)
    window.set_volume(50)
    video, middle = window.video, window.video.rect().center()
    for delta, volume in ((120, 55), (-240, 45), (-60, 45), (-60, 40)):
        event = QWheelEvent(
            middle, video.mapToGlobal(middle), QPoint(), QPoint(0, delta), Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False,
        )  # fmt: skip
        QApplication.sendEvent(video, event)
        assert window.volume.value() == volume

    window.player.pause()
    window.engine.seek(30, exact=True)
    wait_for(lambda: abs(window.engine.position - 30) < 0.5)
    QTest.mousePress(video, Qt.MouseButton.LeftButton, pos=middle)
    QTest.mouseMove(video, middle + QPoint(5, 0))
    assert window._drag_origin is None  # un clic con el pulso movido no salta
    QTest.mouseMove(video, middle + QPoint(video.width() // 4, 3))
    QTest.mouseRelease(video, Qt.MouseButton.LeftButton, pos=middle + QPoint(video.width() // 4, 3))
    wait_for(lambda: abs(window.engine.position - 60) < 1.5)


def test_preview_over_the_time_bar(make_window, movie, music):
    def color_at(second):
        x = round(window.seek.width() * second / 180)
        QTest.mouseMove(window.seek, QPoint(x, window.seek.height() // 2))
        wait_for(lambda: images and abs(images[-1][0] - second) <= 2)
        return images[-1][1].pixelColor(100, 100)

    window = make_window()
    images = []
    window.previews.ready.connect(lambda second, image: images.append((second, image)))
    open_movie(window, movie)
    red, blue = color_at(30), color_at(150)
    assert red.red() > 200 > 60 > red.blue() and blue.blue() > 200 > 60 > blue.red()
    assert window.preview.isVisible() and window.rect().contains(window.preview.geometry())
    assert images[-1][1].width() == 320 and not images[-1][1].hasAlphaChannel()
    assert images[-1][1].format() == QImage.Format.Format_RGB888  # opaca: no se trasluce el vídeo
    window.open_paths(music)  # en la música basta con el tiempo
    wait_for(lambda: window.engine.path == music[0])
    images.clear()
    QTest.mouseMove(window.seek, QPoint(60, 5))
    pause(300)
    assert not window.preview.isVisible() and not images


def test_floating_window(make_window, movie):
    window = make_window()
    open_movie(window, movie)
    size = window.size()
    window.toggle_floating()
    pause(300)
    flag = Qt.WindowType.WindowStaysOnTopHint
    assert window.windowHandle().flags() & flag
    assert window.width() <= 520 and window.height() <= 400 and window.video.isVisible()
    assert not window.menuBar().isVisible() and not window.queue_panel.isVisible()
    before = window.engine.position
    wait_for(lambda: window.engine.position > before + 0.5)  # el vídeo no se corta
    window._hide_timer.timeout.emit()
    window.video.double_clicked.emit()
    pause(200)
    assert window.size() == size and not window.windowHandle().flags() & flag
    assert window.menuBar().isVisible() and window.transport.isVisible() and window.equalizer_button.isVisible()
    window.toggle_floating()
    window.toggle_fullscreen()
    assert window.isFullScreen() and not window._floating
    window.leave_fullscreen()
    window.toggle_floating()
    window.close()
    pause(100)
    assert make_window().size() == size  # al abrir, la ventana de siempre


def test_version_is_shown(make_window):
    from plaython import __version__

    window = make_window()
    assert window.version_label.text() == f"Plaython {__version__}"
    assert window.version_label.isVisible()


@pytest.fixture
def dolby(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("hace falta ffmpeg para crear archivos Dolby")
    paths = []
    for codec in ("ac3", "eac3"):
        paths.append(str(tmp_path / f"dolby.{codec}"))
        source = "aevalsrc=0|0|0|0|0.3*sin(3000*t)|0:c=5.1:d=8:s=48000"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-c:a", codec, paths[-1]], check=True)
    return paths


def test_surround_output_and_equalizer_together(make_window, music, dolby):
    window = make_window()
    window._on_equalizer(equalizer.default() | {"gains": [3.0] * 31})
    window.set_repeat("one")

    def output(channels):
        wait_for(lambda: (window.engine.mpv.audio_out_params or {}).get("channel-count") == channels)
        # Los filtros se ajustan un instante después de abrir la pista, al conocer sus canales.
        wait_for(lambda: len(window.engine.mpv["af"]) == filters)

    for path, upmix in ((music[0], 1), (dolby[0], 0)):
        window.open_paths([path])
        for mode, channels, surround in (("5.1", 6, upmix), ("7.1", 8, upmix), ("headphones", 2, 1)):
            window.set_surround(mode)
            filters = 1 + surround
            output(channels)
    window.close()
    assert make_window().engine._surround == "headphones"


def test_dolby_is_decoded_or_sent_to_the_receiver(make_window, music, dolby):
    window = make_window()
    window.set_surround("headphones")
    window.open_paths([dolby[1], music[0]])
    wait_for(lambda: window.engine.decks[0].channels == 6)
    assert window.engine.details()["Audio"] == "Dolby Digital Plus"
    assert not window.engine.passthrough and window.engine.mpv["af"]
    window.set_passthrough("dolby", "hdmi")  # a mitad de la pista
    wait_for(lambda: window.engine.passthrough)
    assert window.engine.mpv.audio_out_params["format"] == "spdif-eac3"
    assert window.sound_label.text() == "Dolby Digital Plus 5.1"
    assert not window.engine.mpv["af"]
    assert window.engine.details()["Canales"].startswith("5.1")
    window.set_passthrough("dolby", "optical")  # el cable óptico no admite Dolby Digital Plus
    wait_for(lambda: not window.engine.passthrough)
    window.set_passthrough("dolby", "hdmi")
    wait_for(lambda: window.engine.passthrough)
    window.player.next()
    wait_for(lambda: not window.engine.passthrough and window.engine.position > 0)
    assert window.engine.mpv["af"]  # los filtros vuelven con la música normal


def test_channels_of_each_track_are_detected(make_window, tmp_path, dolby):
    window = make_window()
    window.player.toggle()
    assert window.sound_label.isHidden()
    expected = {"mono": "Mono", "stereo": "Estéreo", "2.1": "2.1", "5.1": "5.1", "7.1": "7.1"}
    paths = []
    for layout in expected:
        paths.append(str(tmp_path / f"{layout}.flac"))
        source = f"anullsrc=cl={layout}:r=48000"
        command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-t", "1", "-i", source, paths[-1]]
        subprocess.run(command, check=True)
    seen = []

    def note():
        text = window.sound_label.text()
        if text and text not in seen[-1:]:
            seen.append(text)

    window.engine.position_changed.connect(note)
    window.open_paths([*paths, dolby[0]])  # enlazadas sin pausas: la etiqueta cambia con cada una
    wait_for(lambda: "Dolby Digital 5.1" in seen, 12)
    assert seen == [*expected.values(), "Dolby Digital 5.1"]
    window.player.stop()
    assert window.sound_label.isHidden()


def test_changing_surround_near_the_end_does_not_hang(make_window, music):
    window = make_window()
    window.set_repeat("one")
    window.open_paths(music[:1])  # dura un segundo: siempre está ya decodificada hasta el final
    wait_for(lambda: window.engine.position > 0.3)
    for mode in ("5.1", "7.1", "headphones", "") * 4:
        window.set_surround(mode)
        pause(80)
    before = window.engine.position
    wait_for(lambda: window.engine.position not in (0, before))


def test_format_and_bitrate_are_shown(make_window, music):
    window = make_window()
    window.open_paths(music)
    wait_for(lambda: window.quality_label.text() == "PCM · Sin pérdida · 16 bits · 8 kHz · 128 kb/s")
    window.player.stop()
    assert window.quality_label.isHidden()


def test_a_track_that_ends_before_queueing_the_next_does_not_stall(make_window, music, monkeypatch):
    window = make_window()
    original = window.engine.set_next

    def late(path):
        # Como si el programa estuviera ocupado: sin atender avisos hasta que mpv acaba.
        limit = time.monotonic() + 5
        while not window.engine.mpv.idle_active and time.monotonic() < limit:
            time.sleep(0.02)
        original(path)

    heard = []
    window.player.track_changed.connect(lambda t: heard.append(t["title"]))
    monkeypatch.setattr(window.engine, "set_next", late)
    window.open_paths(music)
    wait_for(lambda: not window.player.active)
    assert heard == ["a", "b", "c"]


def test_new_versions_are_announced(make_window, monkeypatch):
    from plaython import updates

    asked = []
    monkeypatch.setattr(updates, "latest", lambda: asked.append(1) or "99.0.0")
    window = make_window()
    window.check_updates()
    wait_for(lambda: "99.0.0" in window.version_label.text())
    window.close()
    window = make_window()
    window.check_updates()  # el mismo día no vuelve a conectarse
    assert "99.0.0" in window.version_label.text() and len(asked) == 1

    def fail():
        raise OSError

    monkeypatch.setattr(updates, "latest", fail)
    window.check_updates(asked=True)
    wait_for(lambda: "No se pudo" in window.statusBar().currentMessage())
    monkeypatch.setattr(updates, "channel", lambda: "apt")
    window = make_window()
    window.check_updates()  # con apt avisa el sistema
    assert "99.0.0" not in window.version_label.text()


def test_the_appimage_offers_to_install_itself_once(make_window, monkeypatch):
    from plaython import integration

    done = []
    monkeypatch.setattr(integration, "available", lambda: True)
    monkeypatch.setattr(integration, "installed", lambda: "")
    monkeypatch.setattr(integration, "install", lambda: done.append(1))
    window = make_window()
    window.offer_install()
    (box,) = window.findChildren(QMessageBox)
    box.defaultButton().click()
    assert done == [1]
    wait_for(lambda: not window.findChildren(QMessageBox))
    window.offer_install()  # ya se preguntó
    assert not window.findChildren(QMessageBox)
    monkeypatch.setattr(integration, "installed", lambda: "0.0.1")
    window.settings.setValue("install_asked", "0.0.1")
    window.offer_install()  # esta es más nueva que la instalada
    assert "0.0.1" in window.findChildren(QMessageBox)[0].text()


def test_sound_buttons_next_to_the_controls(make_window, music, dolby, tmp_path):
    dts = str(tmp_path / "pelicula.dts")
    source = "aevalsrc=0.1*sin(900*t)|0|0|0|0|0:c=5.1(side):d=8:s=48000"
    command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-c:a", "dca", "-strict", "-2", dts]
    subprocess.run(command, check=True)
    window = make_window()
    codecs = window.codec_buttons

    def states():
        return [b.property("state") or "" for b in (window.surround_button, codecs["dolby"], codecs["dts"])]

    assert states() == ["", "", ""]
    assert window.minimumSizeHint().width() <= 960  # media pantalla Full HD
    window.equalizer_button.click()
    assert window._equalizer.isVisible()
    window._equalizer._apply_preset("Rock")
    wait_for(lambda: window.equalizer_button.property("state") == "set")
    choices = [a for a in window.surround_button.menu().actions() if a.text() == "Auriculares (altavoces virtuales)"]
    choices[0].trigger()
    assert window.engine._surround == "headphones" and states() == ["set", "", ""]
    window.open_paths([dolby[0], dts, music[0]])
    wait_for(lambda: states() == ["set", "playing", ""])
    assert "Dolby Digital 5.1" in codecs["dolby"].toolTip()
    window.set_passthrough("dts", "hdmi")  # solo DTS: el Dolby que suena no cambia
    assert not window.engine.passthrough and states() == ["set", "playing", "set"]
    window.player.next()
    wait_for(lambda: states() == ["set", "", "playing"] and window.engine.passthrough)
    window.player.next()
    wait_for(lambda: states() == ["set", "", "set"] and not window.engine.passthrough)
    window.toggle_mini()
    assert codecs["dts"].isHidden() and not window.equalizer_button.isHidden()
    wait_for(lambda: window.width() < 800)
    window.toggle_mini()
    window.close()
    window.settings.setValue("passthrough", "optical")  # el ajuste único de antes
    window.settings.remove("passthrough_dolby")
    window = make_window()
    assert window._passthrough == {"dolby": "optical", "dts": "hdmi"}


def test_privacy_matches_how_it_was_installed(make_window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "exec", lambda box: shown.append(box.text()))
    window = make_window()
    for channel in ("apt", "appimage"):
        monkeypatch.setattr("plaython.updates.channel", lambda channel=channel: channel)
        window.privacy()
    assert all("no recoge datos" in text and "MusicBrainz" in text for text in shown)
    assert ["una vez al día" in text for text in shown] == [False, True]


def test_shows_the_memory_in_use(make_window):
    window = make_window()
    label, number, unit = window.memory_label.text().split()
    assert (label, unit) == ("RAM", "MB") and 20 < int(number) < 4000
    assert window.memory_label.isVisible()
    window.memory_label.clear()
    wait_for(lambda: window.memory_label.text())
    window.toggle_mini()
    assert not window.memory_label.isVisible()


def test_welcome_asks_once_before_going_online(make_window, monkeypatch):
    checks = []
    monkeypatch.setattr("plaython.updates.channel", lambda: "appimage")
    monkeypatch.setattr(MainWindow, "check_updates", lambda self, asked=False: checks.append(asked))
    window = make_window()
    window.welcome()
    (box,) = window.findChildren(WelcomeDialog)
    assert box.isVisible() and box.covers.isChecked() and box.updates.isChecked()
    assert not window.online_covers and not checks  # mientras tanto, sin conexión
    box.reject()
    assert not window.online_covers and not checks
    window.close()

    window = make_window()  # no se aceptó: vuelve a salir, con lo de antes marcado
    window.welcome()
    (box,) = window.findChildren(WelcomeDialog)
    assert box.covers.isChecked()
    box.updates.setChecked(False)
    box.accept()
    assert window.online_covers and window.online_action.isChecked() and not window.notices_action.isChecked()
    assert checks == [False]
    window.close()

    window = make_window()
    window.welcome()
    assert not window.findChildren(WelcomeDialog) and len(checks) == 2
    assert window.online_covers and not window.notices_action.isChecked()


def test_welcome_leaves_updates_to_apt(make_window, monkeypatch):
    monkeypatch.setattr("plaython.updates.channel", lambda: "apt")
    window = make_window()
    window.welcome()
    (box,) = window.findChildren(WelcomeDialog)
    assert box.updates is None
    box.covers.setChecked(False)
    box.accept()
    assert not window.online_covers
    assert window.settings.value("online_covers", type=bool) is False
