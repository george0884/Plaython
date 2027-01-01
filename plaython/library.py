"""Biblioteca en SQLite: carpetas, pistas, favoritos, historial y listas."""

import os
import re
import sqlite3
import time
import unicodedata
from collections.abc import Callable

from .i18n import tr
from .media import find_media, is_url, read_track

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (path TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS tracks (
    path TEXT PRIMARY KEY, kind TEXT, title TEXT, artist TEXT, album TEXT, genre TEXT,
    year INTEGER, track INTEGER, duration REAL, mtime REAL, added REAL,
    plays INTEGER DEFAULT 0, last_played REAL DEFAULT 0, favorite INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS playlists (id INTEGER PRIMARY KEY, name TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS playlist_items (
    playlist INTEGER REFERENCES playlists(id) ON DELETE CASCADE,
    position INTEGER, path TEXT, PRIMARY KEY (playlist, position)
);
CREATE TABLE IF NOT EXISTS positions (path TEXT PRIMARY KEY, position REAL, saved REAL);
CREATE TABLE IF NOT EXISTS gains (path TEXT PRIMARY KEY, mtime REAL, gain REAL);
"""
VIEWS = {
    "songs": "kind='audio' ORDER BY artist COLLATE NOCASE, album COLLATE NOCASE, track, title COLLATE NOCASE",
    "videos": "kind='video' ORDER BY title COLLATE NOCASE",
    "favorites": "favorite=1 ORDER BY title COLLATE NOCASE",
    "most_played": "plays>0 ORDER BY plays DESC, last_played DESC LIMIT 100",
    "recent": "1 ORDER BY added DESC, path LIMIT 100",
}
GROUPS = ("artist", "album", "genre")


def fold(text: str) -> str:
    """Minúsculas y sin acentos, para buscar 'cancion' y encontrar 'Canción'."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in text if not unicodedata.combining(char))


def natural(text: str) -> list:
    """Para ordenar como en el disco: «2 - Sur» antes que «10 - Norte»."""
    return [(0, int(part), "") if part.isdecimal() else (1, 0, part) for part in re.split(r"(\d+)", fold(text)) if part]


def matches(track: dict, query: str) -> bool:
    haystack = fold(" ".join((track["title"], track["artist"], track["album"], track["genre"])))
    return all(word in haystack for word in fold(query).split())


class Library:
    def __init__(self, filename: str):
        self.filename = filename
        self.db = sqlite3.connect(filename, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA secure_delete=ON")  # lo que se olvida no queda en el archivo
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def _rows(self, sql: str, args: tuple = ()) -> list[dict]:
        return [dict(row) for row in self.db.execute(sql, args)]

    # Carpetas y análisis

    def folders(self) -> list[str]:
        return [row["path"] for row in self._rows("SELECT path FROM folders ORDER BY path")]

    def add_folder(self, path: str) -> None:
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO folders VALUES (?)", (os.path.abspath(path),))

    def remove_folder(self, path: str) -> None:
        """Olvida la carpeta y sus pistas. No toca los archivos."""
        with self.db:
            self.db.execute("DELETE FROM folders WHERE path=?", (path,))
            others = self.folders()
            for known in self._paths_in(path):
                if not any(_inside(known, other) for other in others):
                    self.db.execute("DELETE FROM tracks WHERE path=?", (known,))

    def _paths_in(self, folder: str) -> list[str]:
        return [r["path"] for r in self._rows("SELECT path FROM tracks") if _inside(r["path"], folder)]

    def scan(
        self,
        progress: Callable[[int, int], None] = lambda done, total: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> int:
        """Añade lo nuevo, relee lo modificado y quita lo borrado. Devuelve los cambios."""
        # Una carpeta que no existe o está vacía puede ser un disco sin montar:
        # sus pistas se conservan para no perder favoritos ni historial.
        found = {folder: find_media(folder) for folder in self.folders()}
        files = sorted({path for paths in found.values() for path in paths})
        known = {r["path"]: r["mtime"] for r in self._rows("SELECT path, mtime FROM tracks")}
        changes = 0
        for done, path in enumerate(files, 1):
            if cancelled():
                break
            try:
                mtime = os.path.getmtime(path)
                if known.get(path) != mtime:
                    self.save_track(read_track(path), mtime)
                    changes += 1
            except (OSError, UnicodeEncodeError):
                continue  # archivo borrado mientras tanto o con un nombre no válido
            if done % 25 == 0 or done == len(files):
                self.db.commit()
                progress(done, len(files))
        else:
            present = set(files)
            for folder, paths in found.items():
                if not paths:
                    continue
                for path in self._paths_in(folder):
                    if path not in present:
                        self.db.execute("DELETE FROM tracks WHERE path=?", (path,))
                        changes += 1
        self.db.commit()
        return changes

    def save_track(self, track: dict, mtime: float) -> None:
        self.db.execute(
            """INSERT INTO tracks (path, kind, title, artist, album, genre, year, track, duration, mtime, added)
            VALUES (:path, :kind, :title, :artist, :album, :genre, :year, :track, :duration, :mtime, :added)
            ON CONFLICT(path) DO UPDATE SET title=excluded.title, artist=excluded.artist,
            album=excluded.album, genre=excluded.genre, year=excluded.year, track=excluded.track,
            duration=excluded.duration, mtime=excluded.mtime""",
            {**track, "mtime": mtime, "added": time.time()},
        )

    def refresh(self, path: str) -> dict:
        """Relee un archivo tras editar sus etiquetas, si está en la biblioteca."""
        if self._rows("SELECT path FROM tracks WHERE path=?", (path,)):
            with self.db:
                self.save_track(read_track(path), os.path.getmtime(path))
        return self.track(path)

    # Consultas

    def view(self, name: str) -> list[dict]:
        return self._rows(f"SELECT * FROM tracks WHERE {VIEWS[name]}")

    def track(self, path: str) -> dict:
        rows = self._rows("SELECT * FROM tracks WHERE path=?", (path,))
        return rows[0] if rows else read_track(path)

    def groups(self, field: str) -> list[dict]:
        """Valores distintos de un campo, con número de pistas y una ruta de muestra."""
        assert field in GROUPS
        return self._rows(
            f"""SELECT {field} AS name, COUNT(*) AS count, MIN(path) AS path,
            CASE WHEN COUNT(DISTINCT artist)=1 THEN MIN(artist) ELSE ? END AS artist
            FROM tracks WHERE kind='audio' GROUP BY {field} ORDER BY {field} COLLATE NOCASE""",
            (tr("Varios artistas"),),
        )

    def group_tracks(self, field: str, value: str) -> list[dict]:
        assert field in GROUPS
        return self._rows(
            f"""SELECT * FROM tracks WHERE kind='audio' AND {field}=?
            ORDER BY album COLLATE NOCASE, track, title COLLATE NOCASE""",
            (value,),
        )

    def folder(self, path: str) -> tuple[list[dict], list[dict]]:
        """Lo que hay directamente en una carpeta: sus subcarpetas con contenido y sus pistas, por nombre de archivo."""
        counts: dict[str, int] = {}
        tracks = []
        start = len(path.rstrip(os.sep)) + 1
        for track in self.folder_tracks(path):
            name, _, inside = track["path"][start:].partition(os.sep)
            if inside:
                counts[name] = counts.get(name, 0) + 1
            else:
                tracks.append(track)
        folders = [{"name": n, "path": os.path.join(path, n), "count": counts[n]} for n in sorted(counts, key=natural)]
        return folders, tracks

    def folder_tracks(self, path: str) -> list[dict]:
        """Todas las pistas de una carpeta y de lo que hay dentro, como se ven en el disco."""
        found = [track for track in self._rows("SELECT * FROM tracks") if _inside(track["path"], path)]
        return sorted(found, key=lambda track: [natural(part) for part in track["path"].split(os.sep)])

    def top_folders(self) -> list[dict]:
        """Las carpetas de la biblioteca, sin las que ya están dentro de otra."""
        every = self.folders()
        tops = [path for path in every if not any(_inside(path, other) for other in every if other != path)]
        paths = [row["path"] for row in self._rows("SELECT path FROM tracks")]
        return [{"name": p, "path": p, "count": sum(_inside(path, p) for path in paths)} for p in tops]

    # Volumen parejo

    def gain(self, path: str, mtime: float) -> float | None:
        rows = self._rows("SELECT gain FROM gains WHERE path=? AND mtime=?", (path, mtime))
        return rows[0]["gain"] if rows else None

    def set_gain(self, path: str, mtime: float, gain: float) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO gains VALUES (?, ?, ?)", (path, mtime, gain))

    def forget(self, path: str) -> None:
        """Borra todo rastro de un archivo: pista, historial, posición y listas."""
        with self.db:
            for table in ("tracks", "positions", "playlist_items", "gains"):
                self.db.execute(f"DELETE FROM {table} WHERE path=?", (path,))

    # Historial y favoritos

    def mark_played(self, path: str) -> None:
        with self.db:
            self.db.execute("UPDATE tracks SET plays=plays+1, last_played=? WHERE path=?", (time.time(), path))

    def position(self, path: str) -> float:
        """Segundo en el que se dejó un vídeo, o 0."""
        rows = self._rows("SELECT position FROM positions WHERE path=?", (path,))
        return rows[0]["position"] if rows else 0

    def set_position(self, path: str, position: float) -> None:
        """Con 0 lo olvida. Se guardan los 500 más recientes."""
        with self.db:
            if position:
                self.db.execute("INSERT OR REPLACE INTO positions VALUES (?, ?, ?)", (path, position, time.time()))
                self.db.execute(
                    "DELETE FROM positions WHERE path NOT IN (SELECT path FROM positions ORDER BY saved DESC LIMIT 500)"
                )
            else:
                self.db.execute("DELETE FROM positions WHERE path=?", (path,))

    def forget_positions(self) -> None:
        with self.db:
            self.db.execute("DELETE FROM positions")

    def set_duration(self, path: str, duration: float) -> None:
        with self.db:
            self.db.execute("UPDATE tracks SET duration=? WHERE path=? AND duration=0", (duration, path))

    def set_favorite(self, path: str, favorite: bool) -> None:
        with self.db:
            if favorite and not is_url(path) and os.path.exists(path):
                if not self._rows("SELECT path FROM tracks WHERE path=?", (path,)):
                    self.save_track(read_track(path), os.path.getmtime(path))
            self.db.execute("UPDATE tracks SET favorite=? WHERE path=?", (int(favorite), path))

    # Listas de reproducción

    def playlists(self) -> list[dict]:
        return self._rows("SELECT * FROM playlists ORDER BY name COLLATE NOCASE")

    def create_playlist(self, name: str) -> int:
        """Crea una lista. Si el nombre ya existe añade un número."""
        taken = {row["name"] for row in self.playlists()}
        unique, number = name, 2
        while unique in taken:
            unique, number = f"{name} ({number})", number + 1
        with self.db:
            return self.db.execute("INSERT INTO playlists (name) VALUES (?)", (unique,)).lastrowid

    def rename_playlist(self, playlist: int, name: str) -> bool:
        try:
            with self.db:
                self.db.execute("UPDATE playlists SET name=? WHERE id=?", (name, playlist))
            return True
        except sqlite3.IntegrityError:
            return False

    def delete_playlist(self, playlist: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM playlists WHERE id=?", (playlist,))

    def playlist_paths(self, playlist: int) -> list[str]:
        rows = self._rows("SELECT path FROM playlist_items WHERE playlist=? ORDER BY position", (playlist,))
        return [row["path"] for row in rows]

    def playlist_tracks(self, playlist: int) -> list[dict]:
        return [self.track(path) for path in self.playlist_paths(playlist)]

    def set_playlist(self, playlist: int, paths: list[str]) -> None:
        with self.db:
            self.db.execute("DELETE FROM playlist_items WHERE playlist=?", (playlist,))
            self.db.executemany(
                "INSERT INTO playlist_items VALUES (?, ?, ?)",
                [(playlist, position, path) for position, path in enumerate(paths)],
            )

    def add_to_playlist(self, playlist: int, paths: list[str]) -> None:
        self.set_playlist(playlist, self.playlist_paths(playlist) + paths)


def _inside(path: str, folder: str) -> bool:
    return path.startswith(folder.rstrip(os.sep) + os.sep)
