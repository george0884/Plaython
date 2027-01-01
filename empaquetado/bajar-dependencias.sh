#!/bin/bash
# Baja lo de dependencias.txt a una carpeta y quita las partes de Qt que Plaython no usa.
#   bash empaquetado/bajar-dependencias.sh [CARPETA]     por defecto: vendor/
set -euo pipefail
cd "$(dirname "$0")/.."
raiz=$PWD
destino=$(realpath -m "${1:-vendor}")

rm -rf -- "$destino"
python3 -m pip install --quiet --disable-pip-version-check --no-deps --no-compile --only-binary=:all: \
    --platform manylinux_2_34_x86_64 --platform any --python-version 3.11 --implementation cp --abi abi3 --abi none \
    --require-hashes -r empaquetado/dependencias.txt --target "$destino"

rm -rf -- "$destino/bin" "$destino/share"
cd "$destino/PySide6"
modulos=(QtCore QtDBus QtGui QtNetwork QtOpenGL QtOpenGLWidgets QtSvg QtWidgets)
bibliotecas=(Core DBus Gui Network OpenGL OpenGLWidgets Svg WaylandClient WaylandEglClientHwIntegration
    Widgets WlShellIntegration XcbQpa)
complementos=(iconengines imageformats networkinformation platforminputcontexts platforms platformthemes tls
    wayland-decoration-client wayland-graphics-integration-client wayland-shell-integration xcbglintegrations)

mkdir nuevo
cp __init__.py _config.py _git_pyside_version.py libpyside6.abi3.so.* nuevo/
for m in "${modulos[@]}"; do cp "$m.abi3.so" nuevo/; done
mkdir -p nuevo/Qt/lib nuevo/Qt/plugins nuevo/Qt/translations
for b in "${bibliotecas[@]}"; do
    if [ -e "Qt/lib/libQt6$b.so.6" ]; then cp "Qt/lib/libQt6$b.so.6" nuevo/Qt/lib/; fi
done
cp Qt/lib/libicu*.so.* nuevo/Qt/lib/
for c in "${complementos[@]}"; do
    if [ -d "Qt/plugins/$c" ]; then cp -r "Qt/plugins/$c" nuevo/Qt/plugins/; fi
done
for idioma in es $(basename -s .po "$raiz"/plaython/idiomas/*.po); do # los botones propios de Qt
    for t in "Qt/translations/qtbase_$idioma.qm" "Qt/translations/qtbase_${idioma%%_*}.qm"; do
        if [ -e "$t" ]; then cp "$t" nuevo/Qt/translations/; fi
    done
done
# Complementos de cosas que no van: teclado virtual, pantallas sin escritorio y PDF
rm -f nuevo/Qt/plugins/platforminputcontexts/libqtvirtualkeyboardplugin.so
rm -f nuevo/Qt/plugins/platforms/libq{eglfs,linuxfb,vnc,vkkhrdisplay,minimalegl}.so nuevo/Qt/plugins/imageformats/libqpdf.so
cd ..
mv PySide6/nuevo PySide6.nuevo
rm -rf PySide6
mv PySide6.nuevo PySide6
find . -name '*.pyi' -delete

# Comprobación: a ninguna pieza le falta una biblioteca de Qt
if faltan=$(find PySide6 shiboken6 -name '*.so*' -type f -exec ldd {} + 2>/dev/null | grep 'not found' \
    | grep -E 'libQt6|libicu|pyside|shiboken' | sort -u) && [ -n "$faltan" ]; then
    printf '❌ Faltan bibliotecas de Qt:\n%s\n' "$faltan"
    exit 1
fi
echo "✓ Dependencias en $destino ($(du -sh "$destino" | cut -f1))"
