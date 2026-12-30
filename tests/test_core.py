import json
import os
import random
import time
import urllib.error
import urllib.parse
import wave
from pathlib import Path

import pytest

from plaython import __version__, equalizer, integration, media, updates
from plaython.engine import fade_volumes, layout_name, quality_text, surround_filter
from plaython.library import Library, matches
from plaython.media import format_time, read_quality, read_tags, read_track, to_path, write_tags
from plaython.playlists import read_m3u, write_m3u
from plaython.playqueue import REPEAT_ALL, REPEAT_ONE, PlayQueue


def make_wav(path, seconds=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(b"\0\0" * 8000 * seconds)
    return str(path)


def names(queue):
    return [item["n"] for item in queue.items]


def items(count, start=0):
    return [{"n": n} for n in range(start, start + count)]


@pytest.fixture
def library(tmp_path):
    lib = Library(str(tmp_path / "lib.db"))
    yield lib
    lib.close()


def test_queue_advances_and_stops_at_end():
    queue = PlayQueue()
    queue.set(items(3), 1)
    assert queue.next()["n"] == 2
    assert queue.next() is None
    assert queue.current["n"] == 2
    queue.repeat = REPEAT_ALL
    assert queue.next()["n"] == 0
    assert queue.previous()["n"] == 2


def test_repeat_one_only_on_auto_advance():
    queue = PlayQueue()
    queue.set(items(2))
    queue.repeat = REPEAT_ONE
    assert queue.next(auto=True)["n"] == 0
    assert queue.next()["n"] == 1


def test_shuffle_plays_everything_once():
    queue = PlayQueue(random.Random(1))
    queue.set(items(20), 5)
    queue.set_shuffle(True)
    heard = [queue.current["n"]]
    while (item := queue.next()) is not None:
        heard.append(item["n"])
    assert heard[0] == 5
    assert sorted(heard) == list(range(20))
    assert heard != list(range(20))


@pytest.mark.parametrize("shuffle", [False, True])
def test_play_next_goes_right_after_current(shuffle):
    queue = PlayQueue(random.Random(2))
    queue.set(items(5), 2)
    queue.set_shuffle(shuffle)
    queue.add(items(2, 100), after_current=True)
    assert [queue.next()["n"], queue.next()["n"]] == [100, 101]


@pytest.mark.parametrize("shuffle", [False, True])
def test_remove_and_move_keep_current(shuffle):
    queue = PlayQueue(random.Random(3))
    queue.set(items(6), 3)
    queue.set_shuffle(shuffle)
    assert queue.remove([0, 5]) is False
    assert queue.current["n"] == 3
    queue.move(0, 3)
    assert names(queue) == [2, 3, 4, 1]
    assert queue.current["n"] == 3
    assert queue.remove([queue.index]) is True
    heard = {queue.current["n"]}
    queue.repeat = REPEAT_ALL
    for _ in range(2 * len(queue.items)):
        heard.add(queue.next()["n"])
    assert heard == {1, 2, 4}


def test_queue_empties():
    queue = PlayQueue()
    queue.set(items(1))
    queue.remove([0])
    assert queue.current is None
    assert queue.next() is None
    queue.add(items(1))
    assert queue.next()["n"] == 0


def test_scan_adds_updates_and_removes(library, tmp_path):
    music = tmp_path / "m"
    first, second = make_wav(music / "a.wav"), make_wav(music / "sub" / "b.wav")
    make_wav(music / ".oculto" / "c.wav")
    library.add_folder(str(music))
    assert library.scan() == 2
    assert library.scan() == 0
    library.set_favorite(first, True)
    library.mark_played(first)
    os.utime(first, (1, 1))
    os.remove(second)
    assert library.scan() == 2
    (track,) = library.view("songs")
    assert (track["path"], track["favorite"], track["plays"]) == (first, 1, 1)
    assert track["duration"] == pytest.approx(1)


def test_unmounted_folder_keeps_tracks(library, tmp_path):
    music = tmp_path / "usb"
    make_wav(music / "a.wav")
    library.add_folder(str(music))
    library.scan()
    music.rename(tmp_path / "otro")
    library.scan()
    assert len(library.view("songs")) == 1
    music.mkdir()
    library.scan()
    assert len(library.view("songs")) == 1


def test_remove_folder_keeps_nested_and_similar_names(library, tmp_path):
    for name in ("m/a.wav", "m/in/b.wav", "m2/c.wav"):
        make_wav(tmp_path / name)
    for name in ("m", "m/in", "m2"):
        library.add_folder(str(tmp_path / name))
    library.scan()
    library.remove_folder(str(tmp_path / "m"))
    assert {t["title"] for t in library.view("songs")} == {"b", "c"}


def test_playlists(library, tmp_path):
    path = make_wav(tmp_path / "a.wav")
    first, second = library.create_playlist("Mix"), library.create_playlist("Mix")
    assert [p["name"] for p in library.playlists()] == ["Mix", "Mix (2)"]
    assert library.rename_playlist(second, "Mix") is False
    library.add_to_playlist(first, [path, path])
    assert [t["title"] for t in library.playlist_tracks(first)] == ["a", "a"]
    library.delete_playlist(first)
    assert library.playlist_paths(first) == []


def test_search_ignores_accents_and_case():
    track = {"title": "Canción", "artist": "Ángel", "album": "", "genre": ""}
    assert matches(track, "cancion ANGEL")
    assert not matches(track, "otra")


def test_m3u_roundtrip_and_relative_paths(tmp_path):
    song = make_wav(tmp_path / "dir" / "ñandú.wav")
    write_m3u(str(tmp_path / "x.m3u"), [read_track(song), read_track("http://radio.example/live")])
    assert read_m3u(str(tmp_path / "x.m3u")) == [song, "http://radio.example/live"]
    (tmp_path / "rel.m3u").write_text("#EXTM3U\ndir/ñandú.wav\n", encoding="latin-1")
    assert read_m3u(str(tmp_path / "rel.m3u")) == [song]


def test_broken_file_falls_back_to_name(tmp_path):
    broken = tmp_path / "roto.mp3"
    broken.write_bytes(b"no es audio")
    assert read_track(str(broken))["title"] == "roto"


def test_helpers():
    assert format_time(None) == "0:00"
    assert format_time(3725) == "1:02:05"
    assert to_path("file:///a/b%20c.mp3") == "/a/b c.mp3"


def test_channel_layout_names():
    layouts = (("mono", 1), ("stereo", 2), ("2.1", 3), ("5.1(side)", 6), ("7.1", 8), ("unknown9", 9))
    assert [layout_name(*layout) for layout in layouts] == ["Mono", "Estéreo", "2.1", "5.1", "7.1", "9 canales"]


def test_quality_summary(tmp_path):
    assert quality_text("flac", 96000, 2300400, 24) == "FLAC · Hi-Res · 24 bits · 96 kHz · 2300 kb/s"
    assert quality_text("pcm_s16le", 44100, 1411200, 16) == "PCM · Sin pérdida · 16 bits · 44,1 kHz · 1411 kb/s"
    assert quality_text("mp3", 44100, 320000, 0) == "MP3 · 44,1 kHz · 320 kb/s"
    assert quality_text("eac3", 48000, 0, 0) == "48 kHz"
    assert read_quality(make_wav(tmp_path / "a.wav")) == (128000, 16)
    assert read_quality("http://radio") == read_quality(str(tmp_path / "no.mp3")) == (0, 0)


def test_surround_only_upmixes_stereo():
    assert surround_filter("", 2) == surround_filter("5.1", 6) == surround_filter("7.1", 8) == ""
    assert "chl_out=7.1" in surround_filter("7.1", 1)
    assert "surround=" in surround_filter("headphones", 2)
    assert "surround=" not in surround_filter("headphones", 6) != ""


def make_flac(path):
    """FLAC sin audio: solo la cabecera, suficiente para guardar etiquetas."""
    rate, channels, bits, samples = 44100, 2, 16, 44100
    packed = (rate << 44) | ((channels - 1) << 41) | ((bits - 1) << 36) | samples
    info = (4096).to_bytes(2, "big") * 2 + bytes(6) + packed.to_bytes(8, "big") + bytes(16)
    path.write_bytes(b"fLaC" + b"\x80" + len(info).to_bytes(3, "big") + info)
    return str(path)


def test_edit_tags_changes_only_what_is_given(tmp_path):
    path = make_flac(tmp_path / "a.flac")
    write_tags(path, {"title": "Uno", "artist": "Ella", "date": "2020-05-01", "tracknumber": "3/12"})
    write_tags(path, {"title": "Dos", "artist": ""})
    assert read_tags(path)["artist"] == ""
    track = read_track(path)
    assert (track["title"], track["year"], track["track"]) == ("Dos", 2020, 3)


def test_unsupported_file_rejects_tags(tmp_path):
    (tmp_path / "x.txt").write_text("texto")
    with pytest.raises(ValueError):
        write_tags(str(tmp_path / "x.txt"), {"title": "x"})


@pytest.mark.parametrize("shuffle", [False, True])
@pytest.mark.parametrize("repeat", ["off", REPEAT_ALL, REPEAT_ONE])
def test_peek_agrees_with_next(shuffle, repeat):
    queue = PlayQueue(random.Random(4))
    queue.set(items(5), 2)
    queue.set_shuffle(shuffle)
    queue.repeat = repeat
    for _ in range(12):
        expected = queue.peek()
        actual = queue.next(auto=True)
        if expected is None:
            assert actual is None or shuffle  # al barajar de nuevo no se puede saber
        else:
            assert actual == expected


def test_fade_keeps_constant_power():
    assert fade_volumes(70, 0) == pytest.approx((70, 0))
    assert fade_volumes(70, 1) == pytest.approx((0, 70), abs=1e-3)
    for progress in (0.1, 0.5, 0.8):
        leaving, entering = (v / 100 for v in fade_volumes(100, progress))
        assert (leaving**3) ** 2 + (entering**3) ** 2 == pytest.approx(1)


JPEG = b"\xff\xd8\xff\xe0 imagen"


def fake_web(monkeypatch, answers):
    """Reemplaza la red: cada URL que empieza con una clave devuelve su respuesta."""
    from plaython import covers

    asked = []

    def get(url, limit=0):
        asked.append(url)
        for start, answer in answers.items():
            if url.startswith(start):
                if isinstance(answer, Exception):
                    raise answer
                return answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        raise OSError("sin red")

    monkeypatch.setattr(covers, "_get", get)
    return asked


def group(name, id, score=100, **extra):
    return {"id": id, "score": score, "artist-credit": [{"name": name}], **extra}


def not_found():
    return urllib.error.HTTPError("https://coverartarchive.org", 404, "Not Found", None, None)


def test_online_cover_is_found_cached_and_shared_by_the_album(monkeypatch, tmp_path):
    from plaython import covers

    monkeypatch.setattr(covers, "SEARCH_EVERY", 0)
    albums = [group("Otro", "otro"), group("Barry White", "sin"), group("Barry White", "con")]
    asked = fake_web(
        monkeypatch,
        {
            "https://musicbrainz.org/ws/2/release-group?": {"release-groups": albums},
            "https://coverartarchive.org/release-group/sin/front-500": not_found(),
            "https://coverartarchive.org/release-group/con/front-500": JPEG,
        },
    )
    # Como lo deja yt-dlp: el álbum empieza con el artista.
    track = {"artist": "Barry White", "album": "Barry White - His Greatest Hits", "title": "Love Theme (Official)"}
    assert covers.should_fetch(tmp_path, track)
    assert covers.fetch(tmp_path, track) == JPEG
    assert "His+Greatest+Hits" in asked[0] and "Barry+White+-" not in asked[0]
    assert len(asked) == 3
    assert not covers.should_fetch(tmp_path, track)
    same_album = {"artist": "barry white", "album": "His Greatest Hits", "title": "Otra"}
    assert covers.cached(tmp_path, same_album) == JPEG


def test_online_cover_by_title_prefers_the_original_album(monkeypatch, tmp_path):
    from plaython import covers

    monkeypatch.setattr(covers, "SEARCH_EVERY", 0)
    releases = [
        {"release-group": {"id": "recopilatorio", "secondary-types": ["Compilation"]}},
        {"release-group": {"id": "original"}},
    ]
    asked = fake_web(
        monkeypatch,
        {
            "https://musicbrainz.org/ws/2/recording?": {"recordings": [group("Ella", "x", releases=releases)]},
            "https://coverartarchive.org/release-group/original/front-500": JPEG,
        },
    )
    assert covers.fetch(tmp_path, {"artist": "Ella", "album": "", "title": 'El "tema"'}) == JPEG
    assert urllib.parse.parse_qs(asked[0].split("?")[1])["query"] == ['recording:"El \\"tema\\"" AND artist:"Ella"']


def test_online_cover_remembers_misses_but_not_network_errors(monkeypatch, tmp_path):
    from plaython import covers

    monkeypatch.setattr(covers, "SEARCH_EVERY", 0)
    others = {"recordings": [group("Nadie", "a"), group("Desconocido", "b", score=30)]}
    asked = fake_web(monkeypatch, {"https://musicbrainz.org/": others})
    track = {"artist": "Desconocido", "album": "", "title": "Tema"}
    assert covers.fetch(tmp_path, track) is None and len(asked) == 1
    assert not covers.should_fetch(tmp_path, track)  # no insiste hasta dentro de una semana

    other = {"artist": "Otra", "album": "Disco", "title": "Tema"}
    fake_web(monkeypatch, {})
    assert covers.fetch(tmp_path, other) is None
    fake_web(monkeypatch, {"https://musicbrainz.org/": {"release-groups": [group("Otra", "c")]}})  # portadas sin red
    assert covers.fetch(tmp_path, other) is None
    assert covers.should_fetch(tmp_path, other)  # un corte de red no cuenta como «no existe»


def test_musicbrainz_is_asked_once_per_second_at_most(monkeypatch):
    from plaython import covers

    monkeypatch.setattr(covers, "SEARCH_EVERY", 0.2)
    fake_web(monkeypatch, {"https://musicbrainz.org/": {}})
    start = time.monotonic()
    for _ in range(3):
        assert covers._musicbrainz("recording", "x") == []
    assert time.monotonic() - start >= 0.4


def test_busy_musicbrainz_is_asked_once_more(monkeypatch):
    from plaython import covers

    monkeypatch.setattr(covers, "SEARCH_EVERY", 0)
    busy = urllib.error.HTTPError("https://musicbrainz.org", 503, "Busy", None, None)
    answers = [busy, b'{"recordings": [1]}', busy, busy]

    def get(url, limit=0):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(covers, "_get", get)
    assert covers._musicbrainz("recording", "x") == [1]
    with pytest.raises(urllib.error.HTTPError):
        covers._musicbrainz("recording", "x")


def test_covers_from_the_old_services_are_removed(tmp_path):
    from plaython import covers

    folder = tmp_path / "covers"
    folder.mkdir()
    (folder / f"{'a' * 40}.jpg").write_bytes(JPEG)
    (folder / f"{'b' * 40}.none").touch()
    (folder / "mia.jpg").write_bytes(JPEG)
    covers.forget_old(folder)
    assert [path.name for path in folder.iterdir()] == ["mia.jpg"]
    (folder / "mia.jpg").unlink()
    covers.forget_old(folder)
    assert not folder.exists()
    covers.forget_old(folder)


def test_online_cover_needs_an_artist_and_skips_videos(tmp_path):
    from plaython import covers

    assert not covers.should_fetch(tmp_path, {"artist": "", "album": "A", "title": "T"})
    assert not covers.should_fetch(tmp_path, {"artist": "X", "album": "A", "title": "T", "kind": "video"})


def test_version_comparison():
    from plaython.updates import channel, newer

    assert newer("v0.10.0", "0.9.9") and newer("1.0", "0.9")
    assert not newer("0.9.9", "0.10.0") and not newer("0.6.0", "0.6.0")
    assert not newer("", "0.6.0") and not newer("beta", "0.6.0")
    assert channel() == "fuente"


def test_every_format_is_offered_in_open_with():
    """Cada extensión que reproduce tiene su tipo en el lanzador, con el nombre que usa este sistema."""
    globs = Path("/usr/share/mime/globs2")
    if not globs.exists():
        pytest.skip("hace falta shared-mime-info")
    known = {}
    for line in globs.read_text().splitlines():
        if not line.startswith("#"):
            _, mime, pattern = line.split(":")[:3]
            known.setdefault(pattern.lower(), set()).add(mime)
    text = (Path(__file__).parents[1] / "plaython.desktop").read_text()
    (ours,) = [set(line[9:].split(";")) for line in text.splitlines() if line.startswith("MimeType=")]
    missing = [
        ext for ext in media.MEDIA_EXTS | media.PLAYLIST_EXTS if "*" + ext in known and not known["*" + ext] & ours
    ]
    assert not missing


def test_appimage_installs_as_an_application(tmp_path, monkeypatch):
    home = tmp_path / "ca $a%"
    here = tmp_path / "app"
    here.mkdir()
    root = Path(__file__).parents[1]
    (here / "plaython.svg").write_bytes((root / "plaython/plaython.svg").read_bytes())
    (here / "plaython.desktop").write_bytes((root / "plaython.desktop").read_bytes())
    image = tmp_path / "Plaython.AppImage"
    image.write_text("nueva")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("APPIMAGE", str(image))
    monkeypatch.setattr(integration, "HERE", here)
    monkeypatch.setattr(integration, "SYSTEM", ())
    monkeypatch.setattr(updates, "channel", lambda: "appimage")
    old = tmp_path / "venv"  # lo que deja ./install.sh: un enlace que no hay que seguir
    old.write_text("vieja")
    integration.binary().parent.mkdir(parents=True)
    integration.binary().symlink_to(old)

    assert integration.available() and integration.pending() and not integration.installed()
    integration.install()
    assert integration.binary().read_text() == "nueva" and old.read_text() == "vieja"
    assert os.access(integration.binary(), os.X_OK) and integration.icon().exists()
    assert integration.installed() == __version__ and not integration.pending()
    text = integration.launcher().read_text()
    assert f'Exec="{tmp_path}/ca \\\\$a%%/.local/bin/plaython" %U' in text
    integration.launcher().write_text(text.replace(integration.MARK + __version__, integration.MARK + "0.1.0"))
    assert integration.pending()  # hay una más nueva que la instalada

    monkeypatch.setenv("APPIMAGE", str(integration.binary()))
    integration.install()  # desde la propia copia instalada
    assert integration.binary().read_text() == "nueva"
    integration.uninstall()
    assert not any(p.exists() for p in (integration.binary(), integration.launcher(), integration.icon()))
    monkeypatch.setattr(updates, "channel", lambda: "apt")
    assert not integration.available()


@pytest.mark.parametrize("count", equalizer.BANDS)
def test_equalizer_sounds_as_shown(count):
    """Las bandas vecinas se suman; aun así, cada una da lo que marca su control."""
    for gains in ([6.0] * count, [12.0 if i % 3 == 0 else -6.0 for i in range(count)], equalizer.preset("Rock", count)):
        got = equalizer.response(equalizer.design(gains), equalizer.BANDS[count])
        assert got == pytest.approx(gains, abs=0.3)
    flat = equalizer.response(equalizer.design([6.0] * count), equalizer.spread(100, 8000, 200))
    assert max(flat) - min(flat) < 0.6  # todo igual suena parejo, sin ondas


def test_equalizer_filter_and_volume():
    state = equalizer.default()
    assert equalizer.eq_filter(state) == ""
    state["gains"] = equalizer.preset("Rock", 31)
    peak = max(equalizer.response(equalizer.design(state["gains"]), equalizer.spread(20, 20000, 300)))
    assert equalizer.volume(state, equalizer.design(state["gains"])) == pytest.approx(-peak, abs=0.1)
    assert equalizer.eq_filter(state).count("equalizer=") > 25
    assert equalizer.eq_filter(state | {"on": False}) == ""
    assert "volume=3.00dB" in equalizer.eq_filter(equalizer.default() | {"preamp": 3.0, "auto": False})
    assert all(len(equalizer.preset(name, n)) == n for name in equalizer.PRESETS for n in equalizer.BANDS)


def test_equalizer_settings_survive_updates_and_damage():
    old = equalizer.read("[5, 4, 2, 0, -1, -1, 1, 3, 4, 5]")  # versiones anteriores
    assert len(old["gains"]) == 31 and old["gains"] == equalizer.preset("Rock", 31)
    for text in ("", "nada", "[1, 2]", "7", '{"gains": [1], "preamp": "x", "presets": {"a": 1}}'):
        assert equalizer.read(text) == equalizer.default()
    state = equalizer.default() | {"on": False, "preamp": -2.5, "presets": {"Coche": [1.5] * 15}}
    assert equalizer.read(json.dumps(state)) == state
