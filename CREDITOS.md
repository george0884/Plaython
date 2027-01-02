# Créditos y licencias

Plaython es software libre con licencia **GNU GPL v3** (ver [LICENSE](LICENSE)). Funciona gracias a los proyectos de
esta lista. Cada uno conserva **su propia licencia**; la que vale siempre es la que publica cada proyecto.

**Cómo se usa cada uno:**

- **Incluido**: va dentro de los paquetes que se indican, sin cambios.
- **Sistema**: lo instala tu distribución, desde sus repositorios.

## El programa

| Proyecto | Autor | Licencia | Uso |
|---|---|---|---|
| [mpv / libmpv](https://mpv.io/) | El equipo de mpv, sobre MPlayer y mplayer2 | GPL-2.0-or-later | Reproduce todo. Incluido en la AppImage; en los demás, del sistema |
| [FFmpeg](https://ffmpeg.org/) | El equipo de FFmpeg | GPL-2.0-or-later, como lo compila Ubuntu | Formatos, filtros, ecualizador y visualizaciones. Incluido en la AppImage; en los demás, del sistema |
| [Qt 6](https://www.qt.io/) | The Qt Company y colaboradores | LGPL-3.0 | Ventanas y controles. Incluido en el `.deb` y la AppImage; en Arch, del sistema |
| [PySide6 y Shiboken](https://doc.qt.io/qtforpython-6/) | The Qt Company | LGPL-3.0 | Qt desde Python. Incluido en el `.deb` y la AppImage; en Arch, del sistema |
| [python-mpv](https://github.com/jaseg/python-mpv) | Sebastian Götte (jaseg) | GPL-2.0-or-later o LGPL-2.1-or-later | libmpv desde Python. Incluido en todos |
| [mutagen](https://github.com/quodlibet/mutagen) | Joe Wreschnig, Michael Urman y colaboradores | GPL-2.0-or-later | Lee y guarda las etiquetas. Incluido en el `.deb` y la AppImage; en Arch, del sistema |
| [cryptography](https://github.com/pyca/cryptography) | The Python Cryptographic Authority y colaboradores | Apache-2.0 o BSD-3-Clause | Cifra los archivos privados. Incluido en la AppImage, con OpenSSL (Apache-2.0); en los demás, del sistema |
| [Python](https://www.python.org/) | Python Software Foundation | PSF-2.0 | El lenguaje. Incluido en la AppImage; en los demás, del sistema |

## Solo en la AppImage

La AppImage lleva dentro lo necesario para funcionar en cualquier distribución: unos 200 paquetes de Ubuntu 24.04. Los
más importantes para el sonido y el vídeo:

| Proyecto | Licencia | Uso |
|---|---|---|
| [x264](https://www.videolan.org/developers/x264.html) y [x265](https://www.x265.org/) | GPL-2.0-or-later | Parte de FFmpeg |
| [dav1d](https://code.videolan.org/videolan/dav1d), [libvpx](https://www.webmproject.org/) y [libaom](https://aomedia.googlesource.com/aom/) | BSD | Vídeo AV1, VP8 y VP9 |
| [libass](https://github.com/libass/libass) | ISC | Subtítulos |
| [libplacebo](https://code.videolan.org/videolan/libplacebo) | LGPL-2.1-or-later | Imagen |
| [libbluray](https://www.videolan.org/developers/libbluray.html) | LGPL-2.1-or-later | Blu-ray |
| [libdvdnav y libdvdread](https://www.videolan.org/developers/libdvdnav.html) | GPL-2.0-or-later | DVD |
| [Rubber Band](https://breakfastquay.com/rubberband/) | GPL-2.0-or-later | Velocidad sin cambiar el tono |
| [LAME](https://lame.sourceforge.io/), [Opus](https://opus-codec.org/), [Vorbis](https://xiph.org/vorbis/) y [FLAC](https://xiph.org/flac/) | LGPL y BSD | Sonido |
| [PyInstaller](https://pyinstaller.org/) | GPL-2.0-or-later, con excepción para lo que empaqueta | Arma el programa |
| [type2-runtime](https://github.com/AppImage/type2-runtime) y [appimagetool](https://github.com/AppImage/appimagetool) | MIT | Arranque y armado de la AppImage |

**La lista completa va dentro de la propia AppImage**, con el texto de cada licencia. Para verla:

```bash
./Plaython-*-x86_64.AppImage --appimage-extract 'usr/share/doc/*'
```

Queda en `squashfs-root/usr/share/doc`.

### Código fuente

Cada versión publica, junto a la AppImage, un archivo `.fuentes.txt` con la versión exacta de cada biblioteca y dónde
bajar su código. También va dentro, en `usr/share/doc/plaython/FUENTES.txt`. Lo que lleva el `.deb` es Qt, PySide6,
python-mpv y mutagen, con las versiones de [dependencias.txt](empaquetado/dependencias.txt):

- [Qt](https://download.qt.io/archive/qt/) y [PySide6](https://download.qt.io/official_releases/QtForPython/pyside6/)
- [python-mpv](https://pypi.org/project/mpv/#files) y [mutagen](https://pypi.org/project/mutagen/#files)

## Carátulas de internet

| Servicio | Quién lo hace | Uso |
|---|---|---|
| [MusicBrainz](https://musicbrainz.org/) | MetaBrainz Foundation y su comunidad | Encontrar el álbum. Sus datos principales son de dominio público (CC0) |
| [Cover Art Archive](https://coverartarchive.org/) | MetaBrainz e Internet Archive | Bajar la portada |

Las portadas son de sus autores y sellos. Plaython las baja para mostrarlas en tu equipo; no las reparte.

## Letras y subtítulos de internet

| Servicio | Quién lo hace | Uso |
|---|---|---|
| [LRCLIB](https://lrclib.net/) | tranxuanthang y su comunidad | Letras de canciones. Viene apagado |
| [OpenSubtitles](https://www.opensubtitles.com/) | OpenSubtitles y su comunidad | Subtítulos, solo cuando los buscas y con tu propia clave |

Las letras y los subtítulos son de sus autores. Plaython los baja para mostrarlos en tu equipo; no los reparte.

## Radio

| Servicio | Quién lo hace | Uso |
|---|---|---|
| [Radio Browser](https://www.radio-browser.info/) | Radio Browser y su comunidad | Directorio de emisoras, libre y gratuito. Solo cuando eliges un país |

Cada emisora transmite por su cuenta y es responsable de lo que emite. Plaython solo se conecta a ella, no la retransmite.

## La web

| Proyecto | Autor | Licencia |
|---|---|---|
| [Unbounded](https://github.com/googlefonts/unbounded) | The Unbounded Project Authors | [SIL OFL 1.1](docs/fonts/LICENSE-unbounded.txt) |
| [Onest](https://github.com/googlefonts/onest) | The Onest Project Authors | [SIL OFL 1.1](docs/fonts/LICENSE-onest.txt) |

Los iconos, el logotipo y las carátulas de ejemplo son propios de Plaython.

«Leyenda», el tema orquestal de la demostración, es una composición original de Plaython (partitura en
`empaquetado/leyenda.mid`). Está tocada con los instrumentos de
[MuseScore General](https://packages.ubuntu.com/noble/musescore-general-soundfont) (MIT, con partes CC0 y de dominio
público): © S. Christian Collins, Michael Cowgill y Frank Wen, entre otros.

## Marcas

Este proyecto **no está afiliado ni respaldado** por Dolby, DTS, Microsoft, Winamp, VideoLAN, Qt, mpv, MetaBrainz, LRCLIB, OpenSubtitles, Radio Browser, Google
ni ningún otro proyecto o empresa que se menciona. Dolby, Dolby Digital, Dolby TrueHD y Dolby Atmos son marcas de Dolby
Laboratories; DTS y DTS-HD, de DTS, Inc. Esos y los demás nombres son de sus dueños y se usan solo para indicar
compatibilidad o de dónde viene una idea. Chromecast es marca de Google LLC; DVD y Blu-ray, de sus dueños. Plaython no es un producto certificado por Dolby ni por DTS.

¿Falta un crédito o hay una licencia mal indicada? Abre un
[aviso](https://github.com/george0884/Plaython/issues) y se corrige.
