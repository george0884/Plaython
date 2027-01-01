"""Idiomas: que no falte ningún texto por marcar ni por traducir, y que el programa los muestre."""

import ast
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication

from plaython import equalizer, i18n
from plaython.engine import VISUALIZATIONS, quality_text
from plaython.eqwindow import EqualizerDialog
from plaython.widgets import ACCENTS, THEMES

CODE = Path(i18n.__file__).parent
LANGUAGES = sorted(path.stem for path in i18n.FOLDER.glob("*.po"))
# Lo que parece un texto en español y no se muestra, o es un nombre propio
NOT_SHOWN = {"Español", "Osciloscopio", "respuesta sin versión", "Plaython v"}
NOT_SHOWN |= {"cortó", "no empezó", "cerró", "dañado", "la copia no coincide"}  # motivos internos: no salen en pantalla


@pytest.fixture(autouse=True)
def back_to_spanish():
    yield
    i18n.use("es")


def strings():
    """(archivo, texto, si está marcado con tr o N_) de cada cadena del programa que no sea documentación."""
    for path in sorted(CODE.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        marked = {
            id(part)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("tr", "N_")
            for argument in node.args
            for part in ast.walk(argument)
        }
        in_fstring = {
            id(part)
            for node in ast.walk(tree)
            if isinstance(node, ast.JoinedStr)
            for value in node.values
            if isinstance(value, ast.FormattedValue)
            for part in ast.walk(value)
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                # xgettext no mira dentro de los {} de una f-string
                yield path.name, node.value, id(node) in marked and id(node) not in in_fstring


def test_every_text_is_marked():
    spanish = re.compile(r"[áéíóúñ¿«]|^[A-ZÁÉÍÓÚ][a-záéíóúñ]+( [a-záéíóúñ]+)+|\b(el|la|los|las|una?|con|de|del)\b ")
    missing = [
        (name, text)
        for name, text, marked in strings()
        if not marked and spanish.search(text) and text not in NOT_SHOWN
    ]
    assert not missing


@pytest.mark.parametrize("code", LANGUAGES)
def test_translations_keep_the_placeholders(code):
    for text, translated in i18n.read_po(i18n.FOLDER / f"{code}.po").items():
        for pattern in (r"\{\w*\}", r"</?\w+", r"Ctrl\+\w"):
            assert sorted(re.findall(pattern, text)) == sorted(re.findall(pattern, translated)), (text, translated)
        assert text.count("&") == translated.count("&"), (text, translated)


def test_english_is_complete():
    texts = {text for _, text, marked in strings() if marked}
    assert not texts - set(i18n.read_po(i18n.FOLDER / "en.po"))


def test_po_reader_skips_what_is_not_ready(tmp_path):
    (tmp_path / "x.po").write_text(
        'msgid ""\nmsgstr "Language: x\\n"\n\n'
        '#: a.py\nmsgid "uno"\nmsgstr "one"\n\n'
        'msgid ""\n"dos "\n"\\"líneas\\""\nmsgstr ""\n"two "\n"\\"lines\\""\n\n'
        '#, fuzzy\nmsgid "dudoso"\nmsgstr "doubtful"\n\n'
        'msgid "pendiente"\nmsgstr ""\n\n'
        '#~ msgid "viejo"\n#~ msgstr "old"\n',
        encoding="utf-8",
    )
    assert i18n.read_po(tmp_path / "x.po") == {"uno": "one", 'dos "líneas"': 'two "lines"'}


def test_language_follows_the_system(monkeypatch, tmp_path):
    def system(*names):
        monkeypatch.setattr(QLocale, "uiLanguages", lambda self: list(names))
        i18n.use("")
        return i18n.language

    assert system("es-AR", "es", "en") == "es"
    assert system("en-US") == "en"
    assert system("de-DE", "es") == "es"
    assert system("ja-JP") == system("C") == "en"
    i18n.use("no-existe")
    assert i18n.language == "en"
    # Un idioma a medias: lo que falta se ve en inglés
    (tmp_path / "en.po").write_text('msgid "Noche"\nmsgstr "Night"\n\nmsgid "Claro"\nmsgstr "Light"\n')
    (tmp_path / "pt.po").write_text('msgid "Noche"\nmsgstr "Noite"\n\nmsgid "Claro"\nmsgstr ""\n')
    monkeypatch.setattr(i18n, "FOLDER", tmp_path)
    assert system("pt-BR") == "pt"
    assert (i18n.tr("Noche"), i18n.tr("Claro")) == ("Noite", "Light")


@pytest.mark.parametrize("code", LANGUAGES)
def test_choices_do_not_collide(code):
    """Dos opciones del mismo menú con el mismo texto se quedarían en una."""
    i18n.use(code)
    for names in (THEMES, ACCENTS, VISUALIZATIONS, equalizer.PRESETS):
        assert len({i18n.tr(name) for name in names}) == len(names)


def test_window_in_english(make_window):  # noqa: F811
    i18n.use("en")
    window = make_window()
    window.theme_actions["Bosque"].trigger()
    assert [action.text() for action in window.menuBar().actions()] == [
        "&File",
        "&Playback",
        "&Sound",
        "&Video",
        "Vie&w",
        "&Help",
    ]
    assert window.theme_actions["Bosque"].text() == "Forest" and window.theme_actions["Bosque"].isChecked()
    window.theme_actions["Claro"].trigger()
    window.language_actions["es"].trigger()
    assert (
        window.settings.value("theme") == "Claro" and window.settings.value("language") == "es"
    )  # se guarda igual en todos
    window.set_theme("Noche")


def test_equalizer_in_english(app):  # noqa: F811
    i18n.use("en")
    dialog = EqualizerDialog(equalizer.default())
    dialog.presets.setCurrentIndex(dialog.presets.findText("Classical"))
    dialog.presets.activated.emit(dialog.presets.currentIndex())
    assert dialog.state["gains"] == equalizer.preset("Clásica", len(dialog.faders))
    assert dialog.presets.currentText() == "Classical"
    dialog.save_preset("Mine")
    assert dialog.presets.currentText() == "Classical" and "Mine" in dialog.state["presets"]


def test_numbers_and_qt_buttons(app):  # noqa: F811
    i18n.use("es")
    assert quality_text("flac", 44100, 0, 16) == "FLAC · Sin pérdida · 16 bits · 44,1 kHz"
    assert QApplication.translate("QPlatformTheme", "Cancel") == "Cancelar"
    i18n.use("en")
    assert quality_text("flac", 44100, 0, 16) == "FLAC · Lossless · 16 bits · 44.1 kHz"
    assert QApplication.translate("QPlatformTheme", "Cancel") == "Cancel"
