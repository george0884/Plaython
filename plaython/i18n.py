"""Idiomas: el español está en el código y los demás, en idiomas/*.po, que se leen sin compilar.

tr("texto") da la traducción. N_("texto") solo marca un texto que se traduce más tarde, al mostrarlo."""

import ast
import re
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

SOURCE = "es"
FOLDER = Path(__file__).with_name("idiomas")
NAMES = {"es": "Español", "en": "English"}

language = SOURCE
_texts: dict[str, str] = {}
_qt: QTranslator | None = None


def read_po(path: Path) -> dict[str, str]:
    """Textos ya traducidos de un .po. Los dudosos (fuzzy) se ignoran, igual que hace gettext."""
    texts = {}
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8")):
        parts, key = {"msgid": "", "msgstr": ""}, None
        for line in block.splitlines():
            if line.startswith("#"):
                if line.startswith("#~") or (line.startswith("#,") and "fuzzy" in line):
                    parts, key = {"msgid": "", "msgstr": ""}, None
                    break
                continue
            word, _space, rest = line.partition(" ")
            if word in parts:
                key, line = word, rest
            if key and line.startswith('"'):
                parts[key] += ast.literal_eval(line)
        if parts["msgid"] and parts["msgstr"]:
            texts[parts["msgid"]] = parts["msgstr"]
    return texts


def available() -> dict[str, str]:
    """Idiomas que se pueden elegir, con su nombre en ese idioma."""
    codes = [SOURCE, *sorted(path.stem for path in FOLDER.glob("*.po"))]
    return {code: NAMES.get(code) or QLocale(code).nativeLanguageName().capitalize() or code for code in codes}


def system_language() -> str:
    """El primer idioma del sistema que esté traducido; si no hay ninguno, inglés."""
    codes = available()
    for name in QLocale.system().uiLanguages():
        full = name.replace("-", "_")
        for code in (full, full.split("_")[0]):
            if code in codes:
                return code
    return "en" if "en" in codes else SOURCE


def use(code: str = "") -> None:
    """Cambia de idioma; vacío, el del sistema. Lo que falte por traducir se ve en inglés."""
    global language, _qt
    language = code if code in available() else system_language()
    _texts.clear()
    if language != SOURCE:
        for name in dict.fromkeys(("en", language)):
            if (path := FOLDER / f"{name}.po").exists():
                _texts.update(read_po(path))
    if app := QCoreApplication.instance():  # los botones propios de Qt: Aceptar, Cancelar...
        if _qt:
            app.removeTranslator(_qt)
        _qt = QTranslator()
        folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if _qt.load(f"qtbase_{language}", folder):
            app.installTranslator(_qt)


def tr(text: str) -> str:
    return _texts.get(text, text)


def N_(text: str) -> str:
    return text


def decimal(text: str) -> str:
    """Un número con el separador decimal del idioma."""
    return text.replace(".", QLocale(language).decimalPoint())
