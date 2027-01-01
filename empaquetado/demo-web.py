#!/usr/bin/env python3
"""Genera docs/demo-datos.js: menús, temas, iconos y textos de la simulación de la web, sacados del programa.

Hay que ejecutarlo después de cambiar un menú, un tema o un texto que use la simulación:

    python3 empaquetado/demo-web.py
"""

import json
import locale
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from plaython import __version__, equalizer, i18n, mainwindow, updates, widgets  # noqa: E402
from plaython.library import Library  # noqa: E402


def read_menu(actions) -> list[dict]:
    """Un menú de Qt, con sus submenús, como datos sueltos."""
    result = []
    for action in actions:
        if action.isSeparator():
            result.append({})
            continue
        entry = {"t": action.text().replace("&", "")}
        if keys := [key.toString() for key in action.shortcuts()]:
            entry["k"] = keys
        if action.menu():
            entry["m"] = read_menu(action.menu().actions())
        elif action.actionGroup():
            entry["r"] = 1
        elif action.isCheckable():
            entry["c"] = 1
        result.append(entry)
    return result


def read_window(language: str) -> list[dict]:
    i18n.use(language)
    with tempfile.TemporaryDirectory() as folder:
        settings = QSettings(f"{folder}/plaython.ini", QSettings.Format.IniFormat)
        window = mainwindow.MainWindow(Library(":memory:"), settings, ao="null")
        menu = read_menu(window.menuBar().actions())
        window.close()
    return menu


def pair(spanish: list[dict], english: list[dict], texts: dict) -> None:
    """Apunta la traducción de cada opción; hay textos que se arman con números y no están en el catálogo."""
    for one, other in zip(spanish, english, strict=True):
        if one:
            texts[one["t"]] = other["t"]
            pair(one.get("m", []), other.get("m", []), texts)


def main() -> None:
    os.environ.pop("APPIMAGE", None)
    updates.channel = lambda: "apt"  # los menús de quien lo instala en Ubuntu o Debian
    app = QApplication([])
    locale.setlocale(locale.LC_NUMERIC, "C")
    texts: dict[str, str] = {}
    menu = read_window("es")
    pair(menu, read_window("en"), texts)
    catalog = i18n.read_po(ROOT / "plaython/idiomas/en.po")
    code = (ROOT / "docs/demo.js").read_text()
    used = set(re.findall(r'\bT\("([^"]+)"', code)) | set(equalizer.PRESETS) | {mainwindow.PRIVACY}
    used |= {option[0] for option in mainwindow.AdjustDialog.OPTIONS}
    if missing := sorted(text for text in used if text not in catalog and text not in texts and text != "Gamma"):
        sys.exit("Textos de docs/demo.js que no están en el programa: " + "; ".join(missing))
    texts.update({text: catalog[text] for text in used if text in catalog})
    data = {
        "version": __version__,
        "menu": menu,
        "en": {text: other for text, other in texts.items() if text != other},
        "icons": widgets._SHAPES,
        "themes": {
            name: {accent: widgets.theme_colors(name, accent) for accent in ("", *widgets.ACCENTS)}
            for name in widgets.THEMES
        },
        "accents": {name: shades[0] for name, shades in widgets.ACCENTS.items()},
        "bands": equalizer.BANDS,
        "presets": equalizer.PRESETS,
        "adjust": mainwindow.AdjustDialog.OPTIONS,
        "privacy": mainwindow.PRIVACY,
    }
    target = ROOT / "docs/demo-datos.js"
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    target.write_text(
        f"// Generado por empaquetado/demo-web.py a partir del programa: no se edita a mano\nconst DEMO = {body};\n"
    )
    print(f"{target.relative_to(ROOT)}: {target.stat().st_size // 1024} KB")
    app.quit()


if __name__ == "__main__":
    main()
