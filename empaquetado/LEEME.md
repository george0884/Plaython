# Paquetes de Plaython

Cómo se publica Plaython. Quien solo usa el programa no necesita nada de esto.

| Archivo | Para qué |
|---|---|
| `../.github/workflows/publicar-version.yml` | El botón: arma, prueba y publica todo |
| `../debian/` y `armar-deb.sh` | El paquete .deb |
| `armar-repo-debian.sh` | El repositorio apt firmado y la web (`docs/`), para GitHub Pages |
| `armar-appimage.sh` y `appimage.py` | La AppImage |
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

## Más adelante: Launchpad

La carpeta `debian/` ya sirve de base. Launchpad arma sin conexión, así que hay que subir `vendor/` dentro del código
fuente; en Ubuntu 26.04 se puede usar el PySide6 de sus repositorios y no incluir nada.
