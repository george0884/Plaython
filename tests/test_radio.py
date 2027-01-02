"""Radio: el directorio, la canción que anuncia la emisora y la vista."""

import http.server
import json
import shutil
import subprocess
import threading

import pytest
from PySide6.QtCore import Qt

from plaython import covers, lyrics, radio
from plaython.radiopage import FAVORITES

from .test_app import pause, wait_for


def answer(name, url="http://x/1", tags="rock,pop", codec="MP3", state="Salta"):
    return {"name": name, "url_resolved": url, "tags": tags, "codec": codec, "bitrate": 96, "state": state}


SUR = {"url": "http://x/sur", "name": "Radio Sur", "tags": ["rock"], "place": "Salta", "codec": "MP3", "bitrate": 96}


def test_directory(tmp_path, monkeypatch):
    asked = []
    sent = [answer(" Radio  Sur "), answer("Otra", "http://x/1"), answer("Tele", "http://x/2", codec="AAC,H.264")]
    sent += [
        answer("", "http://x/3"),
        answer("Mala", "file:///etc/passwd"),
        answer("Norte", "https://x/4", "Cumbia", state=""),
    ]

    def get(url, limit):
        asked.append(url)
        if len(asked) == 1:
            raise OSError  # un servidor apagado: contesta otro
        return json.dumps(sent).encode()

    monkeypatch.setattr(radio, "_get", get)
    found = radio.stations(tmp_path, "AR")
    assert [station["name"] for station in found] == ["Radio Sur", "Norte"]
    assert len(asked) == 2 and "countrycode=AR" in asked[1]
    assert radio.stations(tmp_path, "AR") == found and len(asked) == 2  # de la copia guardada
    assert [s["name"] for s in radio.matching(found, "salta ROCK")] == ["Radio Sur"]
    assert [s["name"] for s in radio.matching(found, genre="cumbia")] == ["Norte"]
    assert radio.regions(found) == ["Salta"]
    assert [s["name"] for s in radio.matching(found, region="Salta")] == ["Radio Sur"]
    assert [s["name"] for s in radio.matching(found, region=radio.NOWHERE)] == ["Norte"]
    named = [*found, {**SUR, "name": "FM Salta Rosario", "place": ""}]  # no dice la provincia, pero está en el nombre
    assert len(radio.matching(named, region="Salta")) == 2
    assert [s["name"] for s in radio.matching(named, city=" rosário ")] == ["FM Salta Rosario"]
    monkeypatch.setattr(radio, "_get", lambda url, limit: (_ for _ in ()).throw(OSError()))
    assert radio.stations(tmp_path, "UY") is None
    monkeypatch.setattr(radio, "FRESH", -1)
    assert radio.stations(tmp_path, "AR") == found  # sin conexión, la copia aunque sea vieja


@pytest.mark.parametrize(
    "name, tags, dial",
    [
        ("La 100 - 99.9 FM", [], ("FM", "99.9")),
        ("Aspen 102,3", [], ("FM", "102.3")),
        ("Mitre AM 790. AAC Alta", [], ("AM", "790")),
        ("LU2 AM 1030", [], ("AM", "1030")),
        ("Radio 750", ["am"], ("AM", "750")),
        ("FM Norte", [], ("FM", "")),
        ("Neverland 128", ["anime"], ("", "")),
        ("Radio Amanecer", [], ("", "")),
    ],
)
def test_dial(name, tags, dial):
    station = {**SUR, "name": name, "tags": tags}
    assert radio.dial(station) == dial
    assert radio.matching([station], band=dial[0] or radio.NOWHERE) == [station]


def test_countries():
    names = dict(radio.countries())
    assert names["AR"] == "Argentina" and "Brazil" in names["BR"] and len(names) > 200


@pytest.mark.parametrize(
    "text, song",
    [
        ("Soda Stereo - Prófugos", ("Soda Stereo", "Prófugos")),
        ("Noticias del día", ("", "Noticias del día")),
        ('Blur - text="Song 2" song_spot="M" length="00:02:01"', ("Blur", "Song 2")),
        ('title="",artist="" text="Blur - Song 2"', ("Blur", "Song 2")),
        ("Radio Sur", None),
        ("Radio Sur - 99.9 FM", None),
        (" - ", None),
        ("http://radio.sur", None),
    ],
)
def test_what_the_station_says(text, song):
    assert radio.song(text, "Radio Sur") == song


def test_lyrics_of_a_song_on_the_radio(tmp_path, monkeypatch):
    asked = []

    def get(url, limit):
        asked.append(url)
        return json.dumps([{"artistName": "Soda Stereo", "duration": 300, "plainLyrics": "Somos"}]).encode()

    monkeypatch.setattr(lyrics, "_get", get)
    track = {**radio.track(SUR), "song": ("Soda Stereo", "Prófugos")}
    assert not lyrics.should_fetch(tmp_path, radio.track(SUR))  # el nombre de la emisora no es una canción
    assert lyrics.fetch(tmp_path, radio.on_air(track)) and lyrics.cached(tmp_path, radio.on_air(track)) == [
        (None, "Somos")
    ]
    assert all("/search?" in url for url in asked)


@pytest.fixture
def station(tmp_path, monkeypatch):
    """Una emisora de verdad en este equipo: MP3 sin fin, con la canción dentro de la señal como las de internet."""
    if not shutil.which("ffmpeg"):
        pytest.skip("hace falta ffmpeg")
    monkeypatch.setattr(covers, "fetch", lambda folder, track: None)
    sound = tmp_path / "tono.mp3"
    source = ("-f", "lavfi", "-i", "sine=frequency=300:duration=60", "-b:a", "64k")
    subprocess.run(["ffmpeg", "-loglevel", "error", *source, str(sound)], check=True)
    data, titles = sound.read_bytes(), ["Soda Stereo - Prófugos"]
    stop = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("icy-name", "Radio Sur")
            self.send_header("icy-metaint", "4000")
            self.end_headers()
            try:
                end = 16000 if self.path.endswith("corta") else len(data) - 4000
                for start in range(0, end, 4000):
                    text = f"StreamTitle='{titles[0]}';".encode()
                    size = -(-len(text) // 16)
                    self.wfile.write(data[start : start + 4000] + bytes([size]) + text.ljust(size * 16, b"\0"))
                    if stop.wait(0.05):
                        return
            except OSError:
                pass

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield {**SUR, "url": f"http://127.0.0.1:{server.server_port}/vivo"}, titles
    stop.set()
    server.shutdown()
    server.server_close()


def test_choose_a_country_and_listen(make_window, station, monkeypatch):
    played, titles = station
    asked = []

    def stations(folder, country):
        asked.append(country)
        return [played, {**SUR, "url": "http://x/2", "name": "Norte", "tags": ["cumbia"]}]

    monkeypatch.setattr(radio, "stations", stations)
    window = make_window()
    window.show_view("radio")
    page = window.radio
    pause(100)
    assert not asked and "Elige tu país" in page.note.text()  # sin elegir, no se conecta
    page.place.setCurrentIndex(page.place.findData("AR"))
    page._choose()
    wait_for(lambda: page.table.rowCount() == 2)
    assert asked == ["AR"] and window.count.text() == "2 emisoras"
    page.city.setText("norte")
    assert page.table.rowCount() == 1 and window.settings.value("radio_city") == "norte"
    page.city.clear()
    window.search.setText("sur")
    assert page.table.rowCount() == 1
    page._toggle(0)
    assert page.table.item(0, 0).text() == "♥"

    page.table.cellDoubleClicked.emit(0, 1)
    wait_for(lambda: "Prófugos" in window.info.text())
    assert window.info.text() == "Prófugos\nSoda Stereo · Radio Sur"
    wait_for(lambda: window.total.text() == "En vivo")
    assert window.queue_list.item(0).text() == "Radio Sur"
    titles[0] = "Noticias"
    wait_for(lambda: window.info.text() == "Noticias\nRadio Sur")
    session = window._session()
    assert session["position"] == 0 and page.saved.find(session["paths"][0])["title"] == "Radio Sur"

    page.place.setCurrentIndex(page.place.findData(FAVORITES))
    window.search.clear()
    page._choose()
    assert [page.table.item(row, 1).text() for row in range(page.table.rowCount())] == ["Radio Sur"]
    page._toggle(0)
    assert "♥" in page.note.text()
    assert (
        window.radio.place.itemData(0) == ""
        and page.table.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
    )


def test_radio_without_internet(make_window, monkeypatch):
    monkeypatch.setattr(radio, "stations", lambda folder, country: None)
    window = make_window()
    window.settings.setValue("radio_place", "AR")
    window.show_view("radio")
    wait_for(lambda: "No se pudo" in window.radio.note.text())
    assert not window.radio.retry.isHidden()


def test_private_session_forgets_the_station(make_window, station):
    played, _ = station
    window = make_window()
    window.player.private_session = True
    window._play_station(played)
    assert not window.radio.saved.recent
    window.player.private_session = False
    window._play_station(played)
    assert window.radio.saved.recent[0]["name"] == "Radio Sur"


def test_radio_comes_back_after_a_cut(make_window, station, monkeypatch):
    played, _ = station
    monkeypatch.setattr("plaython.player.LIVE_MINIMUM", 1)
    window = make_window()
    window._play_station({**played, "url": played["url"] + "/corta"})  # manda dos segundos y cuelga
    wait_for(lambda: window.engine.position > 1.2)
    assert window.desktop._adaptor.metadata()["xesam:title"] == "Prófugos"
    wait_for(lambda: window.engine.position < 0.8)
    wait_for(lambda: window.engine.position > 0.9)
    assert window.player.active and window.player.playing
