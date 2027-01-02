"""Lo nuevo de la 0.13 con la ventana y el motor reales: letras, carpetas, privado, bloqueo, discos y tele."""

import json
import os
import shutil
import subprocess
import threading

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QCloseEvent, QKeyEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from plaython import castdialog, casting, mainwindow, subtitles, vault
from plaython.dialogs import DiscDialog
from plaython.private import PasswordDialog, PinDialog
from plaython.subtitledialogs import STYLE, SubtitleSearchDialog
from tests.test_app import pause, wait_for
from tests.test_core import make_wav

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="necesita ffmpeg")


def make_video(path, seconds=20):
    command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=320x180:rate=10:duration={seconds}"]
    command += ["-f", "lavfi", "-i", f"sine=duration={seconds}", "-c:v", "mpeg4", "-c:a", "aac", str(path)]
    subprocess.run(command, check=True)
    return str(path)


# Letras


def test_lyrics_follow_the_song(make_window, tmp_path):
    song = make_wav(tmp_path / "a.wav", seconds=30)
    (tmp_path / "a.lrc").write_text("[00:00]uno\n[00:10]dos\n[00:20]tres", "utf-8")
    plain = make_wav(tmp_path / "b.wav", seconds=30)
    window = make_window()
    window.resize(1000, 700)
    window.show_now_playing()
    window.open_paths([song, plain])
    wait_for(lambda: window.engine.position > 0)
    assert window.lyrics.isVisible() and window.lyrics.count() == 3
    spot = window.lyrics.visualItemRect(window.lyrics.item(1)).center()
    QTest.mouseClick(window.lyrics.viewport(), Qt.MouseButton.LeftButton, pos=spot)
    wait_for(lambda: window.engine.position >= 10)
    wait_for(lambda: window.lyrics.item(1).foreground().color().name() == "#ffffff")
    assert window.lyrics.item(0).foreground().color().name() != "#ffffff"
    window.splitter.setSizes([450, 300, 250])  # no caben las dos: queda la carátula
    wait_for(lambda: not window.lyrics.isVisible())
    window.splitter.setSizes([150, 680, 170])
    wait_for(lambda: window.lyrics.isVisible())
    window.player.next()
    wait_for(lambda: window.player.current["path"] == plain)
    assert not window.lyrics.isVisible() and window.cover.isVisible()
    window.player.previous()
    wait_for(lambda: window.lyrics.isVisible())
    window.lyrics_action.trigger()
    assert not window.lyrics.isVisible()


def test_lyrics_from_internet_only_if_asked(make_window, tmp_path, monkeypatch):
    asked = []
    track = {"path": "/x/a.mp3", "kind": "audio", "artist": "Ana", "title": "Mar", "album": "", "duration": 9.0}

    def fetch(folder, found):
        asked.append(found["title"])
        return False

    monkeypatch.setattr(mainwindow.lyrics, "fetch", fetch)
    window = make_window()
    window.player.queue.items, window.player.queue.index = [track], 0
    window._show_lyrics()
    pause(50)
    assert not asked
    window.player.private_session = True
    window.set_online_lyrics(True)
    pause(50)
    assert not asked
    window.player.private_session = False
    window._show_lyrics()
    wait_for(lambda: asked == ["Mar"])
    wait_for(lambda: "No hay letra" in window.statusBar().currentMessage())
    window.player.queue.items, window.player.queue.index = [], -1


# Sonido


def test_leveling_measures_and_applies(make_window, tmp_path):
    quiet = make_wav(tmp_path / "a.wav", seconds=20)
    window = make_window()
    window.open_paths([quiet])
    wait_for(lambda: window.engine.position > 0)
    window.set_leveling("track")
    wait_for(lambda: window.library.gain(quiet, os.path.getmtime(quiet)) is not None)
    gain = window.library.gain(quiet, os.path.getmtime(quiet))
    wait_for(lambda: abs(window.engine.mpv["replaygain-fallback"] - gain) < 0.01)
    assert window.engine.mpv["replaygain"] == "track"
    window.set_leveling("")
    assert window.engine.mpv["replaygain"] is False or window.engine.mpv["replaygain"] == "no"
    window.close()
    window = make_window()
    assert window.player.leveling == ""


def test_missing_sound_device_falls_back(make_window, monkeypatch):
    window = make_window()
    window.set_device("pipewire/auriculares", "Auriculares")
    assert window.engine.mpv["audio-device"] == "auto"
    window._fill_devices()
    checked = [a.text() for a in window.device_menu.actions() if a.isChecked()]
    assert checked == ["Auriculares (no está conectada)"]
    here = [("pipewire/auriculares", "Auriculares")]
    monkeypatch.setattr(window.engine, "devices", lambda: here)
    window.engine._use_device()
    assert all(deck.mpv["audio-device"] == "pipewire/auriculares" for deck in window.engine.decks)
    here.clear()
    window.engine._use_device()
    assert window.engine.mpv["audio-device"] == "auto"


# Carpetas


def test_folder_view(make_window, tmp_path):
    for name in ("raiz.wav", "Viaje/1.wav", "Viaje/Noche/2.wav"):
        make_wav(tmp_path / "m" / name)
    window = make_window()
    window.library.add_folder(str(tmp_path / "m"))
    window.start_scan()
    wait_for(lambda: len(window.model.rows) == 3)
    window.show_view("folders")  # con una sola, entra directo
    assert window.folder_list.count() == 1 and [t["title"] for t in window.model.rows] == ["raiz"]
    assert not window.back.isVisible()
    window.folder_list.itemActivated.emit(window.folder_list.item(0))
    assert window.view == ("folders", str(tmp_path / "m" / "Viaje")) and window.back.isVisible()
    window.search.setText("2")
    assert [t["title"] for t in window.model.rows] == ["2"]  # busca también adentro
    window.search.clear()
    window.back.click()
    assert window.view == ("folders", str(tmp_path / "m"))
    make_wav(tmp_path / "otra" / "x.wav")
    window.library.add_folder(str(tmp_path / "otra"))
    window.start_scan()
    wait_for(lambda: window._scan is None)
    window.show_view("folders")
    assert window.view == ("folders", None) and window.folder_list.count() == 2
    assert window.sidebar.currentItem().text(0) == "Carpetas"
    window.show_view("songs")
    assert window.sidebar.currentItem().text(0) == "Canciones"
    assert not window.folder_list.isVisible() and window.table.isVisible()


# Privado


@pytest.fixture
def cheap(monkeypatch):
    monkeypatch.setitem(vault.SCRYPT, "n", 2**10)
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)


@needs_ffmpeg
def test_private_video(make_window, tmp_path, cheap, monkeypatch):
    path = make_video(tmp_path / "secreto.mp4")
    with open(path, "rb") as file:
        original = file.read()
    window = make_window()
    window.show_view("private")
    assert window.empty_button.text() == "Crear la contraseña…"
    window.vault.create("clave1")
    window.show_view("private")
    window.make_private([path])
    wait_for(lambda: window._vault_thread is None)
    assert not os.path.exists(path) and [t["title"] for t in window.model.rows] == ["secreto"]
    window._play_row(0)
    wait_for(lambda: window.engine.position > 0)
    window.engine.seek(12)
    wait_for(lambda: window.engine.position >= 12)
    # No asoma en ningún lado
    assert window.windowTitle() == "Plaython"
    window.set_favorite(window.model.rows)
    window._save()
    assert json.loads(window.settings.value("session"))["paths"] == []
    window.cast_to_tv()
    assert window._cast is None
    with open(tmp_path / "lib.db", "rb") as file:
        assert b"secreto" not in file.read()
    # Al cerrarlo, se deja de ver
    window.close_vault()
    assert not window.player.active and not window.player.queue.items and not window.model.rows
    assert window.empty_button.text() == "Abrir con la contraseña…"
    assert window.vault.open("clave1")
    window.show_view("private")
    out = tmp_path / "fuera"
    out.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(out))
    window._take_out(list(window.model.rows))
    wait_for(lambda: window._vault_thread is None)
    assert (out / "secreto.mp4").read_bytes() == original and not window.vault.items()


def test_private_keeps_the_original_if_it_fails(make_window, music, cheap, monkeypatch):
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warned.append(args[-1]))
    window = make_window()
    window.vault.create("clave1")

    def full(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(window.vault, "add", full)
    window.make_private(music[:1])
    wait_for(lambda: window._vault_thread is None)
    assert os.path.exists(music[0]) and "no hay espacio" in warned[0]


def test_password_dialog(make_window, cheap):
    window = make_window()
    create = PasswordDialog(None, window)
    create.new.setText("abc")
    create._on_accept()
    assert create.error.text() and not create.result()
    create.new.setText("clave1")
    create.again.setText("clave2")
    create._on_accept()
    assert "iguales" in create.error.text()
    create.again.setText("clave1")
    create._on_accept()
    assert "casilla" in create.error.text()
    create.understood.setChecked(True)
    create._on_accept()
    assert create.result() == PasswordDialog.DialogCode.Accepted
    window.vault.create("clave1")
    window.vault.close()
    enter = PasswordDialog(window.vault.open, window)
    enter.old.setText("mala")
    enter._on_accept()
    assert not enter.result() and not window.vault.is_open
    enter.old.setText("clave1")
    enter._on_accept()
    assert enter.result() and window.vault.is_open


def test_private_session_leaves_no_trace(make_window, music, tmp_path):
    window = make_window()
    window.library.add_folder(str(tmp_path / "m"))
    window.start_scan()
    wait_for(lambda: len(window.model.rows) == 3)
    window.open_paths(music[:1])
    window.private_action.trigger()
    assert window.private_label.isVisible()
    window.open_paths(music[1:2])
    wait_for(lambda: window.engine.position > 0)
    wait_for(lambda: not window.player.active)
    assert not window.library.track(music[1])["plays"]
    window._save()
    assert json.loads(window.settings.value("session"))["paths"] == music[:1]  # lo de antes de empezar
    window.private_action.trigger()
    assert not window.private_label.isVisible() and not window.player.queue.items


# Bloqueo para niños


def test_kids_lock(make_window, tmp_path, monkeypatch):
    window = make_window()
    window.open_paths([make_wav(tmp_path / "larga.wav", seconds=60)])
    wait_for(lambda: window.engine.position > 0)
    monkeypatch.setattr(PinDialog, "exec", lambda self: self.pin.setText("1234") or self.DialogCode.Accepted)
    window.lock_for_kids()
    assert window.kids.active and window.kids.button.isVisible()
    volume = window.volume.value()
    QTest.keyClick(window, Qt.Key.Key_Space)
    QTest.mouseClick(window.play_button, Qt.MouseButton.LeftButton)
    centre = QPointF(window.volume.rect().center())
    wheel = QWheelEvent(
        centre,
        window.volume.mapToGlobal(centre),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(window.volume, wheel)
    QApplication.sendEvent(window, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_M, Qt.KeyboardModifier.NoModifier))
    pause(100)
    assert window.player.playing and window.volume.value() == volume and not window._muted
    closing = QCloseEvent()
    QApplication.sendEvent(window, closing)
    assert window.isVisible() and not closing.isAccepted()
    # El candado pide el PIN, y ahí sí se puede escribir
    QTest.mouseClick(window.kids.button, Qt.MouseButton.LeftButton)
    dialog = window.kids._asking
    wait_for(dialog.isVisible)
    QTest.keyClicks(dialog.pin, "9999")
    QTest.keyClick(dialog.pin, Qt.Key.Key_Return)
    assert window.kids.active and dialog.error.text()
    QTest.keyClicks(dialog.pin, "1234")
    QTest.keyClick(dialog.pin, Qt.Key.Key_Return)
    wait_for(lambda: not window.kids.active)
    assert not window.kids.button.isVisible()
    QTest.mouseClick(window.play_button, Qt.MouseButton.LeftButton)
    assert not window.player.playing


def test_pin_has_to_be_digits(app):
    dialog = PinDialog()
    for text in ("", "12", "abcd"):
        dialog.pin.setText(text)
        dialog._on_accept()
        assert not dialog.result()
    dialog.pin.setText("0000")
    dialog._on_accept()
    assert dialog.result()


# Subtítulos


def test_subtitle_look(make_window):
    window = make_window()
    window.show_subtitle_style()
    look = window._subtitle_look
    look.sliders["scale"].setValue(20)
    look.checks["force"].setChecked(True)
    look._set("color", "#ffee00")
    assert window.engine.mpv["sub-scale"] == 2
    assert window.engine.mpv["sub-color"].upper() == "#FFFFEE00"
    assert window.engine.mpv["sub-ass-override"] == "force"
    window.close()
    window = make_window()
    assert window.engine.mpv["sub-scale"] == 2
    window.show_subtitle_style()
    window._subtitle_look.reset()
    assert window._subtitle_style == STYLE and window.engine.mpv["sub-scale"] == 1
    assert window.engine.mpv["sub-ass-override"] != "force"


def test_subtitle_search_window(make_window, tmp_path, monkeypatch):
    window = make_window()
    video = tmp_path / "Mar.2020.mkv"
    video.write_bytes(b"x")
    dialog = SubtitleSearchDialog(str(video), str(tmp_path / "o"), window.settings, window)
    dialog.search()
    assert "clave" in dialog.status.text()
    found = [{"file": 7, "name": "Mar.2020", "exact": True, "downloads": 3, "language": "es"}]
    monkeypatch.setattr(subtitles.Client, "search", lambda *_: found)
    monkeypatch.setattr(subtitles.Client, "download", lambda *_: b"1\n00:00:01,000 --> 00:00:02,000\nHola\n")
    dialog.key.setText("k")
    dialog.search()
    wait_for(lambda: dialog.results.count() == 1 and dialog._job is None)
    saved = []
    dialog.downloaded.connect(saved.append)
    dialog.load_button.click()
    wait_for(lambda: saved and dialog._job is None)
    assert saved == [str(tmp_path / "Mar.2020.es.srt")]
    dialog.close()


# Discos y tele


@pytest.mark.skipif(not (shutil.which("dvdauthor") and shutil.which("ffmpeg")), reason="necesita dvdauthor y ffmpeg")
def test_dvd(make_window, tmp_path, monkeypatch):
    for name, seconds in (("t1", 12), ("t2", 24)):
        command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=720x576:rate=25:duration={seconds}"]
        command += [
            "-f",
            "lavfi",
            "-i",
            f"sine=duration={seconds}",
            "-target",
            "pal-dvd",
            str(tmp_path / f"{name}.mpg"),
        ]
        subprocess.run(command, check=True)
    (tmp_path / "d.xml").write_text(
        f'<dvdauthor><vmgm/><titleset><titles><pgc><vob file="{tmp_path}/t1.mpg" chapters="0,5"/></pgc>'
        f'<pgc><vob file="{tmp_path}/t2.mpg"/></pgc></titles></titleset></dvdauthor>'
    )
    disc = tmp_path / "Viaje"
    subprocess.run(
        ["dvdauthor", "-o", str(disc), "-x", str(tmp_path / "d.xml")],
        check=True,
        capture_output=True,
        env={**os.environ, "VIDEO_FORMAT": "PAL"},
    )
    offered = []

    def choose(self):
        offered.extend(self.list.item(row).text() for row in range(self.list.count()))
        assert self.chosen == 1  # el más largo
        return self.DialogCode.Accepted

    monkeypatch.setattr(DiscDialog, "exec", choose)
    window = make_window()
    window.open_paths([str(disc / "VIDEO_TS")])
    wait_for(lambda: window.player.active and window.engine.position > 0)
    assert len(offered) == 2 and "2 capítulos" in offered[0]
    assert window.player.current["title"] == "Viaje · Título 2"
    wait_for(lambda: 23 < window.engine.duration < 26)
    window._save()
    assert json.loads(window.settings.value("session"))["paths"] == []


def later(work):
    """Desde otro hilo, como avisa el envío de verdad."""
    thread = threading.Timer(0.05, work)
    thread.start()
    return thread


def test_cast_window(make_window, tmp_path, monkeypatch):
    orders = []

    class Fake:
        def __init__(self, device, path, title, position, notify):
            self.device, self.notify = device, notify
            later(lambda: [notify("loading", 0, 0), notify("playing", 30, 60)])

        def order(self, *what):
            orders.append(what)

        def close(self):
            orders.append("close")

    tv = casting.Device(casting.DLNA, "Living", "10.0.0.2", 80)
    monkeypatch.setattr(castdialog.casting, "find", lambda: [tv])
    monkeypatch.setattr(castdialog.casting, "Cast", Fake)
    window = make_window()
    window.cast_to_tv()
    assert window._cast is None  # sin nada abierto no hay qué enviar
    window.open_paths([make_wav(tmp_path / "larga.wav", seconds=60)])
    wait_for(lambda: window.engine.position > 0)
    window.cast_to_tv()
    wait_for(lambda: window._cast.send.isEnabled())
    window._cast.send.click()
    wait_for(lambda: not window.player.playing)
    window._cast.play_button.click()
    assert orders == [("pause",)]
    window._cast.close()
    assert orders[-1] == "close"
    wait_for(lambda: abs(window.engine.position - 30) < 1)  # sigue aquí por donde iba allá
    window.cast_to_tv()  # cerrarla mientras busca no cuelga ni rompe
    window._cast.close()
    pause(100)


def test_cast_failure_is_explained(make_window, tmp_path, monkeypatch):
    tv = casting.Device(casting.DLNA, "Living", "10.0.0.2", 80)
    monkeypatch.setattr(castdialog.casting, "find", lambda: [tv])
    monkeypatch.setattr(castdialog.casting, "Cast", lambda *a: later(lambda: a[-1]("unreachable", 0, 0)))
    window = make_window()
    window.open_paths([make_wav(tmp_path / "larga.wav", seconds=60)])
    wait_for(lambda: window.engine.position > 0)
    window.cast_to_tv()
    wait_for(lambda: window._cast.send.isEnabled())
    window._cast.send.click()
    wait_for(lambda: "cortafuegos" in window._cast.note.text())
    assert window.player.playing
