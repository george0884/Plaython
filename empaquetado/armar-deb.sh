#!/bin/bash
# Arma el paquete .deb (Debian 12, Ubuntu 24.04 y posteriores, x86_64).
#   bash empaquetado/armar-deb.sh [CARPETA]     lo deja en CARPETA (por defecto: salida/)
# Necesita: sudo apt install build-essential debhelper python3-pip
set -euo pipefail
cd "$(dirname "$0")/.."
raiz=$PWD
salida=$(realpath -m "${1:-salida}")
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' plaython/__init__.py)
fecha=$(sed -n "s/^## \[$version\] — //p" CHANGELOG.md)
[ -n "$fecha" ] || { echo "❌ Falta la entrada de $version en CHANGELOG.md"; exit 1; }

trabajo=$(mktemp -d)
trap 'rm -rf -- "$trabajo"' EXIT
mkdir -p "$trabajo/src" "$salida"
git ls-files -co --exclude-standard -z | grep -zv '^\(docs\|tests\)/' | tar --null -T - -cf - | tar -xf - -C "$trabajo/src"
bash empaquetado/bajar-dependencias.sh "$trabajo/src/vendor"
cat > "$trabajo/src/debian/changelog" << EOF
plaython ($version) stable; urgency=medium

  * Plaython $version: los cambios están en
    https://github.com/george0884/Plaython/blob/main/CHANGELOG.md

 -- $(sed -n 's/^Maintainer: //p' debian/control)  $(LC_ALL=C date -u -R -d "$fecha 12:00")
EOF
# La fecha de la versión, para que el mismo código dé el mismo paquete
SOURCE_DATE_EPOCH=$(date -u -d "$fecha 12:00" +%s)
export SOURCE_DATE_EPOCH
echo "📦 Armando plaython $version..."
if ! (cd "$trabajo/src" && dpkg-buildpackage -b -us -uc > "$trabajo/armado.log" 2>&1); then
    tail -n 30 "$trabajo/armado.log"
    echo "❌ No se pudo armar el paquete"
    exit 1
fi
cp "$trabajo/plaython_${version}_amd64.deb" "$salida/"
cd "$raiz"
echo "✓ $salida/plaython_${version}_amd64.deb ($(du -h "$salida/plaython_${version}_amd64.deb" | cut -f1))"
