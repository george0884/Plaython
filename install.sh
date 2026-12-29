#!/usr/bin/env bash
#
# Instala Plaython para el usuario actual en Debian, Ubuntu, Arch, Fedora y derivados.
#
# Uso: ./install.sh              instala o actualiza
#      ./install.sh --uninstall  desinstala (conserva la biblioteca y los ajustes)

set -euo pipefail

SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARE="${XDG_DATA_HOME:-$HOME/.local/share}"
VENV="$SHARE/plaython/venv"
BIN="$HOME/.local/bin/plaython"
DESKTOP="$SHARE/applications/plaython.desktop"
ICON="$SHARE/icons/hicolor/scalable/apps/plaython.svg"

die() { echo "Error: $*" >&2; exit 1; }

as_root() {
  if [ "$(id -u)" -eq 0 ]; then "$@"; else sudo "$@"; fi
}

refresh_menu() {
  if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$SHARE/applications" || true
  fi
}

case "${1:-}" in
  "") ;;
  --uninstall)
    rm -rf "$VENV"
    rm -f "$BIN" "$DESKTOP" "$ICON"
    refresh_menu
    echo "Plaython desinstalado."
    exit 0
    ;;
  *) die "opción desconocida: $1" ;;
esac

echo "==> Instalando dependencias del sistema"
if command -v apt-get >/dev/null; then
  as_root apt-get update
  as_root apt-get install -y libmpv2 python3-venv libegl1 libgl1 libxcb-cursor0 libxkbcommon-x11-0
elif command -v pacman >/dev/null; then
  as_root pacman -S --needed --noconfirm mpv python
elif command -v dnf >/dev/null; then
  as_root dnf install -y mpv-libs python3
else
  echo "Sistema no reconocido: instala libmpv y Python 3.10 o posterior por tu cuenta."
fi

echo "==> Instalando Plaython"
rm -rf "$VENV"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --disable-pip-version-check "$SOURCE"

mkdir -p "$(dirname "$BIN")" "$(dirname "$DESKTOP")" "$(dirname "$ICON")"
ln -sf "$VENV/bin/plaython" "$BIN"
sed "s|^Exec=plaython|Exec=\"$BIN\"|" "$SOURCE/plaython.desktop" >"$DESKTOP"
cp "$SOURCE/plaython/plaython.svg" "$ICON"
refresh_menu

echo "==> Listo. Ábrelo desde el menú de aplicaciones o con: $BIN"
