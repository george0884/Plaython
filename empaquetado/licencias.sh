#!/bin/bash
# Pone en la AppImage las licencias de todo lo que lleva dentro y dice dónde está el código fuente de cada cosa.
# Lo llama armar-appimage.sh. Si algún archivo queda sin licencia, falla: así no se publica una AppImage incompleta.
#   bash empaquetado/licencias.sh APPDIR VENV VENDOR FUENTES
set -euo pipefail
raiz=$(cd "$(dirname "$0")/.." && pwd)
app=$(realpath "$1") venv=$(realpath "$2") vendor=$(realpath "$3") fuentes=$(realpath -m "$4")
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$raiz/plaython/__init__.py")
docs=$app/usr/share/doc
trabajo=$(mktemp -d)
trap 'rm -rf -- "$trabajo"' EXIT

mkdir -p "$docs/plaython" "$docs/licencias-comunes"
cp "$raiz/LICENSE" "$raiz/CREDITOS.md" "$raiz"/empaquetado/licencias/*.txt "$docs/plaython/"
cp -L /usr/share/common-licenses/* "$docs/licencias-comunes/"
# Lo que viene de PyPI trae las suyas; PyInstaller pone el programa de arranque
for d in "$vendor"/*.dist-info "$venv"/lib/python3*/site-packages/{pyinstaller,cryptography,cffi,pycparser}-*.dist-info; do
    destino="$docs/$(basename "$d" .dist-info)"
    mkdir -p "$destino"
    cp "$d/METADATA" "$destino/"
    for parte in licenses sboms; do
        if [ -d "$d/$parte" ]; then cp -r "$d/$parte" "$destino/"; fi
    done
done

# El resto son bibliotecas de Ubuntu: de qué paquete sale cada una
# Solo en las carpetas del sistema: programas como los navegadores traen en /opt copias con el mismo nombre
find "$app" -name '*.so*' -type f -not -path '*/PySide6/*' -not -path '*/shiboken6/*' -printf '%f\n' | sort -u \
    | grep -vE '^(libQt6|libpyside6|libshiboken6|_rust\.abi3|_cffi_backend)|^libicu[a-z0-9]+\.so\.73$' > "$trabajo/archivos"
sed 's|^|*/|' "$trabajo/archivos" | xargs dpkg-query -S 2> /dev/null \
    | grep -E '^[^ ]+(, [^ ]+)*: /(usr/)?lib/(x86_64-linux-gnu|python3[.0-9]*)/' > "$trabajo/duenos" || true
: > "$trabajo/paquetes"
while read -r archivo; do
    paquete=$(awk -v f="/$archivo" 'substr($0, length($0) - length(f) + 1) == f {
        sub(/: \/.*/, ""); print; exit }' "$trabajo/duenos" | cut -d, -f1)
    if [ -z "$paquete" ]; then
        echo "❌ No se sabe de qué paquete de Ubuntu sale $archivo: falta su licencia"
        exit 1
    fi
    echo "$paquete" >> "$trabajo/paquetes"
done < "$trabajo/archivos"
sort -u -o "$trabajo/paquetes" "$trabajo/paquetes"

while read -r paquete; do
    nombre=${paquete%%:*}
    mkdir -p "$docs/$nombre"
    cp -L "/usr/share/doc/$nombre/copyright" "$docs/$nombre/" || { echo "❌ $nombre no trae su licencia"; exit 1; }
    # shellcheck disable=SC2016  # lo reemplaza dpkg-query
    dpkg-query -W -f '${source:Package} ${source:Version}\n' "$paquete" >> "$trabajo/fuentes"
done < "$trabajo/paquetes"

qt=$(basename "$vendor"/pyside6_essentials-*.dist-info .dist-info | cut -d- -f2)
{
    cat << EOF
Código fuente de lo que lleva la AppImage de Plaython $version
==========================================================

Cada línea es la versión exacta que va dentro. Todo se descarga gratis de los sitios indicados. Las licencias están
dentro de la AppImage, en usr/share/doc: se sacan con «./Plaython-$version-x86_64.AppImage --appimage-extract».
Si algún enlace falla, avisa en https://github.com/george0884/Plaython/issues y te pasamos el código.

Plaython $version    https://github.com/george0884/Plaython/tree/v$version
  (incluye los scripts con los que se arma: empaquetado/armar-appimage.sh)
Qt $qt    https://download.qt.io/archive/qt/${qt%.*}/$qt/submodules/
  (qtbase, qtsvg, qtwayland y qtimageformats)
PySide6 y Shiboken $qt    https://download.qt.io/official_releases/QtForPython/pyside6/
EOF
    while IFS='=' read -r nombre _ resto; do
        case $nombre in
            mpv | mutagen | cryptography | cffi | pycparser) echo "$nombre ${resto%% *} (Python)    https://pypi.org/project/$nombre/${resto%% *}/#files" ;;
        esac
    done < <(cat "$raiz"/empaquetado/dependencias{,-appimage}.txt)
    echo "  (cryptography incluye OpenSSL y bibliotecas de Rust: versiones y licencias en usr/share/doc/cryptography-*/sboms)"
    pyi=$(basename "$venv"/lib/python3*/site-packages/pyinstaller-*.dist-info .dist-info | cut -d- -f2)
    cat << EOF
PyInstaller $pyi    https://pypi.org/project/pyinstaller/$pyi/#files
type2-runtime 20251108    https://github.com/AppImage/type2-runtime/tree/20251108

Bibliotecas de Ubuntu, sin cambios (en cada página: «Downloads», con el código original y los parches):

EOF
    sort -u "$trabajo/fuentes" | while read -r nombre v; do
        echo "$nombre $v    https://launchpad.net/ubuntu/+source/$nombre/$v"
    done
} > "$fuentes"
cp "$fuentes" "$docs/plaython/FUENTES.txt"
echo "✓ Licencias de $(wc -l < "$trabajo/paquetes") paquetes de Ubuntu y código fuente en $(basename "$fuentes")"
