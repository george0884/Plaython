"""Letras, volumen parejo, privado, subtítulos y envío a la tele, sin ventana. Las teles son de mentira."""

import datetime
import http.server
import json
import os
import re
import socket
import ssl
import struct
import threading
import time
import urllib.request

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from plaython import casting, discs, loudness, lyrics, subtitles, vault
from plaython.library import Library, natural
from plaython.subtitledialogs import STYLE, mpv_style, read_style
from tests.test_core import make_wav

# Letras


def test_lyrics_parse():
    text = "[ar:Ana]\n[offset:+500]\n[00:12.50]Hola\n[01:00.5][00:20]Coro\n[00:30.000]\nsin tiempo\n"
    assert lyrics.parse(text) == [(12.0, "Hola"), (19.5, "Coro"), (29.5, ""), (60.0, "Coro")]
    assert lyrics.parse("\n[ti:x]\nuna\n\ndos\n\n") == [(None, "una"), (None, ""), (None, "dos")]
    assert lyrics.parse("") == []
    lines = lyrics.parse("[00:10]a\n[00:20]b")
    assert [lyrics.line_at(lines, second) for second in (0, 10, 15, 99)] == [-1, 0, 0, 1]
    assert lyrics.line_at(lyrics.parse("a\nb"), 50) == -1


def test_lyrics_beside_the_song(tmp_path):
    song = make_wav(tmp_path / "uno.wav")
    assert lyrics.local(song) == []
    (tmp_path / "uno.txt").write_bytes("Canción".encode("cp1252"))
    assert lyrics.local(song) == [(None, "Canción")]
    (tmp_path / "uno.lrc").write_text("[00:01]Ya", "utf-8")
    assert lyrics.local(song) == [(1.0, "Ya")]
    assert lyrics.local("http://radio/x") == []


def test_lyrics_from_internet(tmp_path, monkeypatch):
    track = {"path": "/x.mp3", "kind": "audio", "artist": "Ana", "title": "Mar (Live)", "album": "", "duration": 100.4}
    asked = []

    def answer(url, limit):
        asked.append(url)
        if "/get?" in url:
            raise urllib.error.HTTPError(url, 404, "", {}, None)
        return json.dumps(
            [
                {"artistName": "Otra", "duration": 100, "plainLyrics": "no"},
                {"artistName": "Ana", "duration": 180, "plainLyrics": "no"},
                {"artistName": "ana", "duration": 101, "syncedLyrics": "[00:05]sí"},
            ]
        ).encode()

    monkeypatch.setattr(lyrics, "_get", answer)
    assert lyrics.should_fetch(tmp_path, track)
    assert lyrics.fetch(tmp_path, track)
    assert "track_name=Mar&" in asked[0] and "duration=100" in asked[0]
    assert lyrics.cached(tmp_path, track) == [(5.0, "sí")]
    assert not lyrics.should_fetch(tmp_path, track)
    # Lo que no está se anota; un corte de red, no
    other = {**track, "title": "Nada"}
    monkeypatch.setattr(lyrics, "_get", lambda url, limit: (_ for _ in ()).throw(OSError()))
    assert not lyrics.fetch(tmp_path, other) and lyrics.should_fetch(tmp_path, other)
    monkeypatch.setattr(lyrics, "_get", lambda url, limit: b"[]" if "search" in url else b"{}")
    assert not lyrics.fetch(tmp_path, other) and not lyrics.should_fetch(tmp_path, other)
    lyrics.retry(tmp_path, other)
    assert lyrics.should_fetch(tmp_path, other)
    assert not lyrics.should_fetch(tmp_path, {**track, "artist": "", "duration": 0})


def test_lyrics_without_the_artist(tmp_path, monkeypatch):
    def song(artist, duration, text="[00:01]sí", name="Sur"):
        return {"trackName": name, "artistName": artist, "duration": duration, "syncedLyrics": text}

    asked, answers = [], []

    def answer(url, limit):
        asked.append(url)
        return b"{}" if "/get?" in url else json.dumps(answers).encode()

    monkeypatch.setattr(lyrics, "_get", answer)
    track = {
        "path": "/m/x.mp3",
        "kind": "audio",
        "artist": "",
        "title": "Sur (2016 Remaster)",
        "album": "",
        "duration": 200.0,
    }
    # Casi todas las que duran lo mismo son de Luna: es esa, aunque haya otra con distinta duración
    answers[:] = [song("Otro", 90, "[00:01]no"), song("Luna", 201), song("luna", 200), song("Raro", 199, "[00:01]no")]
    assert lyrics.fetch(tmp_path, track) and lyrics.cached(tmp_path, track) == [(1.0, "sí")]
    # Dos artistas distintos con la misma duración: mejor ninguna
    unsure = {**track, "duration": 300.0}
    answers[:] = [song("Luna", 300), song("Otro", 300)]
    assert lyrics.fetch(tmp_path, unsure) is False and lyrics.cached(tmp_path, unsure) == []
    # El artista puede estar en el nombre del archivo
    asked.clear()
    answers[:] = [song("Los Faroles", 250)]
    assert lyrics.fetch(tmp_path, {**track, "path": "/m/03 - Los Faroles - Sur.mp3", "duration": 250.0})
    assert "artist_name=Los+Faroles" in asked[0]


# Volumen parejo y carpetas


def test_gain():
    assert loudness.gain_for(-18, 0.5) == 0
    assert loudness.gain_for(-8, 1.0) == -10
    assert loudness.gain_for(-24, 0.1) == 6
    assert loudness.gain_for(-24, 0.9) == pytest.approx(0.92, abs=0.01)  # no pasa del pico
    assert loudness.gain_for(-24, 1.2) == 0
    assert loudness.gain_for(-99, 0) == 0


def test_folders_look_like_the_disk(tmp_path):
    library = Library(str(tmp_path / "l.db"))
    for name in ("10 - z.wav", "2 - a.wav", "Disco 2/1.wav", "Disco 10/1.wav", "Disco 2/extra/1.wav"):
        make_wav(tmp_path / "m" / name)
    (tmp_path / "m2").mkdir()
    library.add_folder(str(tmp_path / "m"))
    library.add_folder(str(tmp_path / "m" / "Disco 2"))
    library.scan()
    folders, tracks = library.folder(str(tmp_path / "m"))
    assert [(f["name"], f["count"]) for f in folders] == [("Disco 2", 2), ("Disco 10", 1)]
    assert [os.path.basename(t["path"]) for t in tracks] == ["2 - a.wav", "10 - z.wav"]
    assert [f["path"] for f in library.top_folders()] == [str(tmp_path / "m")]
    assert len(library.folder_tracks(str(tmp_path / "m"))) == 5
    assert sorted(["b10", "b2", "a"], key=natural) == ["a", "b2", "b10"]
    path = tracks[0]["path"]
    library.set_gain(path, 5.0, -3.5)
    assert library.gain(path, 5.0) == -3.5 and library.gain(path, 6.0) is None
    playlist = library.create_playlist("x")
    library.set_playlist(playlist, [path])
    library.set_position(path, 50)
    library.forget(path)
    assert not library.playlist_paths(playlist) and not library.position(path) and library.gain(path, 5.0) is None
    library.close()


# Privado


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setitem(vault.SCRYPT, "n", 2**10)  # con el costo real, las pruebas tardarían
    monkeypatch.setattr(vault, "CHUNK", 1000)
    found = vault.Vault(tmp_path / "privado")
    found.create("secreto")
    return found


def test_vault_keeps_and_gives_back(box, tmp_path):
    data = os.urandom(3500)
    source = tmp_path / "Mi vídeo.mp4"
    source.write_bytes(data)
    seen = []
    assert box.add(str(source), lambda done, total: seen.append(done / total))
    assert source.read_bytes() == data  # el original lo borra quien llama
    assert seen[-1] == 1
    (item,) = box.items()
    assert (item["title"], item["kind"], item["private"]) == ("Mi vídeo", "video", True)
    # En el disco no queda ni el nombre ni el contenido
    (stored,) = [p for p in box.folder.iterdir() if p.name != "llave.json"]
    assert b"Mi v" not in stored.read_bytes() and data[:16] not in stored.read_bytes()
    assert stored.stat().st_mode & 0o077 == 0
    # Se lee desde cualquier punto, también cruzando trozos
    reader = box.reader(item["path"])
    assert reader.size == 3500
    for at in (0, 999, 1000, 2990, 3499):
        reader.seek(at)
        found = b""
        while len(found) < 30 and (piece := reader.read(30 - len(found))):
            found += piece
        assert found == data[at : at + 30]
    reader.close()
    target = vault.free_name(tmp_path, "Mi vídeo.mp4")
    assert target.name == "Mi vídeo (2).mp4"
    assert box.extract(item["path"], target) and target.read_bytes() == data
    with pytest.raises(FileExistsError):
        box.extract(item["path"], source)
    assert source.read_bytes() == data
    box.remove(item["path"])
    assert box.items() == []


def test_vault_password(box, tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"x" * 10)
    box.add(str(tmp_path / "a.mp4"))
    other = vault.Vault(box.folder)
    assert not other.open("otra") and not other.is_open and other.items() == []
    with pytest.raises(vault.VaultError):
        other.reader(box.items()[0]["path"])
    assert not other.change_password("otra", "nueva1")
    assert other.change_password("secreto", "nueva1")
    assert not other.open("secreto") and other.open("nueva1") and len(other.items()) == 1
    with pytest.raises(vault.VaultError):
        other.create("x")  # nunca pisa la llave que ya hay
    with pytest.raises(vault.VaultError):
        other.reader("privado://../../etc/passwd")


def test_vault_notices_damage_and_cancel(box, tmp_path):
    source = tmp_path / "a.mp4"
    source.write_bytes(os.urandom(2500))
    assert not box.add(str(source), cancelled=lambda: True)
    assert [p.name for p in box.folder.iterdir()] == ["llave.json"]  # sin restos
    box.add(str(source))
    (item,) = box.items()
    stored = box.folder / item["path"].removeprefix("privado://")
    data = bytearray(stored.read_bytes())
    data[-1] ^= 1
    stored.write_bytes(data)
    with pytest.raises(vault.VaultError):
        box.extract(item["path"], tmp_path / "b.mp4")
    assert not (tmp_path / "b.mp4").exists()  # ni una copia a medias
    stored.write_bytes(data[:-500])
    with pytest.raises(vault.VaultError):
        box.reader(item["path"])


def test_vault_empty_file(box, tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"")
    assert box.add(str(tmp_path / "a.mp3"))
    assert box.reader(box.items()[0]["path"]).read(10) == b""


# Discos y subtítulos


def test_disc_addresses(tmp_path):
    (tmp_path / "Peli" / "VIDEO_TS").mkdir(parents=True)
    assert discs.kind_of(str(tmp_path / "Peli")) == "dvd" == discs.kind_of(str(tmp_path / "Peli" / "VIDEO_TS"))
    assert discs.root_of(str(tmp_path / "Peli" / "VIDEO_TS")) == str(tmp_path / "Peli")
    assert discs.kind_of(str(tmp_path)) == ""
    assert discs.address("dvd", "/a/b.iso", 0) == "dvd://0//a/b.iso"
    assert discs.address("bluray", "/dev/sr0") == "bd://menu//dev/sr0"
    assert discs.is_menu("bd://menu//dev/sr0") and not discs.is_menu("dvd://0//a/b.iso")
    assert discs.title_of("dvd://0//a/Viaje.iso") == "Viaje · Título 1"
    assert discs.title_of("bd://mpls/00800//dev/sr0") == "Blu-ray · Título 800"
    assert discs.title_of("dvd://menu//dev/sr0") == "DVD · Menú"
    assert discs.read(str(tmp_path / "nada.iso")) is None


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("The.Movie.2019.1080p.BluRay.x264-GRP.mkv", "The Movie 2019"),
        ("La película (2020) [1080p] [Latino].mp4", "La película 2020"),
        ("Serie S01E02 720p WEB-DL.mkv", "Serie S01E02"),
        ("1080p.mkv", "1080p"),
    ],
)
def test_subtitle_title(name, title):
    assert subtitles.guess_title(f"/v/{name}") == title


def test_subtitle_hash(tmp_path):
    path = tmp_path / "v.mkv"
    path.write_bytes(b"\x01" + b"\0" * 131071)
    assert subtitles.movie_hash(str(path)) == f"{131072 + 1:016x}"
    path.write_bytes(b"x")
    assert subtitles.movie_hash(str(path)) == ""


def test_subtitle_search_and_download(tmp_path, monkeypatch):
    asked = []

    class Answer:
        def __init__(self, data):
            self.data = data

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self, _):
            return self.data

    def file(number, downloads, exact):
        about = {"release": f"r{number}", "language": "es", "download_count": downloads, "moviehash_match": exact}
        return {"attributes": {**about, "files": [{"file_id": number}]}}

    def urlopen(request, timeout):
        asked.append(request)
        if request.full_url.endswith("/download"):
            return Answer(b'{"link": "https://dl.opensubtitles.com/x"}')
        if "dl." in request.full_url:
            return Answer(b"1\n")
        found = [file(1, 900, False), file(2, 5, True), {"attributes": {"files": []}}]
        return Answer(json.dumps({"data": found}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    client = subtitles.Client(" clave ")
    found = client.search("Mar Azul", "es", "00ff")
    assert [entry["file"] for entry in found] == [2, 1]
    assert asked[0].full_url.endswith("?languages=es&moviehash=00ff&query=mar+azul")
    assert asked[0].get_header("Api-key") == "clave"
    assert client.download(2) == b"1\n"
    assert asked[-1].get_header("Api-key") is None  # la clave no va al servidor de descargas
    video = tmp_path / "v.mkv"
    first, second = (subtitles.save(str(video), "es", data, tmp_path / "o") for data in (b"a", b"b"))
    assert (first.name, second.name, first.read_bytes()) == ("v.es.srt", "v.es.2.srt", b"a")
    monkeypatch.setattr(
        urllib.request, "urlopen", lambda *_, **__: (_ for _ in ()).throw(urllib.error.HTTPError("", 406, "", {}, None))
    )
    with pytest.raises(subtitles.SubtitleError, match="descargas de hoy"):
        client.download(2)


def test_subtitle_style():
    assert read_style("roto") == STYLE == read_style('{"scale": "x", "color": "nada", "otra": 1}')
    options = mpv_style({**STYLE, "box": True, "force": True, "scale": 15})
    assert options["sub-scale"] == 1.5 and options["sub-back-color"] == "#B0000000"
    assert options["sub-ass-override"] == "force" and mpv_style(STYLE, "scale")["sub-ass-override"] == "scale"


# Enviar a la tele


def _get(url, **headers):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(urllib.request.Request(url, headers=headers), timeout=5)


def test_media_server(tmp_path):
    (tmp_path / "v.mkv").write_bytes(bytes(range(200)))
    server = casting.MediaServer(str(tmp_path / "v.mkv"), "127.0.0.1")
    try:
        assert not server.asked
        answer = _get(server.url)
        assert answer.read() == bytes(range(200)) and answer.headers["Content-Type"] == "video/x-matroska"
        answer = _get(server.url, Range="bytes=10-19")
        assert answer.status == 206 and answer.read() == bytes(range(10, 20))
        assert answer.headers["Content-Range"] == "bytes 10-19/200"
        assert _get(server.url, Range="bytes=-5").read() == bytes(range(195, 200))
        for url, code in ((server.url[:-6], 404), (server.url.rsplit("/", 1)[0] + "/etc/passwd", 404)):
            with pytest.raises(urllib.error.HTTPError) as error:
                _get(url)
            assert error.value.code == code
        with pytest.raises(urllib.error.HTTPError) as error:
            _get(server.url, Range="bytes=500-")
        assert error.value.code == 416
        server.client = "10.0.0.9"  # otro equipo de la red
        with pytest.raises(urllib.error.HTTPError):
            _get(server.url)
    finally:
        server.close()


def _wait(condition, seconds=10):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError("se agotó el tiempo de espera")


@pytest.fixture
def dlna_tv():
    """Una tele DLNA que pide el archivo de verdad."""
    state = {"now": "STOPPED", "actions": [], "got": b"", "position": "0:00:00"}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def _answer(self, text):
            self.send_response(200)
            self.send_header("Content-Length", str(len(text.encode())))
            self.end_headers()
            self.wfile.write(text.encode())

        def do_GET(self):
            service = "<service><serviceType>urn:schemas-upnp-org:service:{0}:1</serviceType>"
            service += "<controlURL>/{0}</controlURL></service>"
            services = service.format("AVTransport") + service.format("RenderingControl")
            self._answer(
                '<root xmlns="urn:schemas-upnp-org:device-1-0"><device><friendlyName>Living &amp; cocina</friendlyName>'
                f"<serviceList>{services}</serviceList></device></root>"
            )

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            action = self.headers["SOAPAction"].strip('"').partition("#")[2]
            state["actions"].append(action)
            inside = ""
            if action == "SetAVTransportURI":
                state["url"] = re.search("<CurrentURI>(.*?)</CurrentURI>", body)[1]
            elif action == "Play":
                state["got"] = state["got"] or _get(state["url"]).read()
                state["now"] = "PLAYING"
            elif action in ("Pause", "Stop"):
                state["now"] = {"Pause": "PAUSED_PLAYBACK", "Stop": "STOPPED"}[action]
            elif action == "Seek":
                state["position"] = re.search("<Target>(.*?)</Target>", body)[1]
            elif action == "GetTransportInfo":
                inside = f"<CurrentTransportState>{state['now']}</CurrentTransportState>"
            elif action == "GetPositionInfo":
                inside = f"<RelTime>{state['position']}</RelTime><TrackDuration>1:00:00.000</TrackDuration>"
            elif action == "GetVolume":
                inside = "<CurrentVolume>98</CurrentVolume>"
            elif action == "SetVolume":
                state["volume"] = re.search("<DesiredVolume>(.*?)</DesiredVolume>", body)[1]
            self._answer(f"<Envelope><Body><R>{inside}</R></Body></Envelope>")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["location"] = f"http://127.0.0.1:{server.server_port}/d.xml"
    yield state
    server.shutdown()
    server.server_close()


def test_dlna(dlna_tv, tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"pelicula")
    assert casting.describe(dlna_tv["location"], "10.0.0.1") is None  # solo habla por sí mismo
    device = casting.describe(dlna_tv["location"], "127.0.0.1")
    assert device.name == "Living & cocina"
    news = []
    cast = casting.Cast(device, str(tmp_path / "v.mp4"), "Mi <peli>", 65, lambda *n: news.append(n))
    _wait(lambda: ("playing", 65.0, 3600.0) in news)
    assert dlna_tv["got"] == b"pelicula"
    cast.order("volume", 5)
    cast.order("pause")
    _wait(lambda: news[-1][0] == "paused")
    assert dlna_tv["volume"] == "100"
    cast.order("seek", 3599)
    _wait(lambda: news[-1][1] == 3599)
    cast.close()
    assert news[-1][0] == "stopped" and dlna_tv["now"] == "STOPPED"
    with pytest.raises(OSError):
        _get(dlna_tv["url"])  # ya no se sirve


def test_mdns():
    def name(text):
        return b"".join(bytes([len(p)]) + p.encode() for p in text.split(".")) + b"\0"

    service = name("_googlecast._tcp.local")
    owner = b"\x03abc\xc0\x0c"
    txt = b"".join(bytes([len(t)]) + t for t in (b"id=1", b"fn=Tele de Ana"))
    data = struct.pack(">6H", 0, 0x8400, 0, 1, 0, 2) + service + struct.pack(">HHIH", 12, 1, 9, 6) + owner
    data += owner + struct.pack(">HHIHHHH", 33, 1, 9, 8, 0, 0, 8123) + b"\xc0\x0c"
    data += owner + struct.pack(">HHIH", 16, 1, 9, len(txt)) + txt
    device = casting.parse_mdns(data, "10.0.0.5")
    assert (device.name, device.host, device.port) == ("Tele de Ana", "10.0.0.5", 8123)
    assert casting.parse_mdns(data[:40], "x") is None
    loop = struct.pack(">6H", 0, 0, 0, 1, 0, 0) + b"\xc0\x0c"
    assert casting.parse_mdns(loop, "x") is None


@pytest.fixture
def chromecast(tmp_path):
    """Un Chromecast con su propio certificado, como los de verdad."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "tele")])
    now = datetime.datetime.now(datetime.timezone.utc)
    builder = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
    builder = builder.serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=1))
    form, plain = serialization.Encoding.PEM, serialization.NoEncryption()
    (tmp_path / "c.pem").write_bytes(
        key.private_bytes(form, serialization.PrivateFormat.PKCS8, plain)
        + builder.sign(key, hashes.SHA256()).public_bytes(form)
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(tmp_path / "c.pem")
    listener = socket.create_server(("127.0.0.1", 0))
    state = {"port": listener.getsockname()[1], "asked": [], "got": b"", "state": "PLAYING", "time": 0.0}

    def serve():
        with context.wrap_socket(listener.accept()[0], server_side=True) as link:

            def exactly(count):
                data = b""
                while len(data) < count:
                    if not (piece := link.recv(count - len(data))):
                        raise OSError
                    data += piece
                return data

            def send(space, **payload):
                link.sendall(casting.encode_message("t", "sender-0", casting._NS + space, json.dumps(payload)))

            while True:
                try:
                    message = casting.decode_message(exactly(struct.unpack(">I", exactly(4))[0]))
                except OSError:
                    return
                asked = json.loads(message[6])
                state["asked"].append(asked)
                kind, number = asked["type"], asked.get("requestId")
                if kind == "LAUNCH":
                    send("tp.heartbeat", type="PING")
                    app = {"appId": asked["appId"], "transportId": "web-1", "sessionId": "s1"}
                    status = {"applications": [app], "volume": {"level": 0.98}}
                    send("receiver", type="RECEIVER_STATUS", requestId=number, status=status)
                elif kind in ("SET_VOLUME", "STOP"):
                    send("receiver", type="RECEIVER_STATUS", requestId=number, status={})
                elif kind in ("LOAD", "PLAY", "PAUSE", "SEEK", "GET_STATUS"):
                    if kind == "LOAD":
                        state["got"] = _get(asked["media"]["contentId"]).read()
                        state["time"] = asked["currentTime"]
                    state["time"] = asked.get("currentTime", state["time"])
                    state["state"] = {"PAUSE": "PAUSED", "PLAY": "PLAYING"}.get(kind, state["state"])
                    status = {"mediaSessionId": 7, "playerState": state["state"], "currentTime": state["time"]}
                    status["media"] = {"duration": 100}
                    send("media", type="MEDIA_STATUS", requestId=number, status=[status])

    threading.Thread(target=serve, daemon=True).start()
    yield state
    listener.close()


def test_chromecast(chromecast, tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"pelicula" * 50)
    device = casting.Device(casting.CHROMECAST, "Tele", "127.0.0.1", chromecast["port"])
    news = []
    cast = casting.Cast(device, str(tmp_path / "v.mp4"), "Año nuevo", 12, lambda *n: news.append(n))
    _wait(lambda: ("playing", 12, 100) in news)
    assert chromecast["got"] == b"pelicula" * 50  # un mensaje largo también llega entero
    cast.order("volume", 5)
    cast.order("seek", 40)
    cast.order("pause")
    _wait(lambda: news[-1] == ("paused", 40, 100))
    cast.close()
    assert news[-1][0] == "stopped"
    kinds = [asked["type"] for asked in chromecast["asked"]]
    assert "PONG" in kinds and kinds[-1] == "STOP"
    assert {"type": "SET_VOLUME", "requestId": 4, "volume": {"level": 1.0}}["volume"] in [
        asked.get("volume") for asked in chromecast["asked"]
    ]


def test_cast_to_nobody(tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"x")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    news = []
    casting.Cast(
        casting.Device(casting.CHROMECAST, "T", "127.0.0.1", port),
        str(tmp_path / "v.mp4"),
        "",
        0,
        lambda *n: news.append(n),
    )
    _wait(lambda: news)
    assert news[-1][0] == "unreachable"
