#!/bin/bash
# Arma el repositorio apt de Plaython junto con la web (docs/), para GitHub Pages.
#   bash empaquetado/armar-repo-debian.sh PAQUETE.deb [CARPETA]     por defecto: sitio/
#
# Firma con la clave GPG que diga REPO_CLAVE (huella o correo). Sin ella queda sin firmar: sirve solo para probarlo
# ("deb [trusted=yes] file:..."), apt no acepta uno así de internet.
# Necesita: sudo apt install apt-utils gnupg
set -euo pipefail
deb=$(realpath "$1")
cd "$(dirname "$0")/.."
raiz=$PWD
sitio=$(realpath -m "${2:-sitio}")
url="${REPO_URL:-https://george0884.github.io/Plaython}"
suite=stable

rm -rf -- "$sitio"
mkdir -p "$sitio"
cp -r docs/. "$sitio/"
for n in plaython.gpg plaython.sources dists pool; do
    [ ! -e "$sitio/$n" ] || { echo "❌ La web pisaría $n del repositorio apt"; exit 1; }
done
cd "$sitio"
mkdir -p pool/main/p/plaython "dists/$suite/main/binary-amd64"
cp "$deb" pool/main/p/plaython/
apt-ftparchive packages pool > "dists/$suite/main/binary-amd64/Packages"
gzip -9nk "dists/$suite/main/binary-amd64/Packages"
release=$(mktemp)
trap 'rm -f -- "$release"' EXIT
apt-ftparchive \
    -o APT::FTPArchive::Release::Origin="Plaython" \
    -o APT::FTPArchive::Release::Label="Plaython" \
    -o APT::FTPArchive::Release::Suite="$suite" \
    -o APT::FTPArchive::Release::Codename="$suite" \
    -o APT::FTPArchive::Release::Architectures="amd64" \
    -o APT::FTPArchive::Release::Components="main" \
    -o APT::FTPArchive::Release::Description="Plaython para Debian, Ubuntu y derivadas" \
    release "dists/$suite" > "$release"
install -m 644 "$release" "dists/$suite/Release"

if [ -n "${REPO_CLAVE:-}" ]; then
    firmar=(gpg --batch --yes --local-user "$REPO_CLAVE")
    [ -z "${REPO_CLAVE_FRASE:-}" ] || firmar+=(--pinentry-mode loopback --passphrase "$REPO_CLAVE_FRASE")
    "${firmar[@]}" --clearsign -o "dists/$suite/InRelease" "dists/$suite/Release"
    "${firmar[@]}" --armor --detach-sign -o "dists/$suite/Release.gpg" "dists/$suite/Release"
    gpg --batch --export "$REPO_CLAVE" > plaython.gpg
    gpgv --keyring ./plaython.gpg "dists/$suite/InRelease" > /dev/null 2>&1 \
        || { echo "❌ La firma no se comprueba con la clave pública exportada"; exit 1; }
    firmado="firmado"
else
    firmado="SIN FIRMAR (solo para probar)"
fi

cat > plaython.sources << EOF
Types: deb
URIs: $url
Suites: $suite
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/plaython.gpg
EOF
cd "$raiz"
echo "✓ Repositorio en $sitio, $firmado"
