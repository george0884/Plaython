#!/bin/bash
# Abre un Plaython ya instalado en una pantalla virtual, le da una canción y comprueba que arranca.
#   bash empaquetado/probar.sh COMANDO     por ejemplo: plaython, o ./Plaython-0.6.0-x86_64.AppImage
# Necesita: xvfb y python3
set -euo pipefail
trabajo=$(mktemp -d)
trap 'rm -rf -- "$trabajo"' EXIT
export HOME=$trabajo XDG_CONFIG_HOME=$trabajo/config XDG_DATA_HOME=$trabajo/datos XDG_CACHE_HOME=$trabajo/cache
# TMPDIR propio: si no, le pasaría la canción a un Plaython ya abierto en lugar de abrirse
export XDG_RUNTIME_DIR=$trabajo TMPDIR=$trabajo
timeout --kill-after=5 60 "$@" --version || { echo "❌ No responde a --version"; exit 1; }
python3 - "$trabajo/prueba.wav" << 'EOF'
import sys, wave
with wave.open(sys.argv[1], "wb") as out:
    out.setparams((2, 2, 44100, 0, "NONE", ""))
    out.writeframes(b"\0" * 44100 * 4 * 3)
EOF
timeout --signal=TERM --kill-after=10 15 xvfb-run -a "$@" "$trabajo/prueba.wav" > "$trabajo/registro" 2>&1 || true
cat "$trabajo/registro"
if grep -q Traceback "$trabajo/registro"; then echo "❌ Falló al abrir"; exit 1; fi
base=$(find "$trabajo/datos" -name library.db)
[ -n "$base" ] || { echo "❌ No llegó a crear la biblioteca"; exit 1; }
echo "✓ Abre: biblioteca en ${base#"$trabajo"/}"
