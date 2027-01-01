# Paquetes de Plaython

Cómo se publica Plaython. Quien solo usa el programa no necesita nada de esto.

| Archivo | Para qué |
|---|---|
| `../.github/workflows/publicar-version.yml` | El botón: arma, prueba y publica todo |
| `../debian/` y `armar-deb.sh` | El paquete .deb |
| `armar-repo-debian.sh` | El repositorio apt firmado y la web (`docs/`), para GitHub Pages |
| `armar-appimage.sh` y `appimage.py` | La AppImage |
| `licencias.sh` y `licencias/` | Las licencias que van dentro y la lista del código fuente (`.fuentes.txt`) |
| `subir-ppa.sh` y `ppa/` | El paquete para el PPA de Launchpad, y cómo se sube |
| `arch/PKGBUILD` | El molde del paquete de Arch |
| `dependencias.txt` y `bajar-dependencias.sh` | Lo que va incluido (Qt para Python), con versión y suma fijas |
| `probar.sh` | Abre un Plaython instalado y comprueba que arranca |
| `../Makefile` | `make install`: copia cada cosa a su lugar |

## Preparar GitHub (una sola vez)

1. **El repositorio, público**: *Settings → General → Danger Zone → Change visibility*.
2. **Crear la clave que firma el repositorio apt**, en tu PC:

   ```bash
   gpg --batch --passphrase '' --quick-gen-key "Plaython (repositorio apt) <george0884@users.noreply.github.com>" ed25519 sign never
   ```

   ```bash
   gpg --armor --export-secret-keys "Plaython (repositorio apt)" | base64 -w0 > clave-plaython.txt
   ```

   Guarda una copia en un lugar seguro: si se pierde, hay que hacer otra y cada usuario tiene que bajar la clave
   pública nueva.
3. **Darle la clave a GitHub**: *Settings → Secrets and variables → Actions → New repository secret*, nombre
   `APT_GPG_KEY` y como valor todo el contenido de `clave-plaython.txt`. Después borra ese archivo:
   `shred -u clave-plaython.txt`.
4. **Activar Pages**: *Settings → Pages → Build and deployment → Source: GitHub Actions*.

## Cerrar una versión

1. Un PR que pone la versión nueva en `plaython/__init__.py` y su entrada en [CHANGELOG.md](../CHANGELOG.md):
   `## [X.Y.Z] — AAAA-MM-DD`. En el PR ya se arman y prueban los paquetes, sin publicar nada.
2. Después del merge: *Actions → Publicar versión → Run workflow*. Crea la etiqueta y el Release con los paquetes, y
   publica la web y el repositorio apt. Si algo falla antes de terminar, no se publica.

La web solo se actualiza al publicar. Si el Release de esa versión ya existe no se toca, así que repetirlo sirve para
volver a publicar la web.

## Armarlos en tu PC

```bash
bash empaquetado/armar-deb.sh         # salida/plaython_X.Y.Z_amd64.deb
bash empaquetado/armar-appimage.sh    # salida/Plaython-X.Y.Z-x86_64.AppImage (en Ubuntu 24.04)
```

## Launchpad (PPA para Ubuntu 24.04, 26.04 y 26.10)

Desde Ubuntu 26.04, PySide6, python-mpv y mutagen están en los repositorios, así que el paquete no lleva nada incluido.
Ubuntu 24.04 no tiene PySide6: el suyo lleva dentro lo mismo que el `.deb` de la web, solo para x86_64. Ubuntu 22.04 no
entra, porque no tiene libmpv 2. Para Debian está el repositorio apt de la web.

**Una sola vez.** La cuenta, la clave GPG y su registro son los mismos de Linux Ultimate Tools. Solo falta crear el PPA:
en [tu perfil de Launchpad](https://launchpad.net/~theonex) → *Create a new PPA*, con `plaython` como *URL* y `Plaython`
como nombre visible. La descripción, en inglés y español, está en [ppa/descripcion.txt](ppa/descripcion.txt).

**En cada versión**, después de publicarla en GitHub y desde tu PC, con `main` al día:

```bash
bash empaquetado/subir-ppa.sh --probar    # opcional: arma el .deb para probarlo antes
bash empaquetado/subir-ppa.sh             # firma y sube
```

Launchpad arma los paquetes en unos minutos y avisa por correo. Si una subida falla, se repite con `REV=2`; para una
sola versión de Ubuntu, `SERIES=noble`. Tu nombre y el correo de la clave quedan a la vista en el PPA.

Quien lo instala:

```bash
sudo add-apt-repository ppa:theonex/plaython
sudo apt install plaython
```

Si alguien tiene también el repositorio de la web, manda el de la web: su número es mayor (`0.8.0` frente a
`0.8.0~resolute1`).

## Traducciones con Weblate

[Weblate](https://hosted.weblate.org/) es una web donde cualquiera traduce sin tocar archivos. Tiene un plan gratuito para
proyectos libres y públicos: se configura durante la prueba de 14 días y ahí mismo se pide la aprobación. Los datos:

| Campo | Valor |
|---|---|
| Repositorio | `https://github.com/george0884/Plaython` |
| Rama | `main` (los cambios, como *pull request*) |
| Archivos | `plaython/idiomas/*.po` |
| Formato | gettext PO (bilingüe) |
| Plantilla para idiomas nuevos | `plaython/idiomas/plaython.pot` |
| Idioma de origen | Español |
| Licencia de las traducciones | GPL-3.0-only |

Después, en los ajustes del componente, conviene que Weblate mande los cambios como *pull request* y en una sola tanda.
Cuando cambian los textos del programa, `bash idiomas.sh` pone al día la plantilla y todos los idiomas.
