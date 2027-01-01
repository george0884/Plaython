"""Archivos privados: se guardan cifrados y solo se ven, y se reproducen, con la contraseña.

La contraseña no se guarda en ninguna parte: de ella sale (con scrypt) la llave que abre la llave maestra, y esta abre
la de cada archivo. Sin la contraseña no hay forma de recuperarlos. Al reproducir se descifra en memoria, por trozos;
en el disco nunca queda una copia sin cifrar.
"""

import contextlib
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import struct
import time
from collections.abc import Callable
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .media import read_track

SCHEME = "privado"
MAGIC = b"PLAYTHON\x01"
CHUNK = 1024 * 1024
TAG = 16  # lo que ocupa de más cada trozo cifrado
SCRYPT = {"n": 2**17, "r": 8, "p": 1}
MIN_PASSWORD = 4
MAX_HEADER = 64 * 1024
_NAME = re.compile(r"[0-9a-f]{32}")


class VaultError(Exception):
    """El archivo está dañado o no es de este almacén."""


def _nonce(number: int) -> bytes:
    return number.to_bytes(12, "big")  # la llave de cada archivo es única: basta con no repetir el número de trozo


def _sealed(plain_size: int) -> int:
    """Cuánto ocupan cifrados esos bytes."""
    return plain_size + TAG * ((plain_size + CHUNK - 1) // CHUNK)


class Reader:
    """Lee un archivo cifrado desde cualquier punto, como si no lo estuviera. Es lo que usa mpv."""

    def __init__(self, path: Path, meta: dict, start: int):
        self._file = open(path, "rb")  # noqa: SIM115 - lo cierra close()
        self._cipher = AESGCM(bytes.fromhex(meta["key"]))
        self._start = start
        self.size = meta["size"]
        self._at = 0
        self._chunk, self._plain = -1, b""
        if os.fstat(self._file.fileno()).st_size != start + _sealed(self.size):
            self._file.close()
            raise VaultError("incompleto")

    def _load(self, number: int) -> bytes:
        if number != self._chunk:
            self._file.seek(self._start + number * (CHUNK + TAG))
            data = self._file.read(CHUNK + TAG)
            try:
                self._plain = self._cipher.decrypt(_nonce(number), data, None)
            except InvalidTag:
                raise VaultError("dañado") from None
            self._chunk = number
        return self._plain

    def read(self, count: int) -> bytes:
        if self._at >= self.size or count <= 0:
            return b""
        number, offset = divmod(self._at, CHUNK)
        data = self._load(number)[offset : offset + count]
        self._at += len(data)
        return data

    def seek(self, position: int) -> int:
        self._at = min(max(0, position), self.size)
        return self._at

    def close(self) -> None:
        self._file.close()


class Vault:
    def __init__(self, folder: str | Path):
        self.folder = Path(folder)
        self._config = self.folder / "llave.json"
        self._key: bytes | None = None

    @property
    def exists(self) -> bool:
        return self._config.exists()

    @property
    def is_open(self) -> bool:
        return self._key is not None

    # Contraseña

    @staticmethod
    def _derive(password: str, salt: bytes, cost: dict) -> AESGCM:
        return AESGCM(Scrypt(salt=salt, length=32, n=cost["n"], r=cost["r"], p=cost["p"]).derive(password.encode()))

    def _write_key(self, password: str, key: bytes) -> None:
        salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
        sealed = self._derive(password, salt, SCRYPT).encrypt(nonce, key, MAGIC)
        config = {**SCRYPT, "salt": salt.hex(), "nonce": nonce.hex(), "key": sealed.hex()}
        fresh = self._config.with_suffix(".nuevo")
        with open(fresh, "w") as file:
            json.dump(config, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(fresh, self._config)  # de una vez: un corte de luz no puede dejarla a medias

    def create(self, password: str) -> None:
        if self.exists:
            raise VaultError("ya existe")
        self.folder.mkdir(parents=True, exist_ok=True)
        os.chmod(self.folder, 0o700)
        key = secrets.token_bytes(32)
        self._write_key(password, key)
        self._key = key

    def _unwrap(self, password: str) -> bytes | None:
        try:
            config = json.loads(self._config.read_text())
            cipher = self._derive(password, bytes.fromhex(config["salt"]), config)
            return cipher.decrypt(bytes.fromhex(config["nonce"]), bytes.fromhex(config["key"]), MAGIC)
        except InvalidTag:
            return None
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise VaultError(str(error)) from error

    def open(self, password: str) -> bool:
        """False si la contraseña no es esa."""
        key = self._unwrap(password)
        if key is None:
            return False
        self._key = key
        for leftover in self.folder.glob("*.parcial"):  # de un guardado que se cortó
            with contextlib.suppress(OSError):
                leftover.unlink()
        return True

    def change_password(self, old: str, new: str) -> bool:
        key = self._unwrap(old)
        if key is None:
            return False
        self._write_key(new, key)
        return True

    def close(self) -> None:
        self._key = None

    # Archivos

    def _path(self, name: str) -> Path:
        if not _NAME.fullmatch(name):  # nunca sale de la carpeta
            raise VaultError("nombre")
        return self.folder / name

    def _read_header(self, path: Path) -> tuple[dict, int]:
        """Los datos del archivo y dónde empieza su contenido."""
        if self._key is None:
            raise VaultError("cerrado")
        with open(path, "rb") as file:
            start = file.read(len(MAGIC) + 4 + 12)
            if len(start) < len(MAGIC) + 16 or not start.startswith(MAGIC):
                raise VaultError("formato")
            length = struct.unpack(">I", start[len(MAGIC) : len(MAGIC) + 4])[0]
            if length > MAX_HEADER:
                raise VaultError("formato")
            sealed = file.read(length)
        try:
            meta = json.loads(AESGCM(self._key).decrypt(start[-12:], sealed, path.stem.encode()))
        except (InvalidTag, ValueError):
            raise VaultError("dañado") from None
        return meta, len(start) + length

    def items(self) -> list[dict]:
        """Los archivos guardados, como pistas de la biblioteca."""
        tracks = []
        for path in self.folder.iterdir() if self.is_open else ():
            if not _NAME.fullmatch(path.name):
                continue
            try:
                meta, _ = self._read_header(path)
            except (OSError, VaultError):
                continue
            tracks.append({**meta["track"], "path": f"{SCHEME}://{path.name}", "private": True, "added": meta["added"]})
        return sorted(tracks, key=lambda track: track["title"].casefold())

    def add(
        self,
        source: str,
        progress: Callable[[int, int], None] = lambda done, total: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> bool:
        """Guarda una copia cifrada y la comprueba leyéndola entera. El original no lo toca: lo borra quien llama.

        Devuelve False si se canceló. Lanza OSError si no hay espacio o no se puede leer.
        """
        if self._key is None:
            raise VaultError("cerrado")
        with open(source, "rb") as origin:
            before = os.fstat(origin.fileno())
            size = before.st_size
            if shutil.disk_usage(self.folder).free < _sealed(size) + 50 * 1024 * 1024:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            track = {**read_track(source), "plays": 0, "favorite": 0}
            del track["path"]
            key, name = secrets.token_bytes(32), secrets.token_hex(16)
            meta = {"file": os.path.basename(source), "key": key.hex(), "size": size, "added": time.time()}
            header = json.dumps({**meta, "track": track}).encode()
            nonce = secrets.token_bytes(12)
            sealed = AESGCM(self._key).encrypt(nonce, header, name.encode())
            partial, cipher, digest = self.folder / f"{name}.parcial", AESGCM(key), hashlib.sha256()
            try:
                with open(partial, "wb") as file:
                    os.chmod(partial, 0o600)
                    file.write(MAGIC + struct.pack(">I", len(sealed)) + nonce + sealed)
                    for number in range((size + CHUNK - 1) // CHUNK):
                        if cancelled():
                            return False
                        data = origin.read(CHUNK)
                        digest.update(data)
                        file.write(cipher.encrypt(_nonce(number), data, None))
                        progress(number * CHUNK, size * 2)
                    file.flush()
                    os.fsync(file.fileno())
                reader = Reader(partial, meta, len(MAGIC) + 16 + len(sealed))
                try:
                    check = hashlib.sha256()
                    while data := reader.read(CHUNK):
                        if cancelled():
                            return False
                        check.update(data)
                        progress(size + reader._at, size * 2)
                finally:
                    reader.close()
                after = os.stat(source)
                same_file = (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
                if check.digest() != digest.digest() or not same_file:
                    raise VaultError("la copia no coincide")
                os.replace(partial, self.folder / name)
                return True
            finally:
                partial.unlink(missing_ok=True)

    def reader(self, address: str) -> Reader:
        """Para reproducir privado://…"""
        path = self._path(address.removeprefix(f"{SCHEME}://"))
        return Reader(path, *self._read_header(path))

    def file_name(self, address: str) -> str:
        meta, _ = self._read_header(self._path(address.removeprefix(f"{SCHEME}://")))
        return os.path.basename(meta["file"]) or "video"

    def extract(
        self,
        address: str,
        target: str | Path,
        progress: Callable[[int, int], None] = lambda done, total: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> bool:
        """Saca una copia sin cifrar. No pisa nada: target no debe existir."""
        reader, done = self.reader(address), False
        try:
            with open(target, "xb") as file:
                try:
                    while data := reader.read(CHUNK):
                        if cancelled():
                            return False
                        file.write(data)
                        progress(reader._at, reader.size)
                    file.flush()
                    os.fsync(file.fileno())
                    done = True
                finally:
                    if not done:
                        os.unlink(target)
        finally:
            reader.close()
        return done

    def remove(self, address: str) -> None:
        self._path(address.removeprefix(f"{SCHEME}://")).unlink(missing_ok=True)


def free_name(folder: str | Path, name: str) -> Path:
    """Una ruta libre en esa carpeta: si ya existe, añade un número."""
    path = Path(folder) / name
    number = 2
    while path.exists():
        path = Path(folder) / f"{Path(name).stem} ({number}){Path(name).suffix}"
        number += 1
    return path
