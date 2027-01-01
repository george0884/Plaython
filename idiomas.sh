#!/bin/bash
# Pone al día las traducciones cuando cambian los textos del programa. Necesita el paquete gettext.
#   bash idiomas.sh        actualiza la plantilla y todos los idiomas
#   bash idiomas.sh pt     además empieza uno nuevo (código del idioma)
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
carpeta=plaython/idiomas
xgettext --language=Python --keyword=tr --keyword=N_ --from-code=UTF-8 --sort-by-file --no-wrap \
    --package-name=Plaython --copyright-holder=Oldtheone \
    --msgid-bugs-address=https://github.com/george0884/Plaython/issues \
    -o "$carpeta/plaython.pot" plaython/*.py
# Sin fecha ni números de línea: la plantilla solo cambia si cambian los textos
sed -i -e '/^"POT-Creation-Date:/d' -e 's/^\(#: .*\)$/\1/' -e '/^#: /s/:[0-9]\+//g' -e 's/charset=CHARSET/charset=UTF-8/' \
    "$carpeta/plaython.pot"
if [ -n "${1:-}" ] && [ ! -e "$carpeta/$1.po" ]; then
    msginit --no-translator --no-wrap -l "$1" -i "$carpeta/plaython.pot" -o "$carpeta/$1.po"
    sed -i 's/charset=ASCII/charset=UTF-8/' "$carpeta/$1.po"
fi
for po in "$carpeta"/*.po; do
    msgmerge --quiet --update --backup=none --no-wrap --no-fuzzy-matching "$po" "$carpeta/plaython.pot"
    printf '%s: ' "$(basename "$po")"
    msgfmt --check --statistics -o /dev/null "$po" 2>&1
done
