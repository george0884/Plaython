#!/bin/bash
# Sube Plaython a tu PPA de Launchpad: un paquete por cada versión de Ubuntu. Se corre en tu PC, porque firma con tu
# clave GPG (la que Launchpad tiene registrada).
#   bash empaquetado/subir-ppa.sh             arma, firma y sube a ppa:theonex/plaython
#   bash empaquetado/subir-ppa.sh --probar    solo arma el .deb en salida/, sin firmar ni subir
#   bash empaquetado/subir-ppa.sh --fuente    solo arma los paquetes fuente en salida/ppa/, sin firmar ni subir
#
# Se puede cambiar con variables:
#   PPA="ppa:usuario/nombre"        otro PPA
#   SERIES="noble resolute stonking"  las versiones de Ubuntu (24.04, 26.04 y 26.10). Con SERIES=noble, solo esa
#   REV=2                           si vuelves a subir la misma versión: Launchpad no acepta repetir número
#   DEBFULLNAME / DEBEMAIL          nombre y correo de la clave. Se ven en el PPA
#
# Ubuntu 24.04 no tiene PySide6: su paquete lleva dentro lo mismo que el .deb de la web (Launchpad arma sin conexión).
# Desde la 26.04 no lleva nada incluido: todo sale de los repositorios de Ubuntu.
#
# Necesita: sudo apt install devscripts debhelper dput gnupg python3-pip
set -euo pipefail
cd "$(dirname "$0")/.."

modo=${1:-subir}
case $modo in
    subir | --probar | --fuente) ;;
    *) echo "❌ Opción desconocida: $modo"; exit 1 ;;
esac
programas=(dpkg-buildpackage dh git)
[ "$modo" != subir ] || programas+=(dput gpg)
for c in "${programas[@]}"; do
    command -v "$c" > /dev/null && continue
    echo "❌ Falta $c. Instala lo necesario con:"
    echo "   sudo apt install devscripts debhelper dput gnupg python3-pip"
    exit 1
done

PPA=${PPA:-ppa:theonex/plaython}
read -r -a series <<< "${SERIES:-noble resolute stonking}"
incluidas=" noble " # las que llevan dentro PySide6
for serie in "${series[@]}"; do
    [[ $incluidas == *" $serie "* ]] || continue
    python3 -m pip --version > /dev/null 2>&1 && continue
    echo "❌ Falta pip, para bajar lo que va incluido en $serie. Instálalo con:"
    echo "   sudo apt install python3-pip"
    exit 1
done
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' plaython/__init__.py)
grep -q "^## \[$version\] — " CHANGELOG.md || { echo "❌ Falta la entrada de $version en CHANGELOG.md"; exit 1; }
nombre=$(sed -n 's/^Maintainer: \(.*\) <.*/\1/p' debian/control)
correo=$(sed -n 's/^Maintainer: .*<\(.*\)>/\1/p' debian/control)

if [ "$modo" = subir ]; then
    # Las claves de esta PC que sirven para Launchpad: la de los repositorios apt en GitHub, no
    mapfile -t claves < <(gpg --list-secret-keys --with-colons 2> /dev/null \
        | awk -F: '$1 == "uid" && $10 ~ /<.+>/ && $10 !~ /repositorio apt/ { print $10 }' | sort -u)
    if [ -n "${DEBEMAIL:-}" ]; then
        clave=
        for k in "${claves[@]}"; do [[ $k != *"<$DEBEMAIL>"* ]] || clave=$k; done
        [ -n "$clave" ] || { echo "❌ No hay una clave GPG para $DEBEMAIL en esta PC"; exit 1; }
    elif [ ${#claves[@]} -eq 1 ]; then
        clave=${claves[0]}
    elif [ ${#claves[@]} -eq 0 ]; then
        echo "❌ No hay ninguna clave GPG para Launchpad en esta PC (mira empaquetado/LEEME.md)"
        exit 1
    else
        echo "Hay varias claves en esta PC. ¿Con cuál firmo? Tiene que ser la que registraste en Launchpad:"
        for i in "${!claves[@]}"; do echo "  $((i + 1))) ${claves[$i]}"; done
        read -r -p "Número: " n
        [[ $n =~ ^[1-9][0-9]*$ ]] && [ "$n" -le ${#claves[@]} ] || { echo "❌ Ese número no está"; exit 1; }
        clave=${claves[$((n - 1))]}
    fi
    correo=$(sed 's/.*<\(.*\)>.*/\1/' <<< "$clave")
    nombre=${DEBFULLNAME:-$(sed 's/ *[(<].*//' <<< "$clave")}
    echo "⬆ Plaython $version a $PPA para: ${series[*]}"
    echo "  Firmado por $nombre <$correo>. Ese nombre y ese correo quedan a la vista en el PPA."
    read -r -p "¿Seguir? (s/n): " r
    [[ $r =~ ^[sSyY] ]] || exit 0
fi

# En ~/.cache y no en /tmp: en algunos equipos /tmp no deja ejecutar y debian/rules no corre
mkdir -p "${XDG_CACHE_HOME:-$HOME/.cache}"
trabajo=$(mktemp -d "${XDG_CACHE_HOME:-$HOME/.cache}/plaython-ppa.XXXXXX")
trap 'rm -rf -- "$trabajo"' EXIT

# Copia limpia para una versión de Ubuntu
preparar() { # serie, versión del paquete
    local d="$trabajo/$1/plaython"
    mkdir -p "$d"
    git ls-files -co --exclude-standard -z | grep -zv '^\(docs\|tests\|\.github\)/' | tar --null -T - -cf - | tar -xf - -C "$d"
    if [[ $incluidas == *" $1 "* ]]; then
        bash empaquetado/bajar-dependencias.sh "$d/vendor" > "$trabajo/vendor.log" 2>&1 || {
            tail -n 20 "$trabajo/vendor.log"
            echo "❌ No se pudo bajar lo que va incluido"
            exit 1
        }
        # En un solo archivo: dpkg-source deja fuera los .so sueltos. Lo abre debian/rules
        tar -C "$d" --sort=name --owner=0 --group=0 -cf "$d/vendor.tar" vendor
        rm -rf -- "$d/vendor"
    else
        install -m 644 empaquetado/ppa/control "$d/debian/control"
        install -m 755 empaquetado/ppa/rules "$d/debian/rules"
        printf 'README.md\nCREDITOS.md\n' > "$d/debian/docs"
        sed -i '/^Files: vendor\//,$d' "$d/debian/copyright" # lo de vendor/ aquí no va
    fi
    sed -i "s|^Maintainer: .*|Maintainer: $nombre <$correo>|" "$d/debian/control"
    cat > "$d/debian/changelog" << EOF
plaython ($2) $1; urgency=medium

  * Plaython $version: los cambios están en
    https://github.com/george0884/Plaython/blob/main/CHANGELOG.md

 -- $nombre <$correo>  $(LC_ALL=C date -R)
EOF
}

armar() { # carpeta, opciones de dpkg-buildpackage...
    local d=$1
    shift
    (cd "$d" && dpkg-buildpackage "$@" > "$trabajo/armado.log" 2>&1) && return
    tail -n 30 "$trabajo/armado.log"
    echo "❌ No se pudo armar el paquete"
    exit 1
}

if [ "$modo" = --probar ]; then
    preparar "${series[0]}" "$version~local1"
    armar "$trabajo/${series[0]}/plaython" -b -us -uc
    mkdir -p salida
    cp "$trabajo/${series[0]}"/plaython_*.deb salida/
    deb=$(cd "$trabajo/${series[0]}" && ls plaython_*.deb)
    echo "✓ salida/$deb. Para probarlo en Ubuntu ${series[0]}:"
    echo "  sudo apt install ./salida/$deb"
    exit 0
fi

cambios=()
for serie in "${series[@]}"; do
    v="$version~${serie}${REV:-1}"
    echo "📦 $v"
    preparar "$serie" "$v"
    # -S: solo el código fuente, Launchpad arma el .deb. -d: no hace falta tener todo instalado aquí
    if [ "$modo" = --fuente ]; then
        armar "$trabajo/$serie/plaython" -S -d -us -uc
        mkdir -p salida/ppa
        cp "$trabajo/$serie"/plaython_* salida/ppa/
    else
        # A la vista, no al registro: gpg puede pedir la frase de la clave
        (cd "$trabajo/$serie/plaython" && dpkg-buildpackage -S -d -k"$correo")
        cambios+=("$trabajo/$serie/plaython_${v}_source.changes")
    fi
done
if [ "$modo" = --fuente ]; then echo "✓ Paquetes fuente en salida/ppa/"; exit 0; fi
# Se sube recién cuando todas quedaron armadas y firmadas
for c in "${cambios[@]}"; do dput "$PPA" "$c"; done
quien=${PPA#ppa:}
echo "✓ Subido. Launchpad lo arma en unos minutos y te avisa por correo:"
echo "  https://launchpad.net/~${quien%%/*}/+archive/ubuntu/${quien#*/}"
