"""Lectura y escritura de listas M3U."""

import os
from pathlib import Path

from .media import is_url, to_path


def read_m3u(filename: str) -> list[str]:
    raw = Path(filename).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    base = Path(filename).resolve().parent
    paths = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if is_url(line):
            paths.append(to_path(line))
        else:
            paths.append(os.path.normpath(base / line))
    return paths


def write_m3u(filename: str, tracks: list[dict]) -> None:
    lines = ["#EXTM3U"]
    for track in tracks:
        name = " - ".join(part for part in (track["artist"], track["title"]) if part)
        lines.append(f"#EXTINF:{int(track['duration'] or -1)},{name}")
        lines.append(track["path"])
    Path(filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
