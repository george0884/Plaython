#!/bin/bash
# Arma la AppImage: un solo archivo que corre en cualquier Linux x86_64 con glibc 2.39 o posterior.
#   bash empaquetado/armar-appimage.sh [CARPETA]     la deja en CARPETA (por defecto: salida/)
# Se arma en Ubuntu 24.04. Necesita:
#   sudo apt install python3-venv binutils curl file libmpv2 zsync libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0
set -euo pipefail
cd "$(dirname "$0")/.."
raiz=$PWD
salida=$(realpath -m "${1:-salida}")
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' plaython/__init__.py)
trabajo=$(mktemp -d)
trap 'rm -rf -- "$trabajo"' EXIT
mkdir -p "$salida"

herramienta() { # archivo, suma, dirección
    curl -fsSL --retry 3 -o "$trabajo/$1" "$3"
    echo "$2  $trabajo/$1" | sha256sum --check --quiet
}
herramienta appimagetool ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0 \
    https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
herramienta runtime 2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d \
    https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64
chmod +x "$trabajo/appimagetool"

python3 -m venv "$trabajo/venv"
"$trabajo/venv/bin/pip" install --quiet --disable-pip-version-check pyinstaller==6.22.3
"$trabajo/venv/bin/pip" install --quiet --disable-pip-version-check --only-binary=:all: \
    --require-hashes -r empaquetado/dependencias-appimage.txt
bash empaquetado/bajar-dependencias.sh "$trabajo/vendor"
mkdir "$trabajo/src"
cp -r plaython "$trabajo/src/"
rm -rf "$trabajo/src/plaython/__pycache__"
echo appimage > "$trabajo/src/plaython/canal"
libmpv=$(realpath "$(ldconfig -p | awk '/libmpv\.so\.2 .*x86-64/ {print $NF; exit}')")
cp "$libmpv" "$trabajo/libmpv.so.2"

echo "📦 Armando la AppImage de Plaython $version..."
cd "$trabajo"
if ! PYTHONPATH="$trabajo/src:$trabajo/vendor" venv/bin/pyinstaller --noconfirm --clean --name plaython \
    --paths "$trabajo/src" --paths "$trabajo/vendor" \
    --add-binary "$trabajo/libmpv.so.2:." \
    --add-data "$trabajo/src/plaython/plaython.svg:plaython" --add-data "$trabajo/src/plaython/canal:plaython" \
    --add-data "$trabajo/src/plaython/idiomas/*.po:plaython/idiomas" --add-data "$raiz/plaython.desktop:plaython" \
    --collect-submodules cryptography.hazmat.bindings --hidden-import _cffi_backend --hidden-import PySide6.QtOpenGL --exclude-module tkinter \
    "$raiz/empaquetado/appimage.py" > armado.log 2>&1; then
    tail -n 30 armado.log
    exit 1
fi
mv dist/plaython AppDir
# Las de gráficos y sistema tienen que ser las de cada equipo, no las de Ubuntu
rm -f AppDir/_internal/lib{stdc++,gcc_s,drm,gbm,EGL,GL,GLX,GLdispatch,OpenGL,wayland-client,wayland-egl}.so*
rm -f AppDir/_internal/lib{X11,xcb,asound,fontconfig,freetype,harfbuzz,z}.so*
# Estas, las del equipo si están (ver appimage.py)
mkdir AppDir/_internal/respaldo
mv AppDir/_internal/lib{va,va-drm,va-x11,va-wayland,vdpau,pipewire-0.3,jack}.so* AppDir/_internal/respaldo/
# PyInstaller no la incluye, libmpv la necesita y algunas distribuciones (Fedora) la traen en un paquete aparte
cp "$(realpath "$(ldconfig -p | awk '/libwayland-cursor\.so\.0 .*x86-64/ {print $NF; exit}')")" \
    AppDir/_internal/respaldo/libwayland-cursor.so.0
cp "$raiz/plaython.desktop" "$raiz/plaython/plaython.svg" AppDir/
mkdir -p AppDir/usr/share/metainfo
cp "$raiz/empaquetado/plaython.metainfo.xml" AppDir/usr/share/metainfo/
ln -s plaython AppDir/AppRun
bash "$raiz/empaquetado/licencias.sh" AppDir venv vendor "$salida/Plaython-$version-x86_64.fuentes.txt"
cd "$salida"
nombre="Plaython-$version-x86_64.AppImage"
# Con estos datos, AppImageUpdate y Gear Lever también encuentran las versiones nuevas
ARCH=x86_64 VERSION=$version "$trabajo/appimagetool" --appimage-extract-and-run --no-appstream \
    --runtime-file "$trabajo/runtime" \
    -u "gh-releases-zsync|george0884|Plaython|latest|Plaython-*-x86_64.AppImage.zsync" \
    "$trabajo/AppDir" "$nombre" > "$trabajo/tool.log" 2>&1 || { tail -n 30 "$trabajo/tool.log"; exit 1; }
[ -f "$nombre.zsync" ] || { echo "❌ No se creó $nombre.zsync"; exit 1; }
echo "✓ $salida/$nombre ($(du -h "$nombre" | cut -f1))"
