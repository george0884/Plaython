"""Enviar a la tele: encuentra los equipos de la red y les pasa el archivo, por DLNA o por el protocolo de Chromecast.

La tele pide el archivo directamente a este equipo, que lo sirve mientras dura el envío: una sola dirección, imposible
de adivinar, y solo para esa tele. El archivo va tal cual, sin convertir: si la tele no conoce el formato, no lo abre.
"""

import contextlib
import html
import http.client
import http.server
import json
import mimetypes
import os
import queue
import re
import secrets
import socket
import ssl
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

DLNA, CHROMECAST = "dlna", "chromecast"
TIMEOUT = 6
MAX_ANSWER = 512 * 1024
TYPES = {
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".ts": "video/mp2t",
    ".m2ts": "video/mp2t",
    ".mts": "video/mp2t",
    ".m4v": "video/mp4",
    ".wmv": "video/x-ms-wmv",
    ".flv": "video/x-flv",
    ".vob": "video/mpeg",
    ".flac": "audio/flac",
    ".opus": "audio/ogg",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".m4a": "audio/mp4",
    ".m4b": "audio/mp4",
    ".wma": "audio/x-ms-wma",
}
# Lo que Chromecast abre sin conversión; con lo demás se avisa antes
CHROMECAST_OK = frozenset(".mp4 .m4v .webm .mkv .mp3 .m4a .aac .flac .ogg .oga .opus .wav".split())


class CastError(Exception):
    """La tele no contesta o no acepta el archivo."""


@dataclass(frozen=True)
class Device:
    kind: str
    name: str
    host: str
    port: int = 8009
    controls: dict = field(default_factory=dict, compare=False)  # DLNA: servicio -> dirección


def mime_type(path: str) -> str:
    suffix = Path(path).suffix.lower()
    return TYPES.get(suffix) or mimetypes.guess_type(path)[0] or "application/octet-stream"


def local_address(host: str) -> str:
    """La dirección de este equipo con la que lo ve ese otro."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect((host, 9))  # no manda nada: solo elige la red
        return probe.getsockname()[0]


# El archivo, servido a la tele


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *_) -> None:
        pass

    def do_HEAD(self) -> None:
        self._serve(body=False)

    def do_GET(self) -> None:
        self._serve(body=True)

    def _refuse(self, code: int) -> None:
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve(self, body: bool) -> None:
        server: MediaServer = self.server.owner
        if self.client_address[0] != server.client or self.path != server.route:
            self._refuse(404)
            return
        server.asked = True
        try:
            file = open(server.path, "rb")  # noqa: SIM115 - lo cierra el with de abajo
        except OSError:
            self._refuse(404)
            return
        with file:
            size = os.fstat(file.fileno()).st_size
            start, end, partial = 0, size - 1, False
            if wanted := re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "")):
                first, last = wanted.groups()
                if first:
                    start, end, partial = int(first), min(int(last), end) if last else end, True
                elif last:
                    start, partial = max(0, size - int(last)), True
                if partial and (start >= size or start > end):
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
            self.send_response(206 if partial else 200)
            self.send_header("Content-Type", server.mime)
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("transferMode.dlna.org", "Streaming")
            self.send_header("contentFeatures.dlna.org", "DLNA.ORG_OP=01;DLNA.ORG_CI=0")
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if not body:
                return
            file.seek(start)
            left = end - start + 1
            with contextlib.suppress(OSError):  # la tele corta cuando ya tiene bastante
                while left > 0 and not server.closed and (data := file.read(min(left, 256 * 1024))):
                    self.wfile.write(data)
                    left -= len(data)
            if left:
                self.close_connection = True


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_) -> None:  # una conexión cortada no es un error
        pass


class MediaServer:
    """Sirve un solo archivo, a una sola dirección de la red."""

    def __init__(self, path: str, client: str):
        self.path, self.client, self.mime = path, client, mime_type(path)
        self.route = f"/{secrets.token_urlsafe(18)}{urllib.parse.quote(Path(path).suffix.lower())}"
        self.asked = False  # si la tele llegó a pedirlo
        self.closed = False
        self._server = _Server((local_address(client), 0), _Handler)
        self._server.owner = self
        host, port = self._server.server_address[:2]
        self.url = f"http://{host}:{port}{self.route}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.closed = True
        self._server.shutdown()
        self._server.server_close()


# DLNA

_TRANSPORT = "urn:schemas-upnp-org:service:AVTransport:1"
_RENDERING = "urn:schemas-upnp-org:service:RenderingControl:1"
_SEARCH = (
    'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\n'
    "ST: urn:schemas-upnp-org:device:MediaRenderer:1\r\n\r\n"
)


def _xml(data: bytes) -> ET.Element:
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:  # viene de la red: nada de entidades
        raise CastError("XML")
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise CastError(str(error)) from error


def _find(element: ET.Element, name: str) -> str:
    """El texto del primer elemento con ese nombre, sea cual sea su espacio de nombres."""
    return next((e.text or "" for e in element.iter() if e.tag.rpartition("}")[2] == name), "")


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))  # la red de casa no pasa por un proxy


def describe(location: str, host: str) -> Device | None:
    """Los datos de un equipo DLNA, o None si no sirve para reproducir."""
    if urllib.parse.urlparse(location).hostname != host:  # cada equipo solo habla por sí mismo
        return None
    try:
        with _opener().open(location, timeout=TIMEOUT) as answer:
            root = _xml(answer.read(MAX_ANSWER))
    except (OSError, ValueError, CastError):
        return None
    controls = {}
    for service in root.iter():
        if service.tag.rpartition("}")[2] == "service":
            kind = _find(service, "serviceType").rpartition(":")[0]
            for wanted in (_TRANSPORT, _RENDERING):
                if kind == wanted.rpartition(":")[0]:
                    url = urllib.parse.urljoin(_find(root, "URLBase") or location, _find(service, "controlURL"))
                    if urllib.parse.urlparse(url).hostname == host:
                        controls[wanted] = url
    if _TRANSPORT not in controls:
        return None
    return Device(DLNA, _find(root, "friendlyName") or host, host, controls=controls)


def find_dlna(seconds: float = 3) -> list[Device]:
    found: dict[str, Device] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.settimeout(0.3)
        limit, tries = time.monotonic() + seconds, 0
        seen = set()
        while time.monotonic() < limit:
            if tries < 2:
                with contextlib.suppress(OSError):  # sin red
                    sock.sendto(_SEARCH.encode(), ("239.255.255.250", 1900))
                tries += 1
            try:
                data, (host, _) = sock.recvfrom(8192)
            except OSError:
                continue
            place = re.search(rb"^location:\s*(\S+)", data, re.IGNORECASE | re.MULTILINE)
            if not place or place[1] in seen or len(seen) > 50:
                continue
            seen.add(place[1])
            if device := describe(place[1].decode("latin-1"), host):
                found[f"{host}{device.name}"] = device
    return list(found.values())


def _clock(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total // 3600}:{total // 60 % 60:02}:{total % 60:02}"


def _seconds(text: str) -> float:
    parts = text.split(":")
    try:
        return sum(float(part) * 60**power for power, part in enumerate(reversed(parts))) if len(parts) == 3 else 0
    except ValueError:  # NOT_IMPLEMENTED
        return 0


class DlnaRemote:
    STATES = {"PLAYING": "playing", "TRANSITIONING": "loading", "PAUSED_PLAYBACK": "paused"}

    def __init__(self, device: Device):
        self._controls = device.controls

    def _call(self, service: str, action: str, **values) -> ET.Element:
        inside = "".join(f"<{name}>{html.escape(str(value))}</{name}>" for name, value in values.items())
        body = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"'
            ' s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
            f'<u:{action} xmlns:u="{service}"><InstanceID>0</InstanceID>{inside}</u:{action}></s:Body></s:Envelope>'
        )
        headers = {"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{service}#{action}"'}
        request = urllib.request.Request(self._controls[service], body.encode(), headers)
        try:
            with _opener().open(request, timeout=TIMEOUT) as answer:
                return _xml(answer.read(MAX_ANSWER))
        except (OSError, ValueError, http.client.HTTPException) as error:
            raise CastError(f"{action}: {error}") from error

    def load(self, url: str, mime: str, title: str, start: float = 0) -> None:
        kind = "videoItem" if mime.startswith("video") else "musicTrack" if mime.startswith("audio") else "item"
        about = (
            '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/"'
            ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
            f'<item id="0" parentID="-1" restricted="1"><dc:title>{html.escape(title)}</dc:title>'
            f"<upnp:class>object.item{'' if kind == 'item' else '.audioItem' if 'music' in kind else ''}"
            f"{'' if kind == 'item' else f'.{kind}'}</upnp:class>"
            f'<res protocolInfo="http-get:*:{mime}:DLNA.ORG_OP=01">{html.escape(url)}</res></item></DIDL-Lite>'
        )
        with contextlib.suppress(CastError):  # algunas lo exigen si ya estaban con otra cosa
            self._call(_TRANSPORT, "Stop")
        self._call(_TRANSPORT, "SetAVTransportURI", CurrentURI=url, CurrentURIMetaData=about)
        self.play()
        if start > 5:
            for _ in range(20):  # solo se puede saltar cuando ya arrancó
                if self.status()[0] == "playing":
                    with contextlib.suppress(CastError):
                        self.seek(start)
                    break
                time.sleep(0.5)

    def play(self) -> None:
        self._call(_TRANSPORT, "Play", Speed=1)

    def pause(self) -> None:
        self._call(_TRANSPORT, "Pause")

    def stop(self) -> None:
        self._call(_TRANSPORT, "Stop")

    def seek(self, seconds: float) -> None:
        self._call(_TRANSPORT, "Seek", Unit="REL_TIME", Target=_clock(seconds))

    def volume(self, change: int) -> None:
        if _RENDERING in self._controls:
            now = int(_find(self._call(_RENDERING, "GetVolume", Channel="Master"), "CurrentVolume") or 0)
            self._call(_RENDERING, "SetVolume", Channel="Master", DesiredVolume=min(100, max(0, now + change)))

    def status(self) -> tuple[str, float, float]:
        """Estado, posición y duración."""
        state = _find(self._call(_TRANSPORT, "GetTransportInfo"), "CurrentTransportState")
        where = self._call(_TRANSPORT, "GetPositionInfo")
        return (
            self.STATES.get(state, "stopped"),
            _seconds(_find(where, "RelTime")),
            _seconds(_find(where, "TrackDuration")),
        )

    def close(self) -> None:
        pass


# Chromecast

_CAST_SERVICE = "_googlecast._tcp.local"
_RECEIVER_APP = "CC1AD845"  # el reproductor que ya traen todos
_NS = "urn:x-cast:com.google.cast."


def _dns_name(data: bytes, at: int) -> tuple[str, int]:
    """Un nombre de DNS y dónde sigue el mensaje."""
    labels, after = [], None
    for _ in range(64):  # los punteros podrían dar vueltas
        length = data[at]
        if length & 0xC0 == 0xC0:
            after = after or at + 2
            at = (length & 0x3F) << 8 | data[at + 1]
        elif not length:
            return ".".join(labels), after or at + 1
        else:
            labels.append(data[at + 1 : at + 1 + length].decode("utf-8", "replace"))
            at += 1 + length
    raise ValueError("nombre")


def parse_mdns(data: bytes, host: str) -> Device | None:
    """El Chromecast que se anuncia en esta respuesta, si es uno."""
    try:
        questions, *counts = struct.unpack(">4H", data[4:12])
        at, name, port, cast = 12, "", 0, False
        for _ in range(questions):
            at = _dns_name(data, at)[1] + 4
        for _ in range(sum(counts)):
            owner, at = _dns_name(data, at)
            kind, _, _, length = struct.unpack(">HHIH", data[at : at + 10])
            at += 10
            value = data[at : at + length]
            if _CAST_SERVICE in owner.lower():
                cast = True
                if kind == 33:
                    port = struct.unpack(">H", value[4:6])[0]
                elif kind == 16:
                    spot = 0
                    while spot < len(value):
                        text = value[spot + 1 : spot + 1 + value[spot]].decode("utf-8", "replace")
                        spot += 1 + value[spot]
                        if text.startswith("fn="):
                            name = text[3:]
            at += length
    except (IndexError, struct.error, ValueError):
        return None
    return Device(CHROMECAST, name or host, host, port or 8009) if cast else None


def find_chromecasts(seconds: float = 3) -> list[Device]:
    question = struct.pack(">6H", 0, 0, 1, 0, 0, 0)
    for label in _CAST_SERVICE.split("."):
        question += bytes([len(label)]) + label.encode()
    question += b"\0" + struct.pack(">HH", 12, 0x8001)  # PTR, y que contesten solo a este equipo
    found: dict[str, Device] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.settimeout(0.3)
        limit, tries = time.monotonic() + seconds, 0
        while time.monotonic() < limit:
            if tries < 2:
                with contextlib.suppress(OSError):
                    sock.sendto(question, ("224.0.0.251", 5353))
                tries += 1
            with contextlib.suppress(OSError):
                data, (host, _) = sock.recvfrom(9000)
                if device := parse_mdns(data, host):
                    found[f"{host}:{device.port}"] = device
    return list(found.values())


def _varint(number: int) -> bytes:
    out = b""
    while number > 127:
        out += bytes([number & 127 | 128])
        number >>= 7
    return out + bytes([number])


def encode_message(source: str, target: str, space: str, payload: str) -> bytes:
    """Un mensaje CastMessage (protobuf) con su longitud delante."""
    body = b"\x08\x00"  # versión del protocolo
    for number, text in ((2, source), (3, target), (4, space)):
        data = text.encode()
        body += bytes([number << 3 | 2]) + _varint(len(data)) + data
    data = payload.encode()
    body += b"\x28\x00" + b"\x32" + _varint(len(data)) + data  # el contenido es texto
    return struct.pack(">I", len(body)) + body


def decode_message(body: bytes) -> dict[int, bytes | int]:
    """Los campos de un CastMessage por su número."""
    fields: dict[int, bytes | int] = {}
    at = 0

    def varint() -> int:
        nonlocal at
        number = shift = 0
        while True:
            byte = body[at]
            at += 1
            number |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return number

    while at < len(body):
        key = varint()
        if key & 7 == 0:
            fields[key >> 3] = varint()
        elif key & 7 == 2:
            length = varint()
            fields[key >> 3] = body[at : at + length]
            at += length
        else:
            raise CastError("mensaje")
    return fields


class ChromecastRemote:
    STATES = {"PLAYING": "playing", "BUFFERING": "loading", "LOADING": "loading", "PAUSED": "paused"}

    def __init__(self, device: Device):
        # Cada Chromecast firma su propio certificado: no hay autoridad con la que comprobarlo
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        try:
            self._socket = context.wrap_socket(socket.create_connection((device.host, device.port), TIMEOUT))
        except OSError as error:
            raise CastError(str(error)) from error
        self._request = 0
        self._target = ""  # el reproductor, una vez abierto
        self._session: int | None = None
        self._media: dict = {}
        self._asked_at = 0.0
        self._level = 0.5
        self._send("receiver-0", "tp.connection", type="CONNECT")

    def _send(self, target: str, space: str, **payload) -> None:
        try:
            self._socket.sendall(encode_message("sender-0", target, _NS + space, json.dumps(payload)))
        except OSError as error:
            raise CastError(str(error)) from error

    def _exactly(self, count: int) -> bytes:
        data = b""
        while len(data) < count:
            piece = self._socket.recv(count - len(data))
            if not piece:
                raise CastError("cortó")
            data += piece
        return data

    def _ask(self, target: str, space: str, **payload) -> dict:
        """Manda una petición y espera su respuesta; lo que llegue en el medio también se atiende."""
        self._request += 1
        number = self._request
        self._send(target, space, requestId=number, **payload)
        limit = time.monotonic() + (20 if payload["type"] in ("LOAD", "LAUNCH") else TIMEOUT)
        try:
            while (left := limit - time.monotonic()) > 0:
                self._socket.settimeout(left)
                length = struct.unpack(">I", self._exactly(4))[0]
                if length > MAX_ANSWER:
                    raise CastError("mensaje")
                message = decode_message(self._exactly(length))
                try:
                    answer = json.loads(message.get(6, b"{}"))
                except ValueError:
                    continue
                if answer.get("type") == "PING":
                    self._send("receiver-0", "tp.heartbeat", type="PONG")
                elif answer.get("type") == "CLOSE":
                    raise CastError("cerró")
                elif answer.get("type") == "MEDIA_STATUS" and answer.get("status"):
                    self._media.update(answer["status"][0])
                    self._asked_at = time.monotonic()
                if answer.get("requestId") == number:
                    return answer
        except (OSError, IndexError) as error:
            raise CastError(str(error)) from error
        raise CastError("no contesta")

    def load(self, url: str, mime: str, title: str, start: float = 0) -> None:
        answer = self._ask("receiver-0", "receiver", type="LAUNCH", appId=_RECEIVER_APP)
        status = answer.get("status") or {}
        app = next((a for a in status.get("applications", ()) if a.get("appId") == _RECEIVER_APP), None)
        if not app:
            raise CastError(answer.get("reason", "LAUNCH"))
        self._level = (status.get("volume") or {}).get("level", 0.5)
        self._target, self._app_session = app["transportId"], app["sessionId"]
        self._send(self._target, "tp.connection", type="CONNECT")
        about = {"metadataType": 0, "title": title}
        media = {"contentId": url, "contentType": mime, "streamType": "BUFFERED", "metadata": about}
        answer = self._ask(self._target, "media", type="LOAD", media=media, autoplay=True, currentTime=start)
        if answer.get("type") != "MEDIA_STATUS" or not self._media:
            raise CastError(answer.get("type", "LOAD"))
        self._session = self._media["mediaSessionId"]

    def _command(self, name: str, **values) -> None:
        self._ask(self._target, "media", type=name, mediaSessionId=self._session, **values)

    def play(self) -> None:
        self._command("PLAY")

    def pause(self) -> None:
        self._command("PAUSE")

    def stop(self) -> None:
        self._ask("receiver-0", "receiver", type="STOP", sessionId=self._app_session)

    def seek(self, seconds: float) -> None:
        self._command("SEEK", currentTime=seconds)

    def volume(self, change: int) -> None:
        self._level = min(1.0, max(0.0, self._level + change / 100))
        self._ask("receiver-0", "receiver", type="SET_VOLUME", volume={"level": self._level})

    def status(self) -> tuple[str, float, float]:
        self._send("receiver-0", "tp.heartbeat", type="PING")
        self._ask(self._target, "media", type="GET_STATUS")
        duration = (self._media.get("media") or {}).get("duration") or 0
        state = self.STATES.get(self._media.get("playerState"), "stopped")
        return state, self._media.get("currentTime") or 0, duration

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._socket.close()


def find(seconds: float = 3) -> list[Device]:
    """Todos los equipos de la red que pueden reproducir."""
    found: list[Device] = []
    jobs = [
        threading.Thread(target=lambda search=search: found.extend(search(seconds)), daemon=True)
        for search in (find_dlna, find_chromecasts)
    ]
    for job in jobs:
        job.start()
    for job in jobs:
        job.join(seconds + 2 * TIMEOUT)
    return sorted(found, key=lambda device: device.name.casefold())


class Cast:
    """Un envío en curso. Atiende las órdenes en su propio hilo y avisa de cómo va."""

    def __init__(self, device: Device, path: str, title: str, start: float, notify):
        """notify(estado, posición, duración) se llama desde el hilo del envío.

        Estados: loading, playing, paused, stopped, failed y unreachable (la tele nunca llegó a pedir el archivo).
        """
        self.device, self._notify = device, notify
        self._orders: queue.Queue = queue.Queue()
        self._file, self._title, self._start = path, title, start
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def order(self, name: str, *values) -> None:
        """play, pause, seek, volume o stop."""
        self._orders.put((name, values))

    def close(self, wait: float = 3) -> None:
        """Para la tele y deja de servir el archivo."""
        self.order("stop")
        self._thread.join(wait)

    def _run(self) -> None:
        server = remote = None
        final = "stopped"
        try:
            server = MediaServer(self._file, self.device.host)
            remote = (DlnaRemote if self.device.kind == DLNA else ChromecastRemote)(self.device)
            self._notify("loading", self._start, 0)
            remote.load(server.url, server.mime, self._title, self._start)
            self._follow(remote)
        except (CastError, OSError):
            final = "failed" if not server or server.asked else "unreachable"  # sin pedirlo: suele ser el cortafuegos
        finally:
            if remote:
                with contextlib.suppress(CastError):
                    remote.stop()
                remote.close()
            if server:
                server.close()
            self._notify(final, 0, 0)

    def _follow(self, remote) -> None:
        started, misses = False, 0
        limit = time.monotonic() + 30
        while True:
            try:
                name, values = self._orders.get(timeout=1)
                if name == "stop":
                    return
                with contextlib.suppress(CastError):  # una orden que no acepta no corta la película
                    getattr(remote, name)(*values)
            except queue.Empty:
                pass
            try:
                state, position, duration = remote.status()
                misses = 0
            except CastError:
                misses += 1
                if misses > 3:
                    raise
                continue
            started = started or state in ("playing", "paused")
            if state == "stopped":
                if started:
                    return
                if time.monotonic() > limit:
                    raise CastError("no empezó")
                state = "loading"
            self._notify(state, position, duration)
