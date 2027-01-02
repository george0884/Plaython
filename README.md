<div align="center">

<img src="docs/icon.svg" alt="" width="96">

# Plaython

**Toda tu música. Todos tus vídeos. Un solo reproductor, libre y para Linux.**

[![Versión](https://img.shields.io/github/v/release/george0884/Plaython?label=versi%C3%B3n&color=3fa3ff)](https://github.com/george0884/Plaython/releases/latest)
[![Licencia GPL-3.0](https://img.shields.io/badge/licencia-GPL--3.0-3fa3ff)](LICENSE)

[English](README.en.md) ·
[Web con demostración](https://george0884.github.io/Plaython/) ·
[Instalar](#instalación) ·
[Descargas](https://github.com/george0884/Plaython/releases/latest) ·
[Cambios](CHANGELOG.md)

![Biblioteca de álbumes](docs/noche.webp)

</div>

La biblioteca de Windows Media Player, los atajos y el aire clásico de Winamp, y las herramientas de vídeo de VLC, en
un solo programa.

## Instalación

| Sistema | Cómo | Versiones nuevas |
| --- | --- | --- |
| Debian 12+, Ubuntu 24.04+ y derivadas | [Repositorio apt](#debian-ubuntu-y-derivadas) | Con las actualizaciones del sistema |
| Ubuntu 24.04, 26.04, 26.10 y derivadas | [PPA de Launchpad](#ubuntu-ppa) | Con las actualizaciones del sistema |
| Fedora, openSUSE y otras | [AppImage](#otras-distribuciones) | Avisa el programa |
| Arch y derivadas | [Paquete `.pkg.tar.zst`](#otras-distribuciones) | Avisa el programa |
| Cualquiera de ellas | [Desde el código](#desde-el-código) | Con `git pull` |

### Debian, Ubuntu y derivadas

Desde Debian 12 y Ubuntu 24.04 (también Kubuntu, Linux Mint 22, Pop!_OS, KDE neon...), en equipos de 64 bits:

```bash
sudo apt update && sudo apt install -y curl
sudo install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://george0884.github.io/Plaython/plaython.gpg | sudo tee /etc/apt/keyrings/plaython.gpg > /dev/null
curl -fsSL https://george0884.github.io/Plaython/plaython.sources | sudo tee /etc/apt/sources.list.d/plaython.sources > /dev/null
sudo apt update && sudo apt install plaython
```

Las versiones nuevas llegan solas con las actualizaciones del sistema (Discover, Actualización de software o `apt`).
Si antes lo instalaste con `./install.sh`, quita esa copia con `./install.sh --uninstall`: tendría prioridad sobre esta.
La biblioteca y los ajustes se conservan.

### Ubuntu: PPA

Otra forma, más corta, para Ubuntu 24.04, 26.04, 26.10 y sus derivadas, con el
[PPA de Launchpad](https://launchpad.net/~theonex/+archive/ubuntu/plaython):

```bash
sudo add-apt-repository ppa:theonex/plaython
sudo apt install plaython
```

Elige una de las dos. En Debian, el repositorio de arriba.

### Otras distribuciones

En la [última versión publicada](https://github.com/george0884/Plaython/releases/latest):

- **AppImage**, para cualquier distribución reciente (glibc 2.39 o posterior: Fedora 40, openSUSE Tumbleweed...). Dale
  permiso de ejecución (`chmod +x Plaython-*.AppImage`) y ábrela. La primera vez ofrece instalarse como aplicación:
  queda en el menú y en «Abrir con…», sin contraseña. También está en **Ayuda → Instalar como aplicación**.
- **Arch** y derivadas: baja el `.pkg.tar.zst` e instálalo con `sudo pacman -U plaython-*.pkg.tar.zst`.

En estas, el programa avisa cuando hay una versión nueva; se apaga en **Ayuda → Avisar de versiones nuevas**. Para
saberlo pregunta a GitHub una vez al día, sin enviar ningún dato tuyo.

### Desde el código

Para Debian 12, Ubuntu 24.04, Arch, Fedora, sus derivados y versiones
posteriores:

```bash
git clone https://github.com/george0884/Plaython
cd Plaython
./install.sh
```

Para actualizar, `git pull` y `./install.sh`. Para desinstalar,
`./install.sh --uninstall`, que conserva la biblioteca y los ajustes.

En Fedora, algunos formatos necesitan los códecs de RPM Fusion.

## Qué hace

**Biblioteca.** Canciones, artistas, álbumes, géneros y vídeos, con una búsqueda que ignora acentos y mayúsculas.
También por carpetas, como están en el disco. Favoritos, más reproducidas, listas M3U y un editor de etiquetas para una pista o para cien. Si falta la carátula, la
busca en internet.

**Música.** MP3, FLAC, OGG, Opus, M4A, WMA, WAV y casi cualquier otro formato, además de radios de todo el mundo. Sin pausas
entre pistas, o con fundido de 2 a 12 segundos. La cola se ordena arrastrando. Las letras sincronizadas siguen la canción,
y el volumen puede quedar parejo entre una y otra.

**Sonido.** Ecualizador de 31 bandas con curva y ajustes propios, envolvente para auriculares, 5.1 y 7.1, y Dolby y DTS
decodificados o directos al receptor. Bajo el título se ven el formato, la calidad, el bitrate y los canales de cada pista.

**Vídeo.** MP4, MKV, AVI, WebM, MOV, WMV y más, con aceleración por hardware. Subtítulos, pistas de audio, capítulos,
ajustes de imagen, avance por fotogramas y capturas. Cada vídeo sigue donde lo dejaste, la barra de tiempo muestra una
miniatura de la escena, y la ventana flotante se queda encima mientras haces otra cosa. El volumen llega al 200 %.

También abre DVD y Blu-ray, cambia la letra, el color y el borde de los subtítulos o los busca en internet, y envía lo
que ves a la tele por DLNA o Chromecast.

**En privado.** Guarda archivos cifrados y con contraseña, abre una sesión que no anota nada, o pon un PIN para que los
niños miren un vídeo sin tocar el resto.

**A tu manera.** Nueve temas, claros y oscuros, que se combinan con ocho colores (**Ver → Tema** y **Ver → Color**).
Cinco visualizaciones, modo compacto y pantalla completa. Velocidad de 0,5× a 2×, repetición de un tramo A-B, apagado
automático y teclas multimedia. Al abrirlo, sigues donde lo dejaste.

**En tu idioma.** Español e inglés, en **Ver → Idioma**. Para sumar otro no hace falta programar:
[cómo se traduce](TRANSLATING.md) (en inglés).

![Carátula de una canción con su letra sincronizada al lado](docs/letras.webp)

| Atardecer | Sepia |
| --- | --- |
| ![Tema Atardecer](docs/atardecer.webp) | ![Tema Sepia](docs/sepia.webp) |

| Tema clásico | Carátula encontrada en internet |
| --- | --- |
| ![Tema clásico con visualización](docs/clasico.webp) | ![Carátula encontrada en internet](docs/caratula.webp) |

| Miniatura en la barra de tiempo | Ventana flotante |
| --- | --- |
| ![Vídeo con la miniatura de otra escena](docs/video.webp) | ![Ventana flotante encima de un documento](docs/flotante.webp) |

![Ecualizador de 31 bandas con su curva](docs/ecualizador.webp)

![Las seis vistas: barras, barras clásicas, espectro, ondas, osciloscopio y carátula](docs/visualizaciones.webp)

## Uso

Ábrelo desde el menú de aplicaciones o desde la terminal:

```bash
plaython                          # recupera la última sesión
plaython cancion.mp3 ~/Vídeos     # archivos, carpetas, listas M3U o URL
```

| Tecla | Acción |
| --- | --- |
| `Z` `X` `C` `V` `B` | Anterior, reproducir, pausa, detener y siguiente |
| `Espacio` | Reproducir o pausar |
| `Mayús` + `←` `→` | Saltar 10 segundos |
| `Ctrl` + `↑` `↓` | Volumen |
| `F` o `F11` | Pantalla completa |
| `,` `.` | Fotograma anterior y siguiente |
| `Ctrl+R` | Marcar y repetir un tramo A-B |
| `Ctrl+E` | Ecualizador |
| `Ctrl+K` | Siguiente visualización (barras, barras clásicas, espectro, ondas u osciloscopio) |
| `Ctrl+2` | La canción en primer plano; también con un clic en la carátula pequeña |
| `Ctrl+5` | Mostrar u ocultar la letra de la canción |
| `Ctrl+I` | Imagen y sincronía |
| `Ctrl+T` | Enviar a la tele |
| `Ctrl+Mayús+L` | Bloqueo para niños |
| `Ctrl+3` | Modo compacto |
| `Ctrl+4` | Ventana flotante |
| Rueda sobre el vídeo | Volumen |
| Arrastrar sobre el vídeo | Avanzar o retroceder |
| `Ctrl+F` | Buscar |

Para abrir una canción o un vídeo desde el gestor de archivos: clic derecho → **Abrir con… → Plaython**. Si quieres
que sea siempre el que los abra, marca ahí mismo la casilla de recordar la elección.

## Ecualizador, envolvente y Dolby

Tienen botones junto al volumen: **EQ** abre el ecualizador, y **Surround**, **Dolby** y **DTS**, sus opciones. Se
iluminan cuando están activados; Dolby y DTS se rellenan de color cuando la pista que suena los trae. También están en el
menú **Sonido**.

- **Ecualizador**: 31 bandas de tercio de octava, o 15 y 10 si prefieres algo más simple. Mueve los controles o arrastra
  sobre la curva para dibujarla; con doble clic, una banda vuelve a cero. **Guardar…** conserva tu curva con un nombre y
  **Evitar distorsión** baja el volumen justo lo que la curva sube.
- **Sonido envolvente → Auriculares** coloca altavoces virtuales alrededor. **Altavoces 5.1** y **7.1** reparten el
  estéreo entre todos los altavoces; lo que ya viene en varios canales suena tal cual.
- **Dolby** y **DTS → Decodificar en Plaython** vale para cualquier equipo. De Dolby Atmos suenan sus canales normales,
  sin los objetos de altura: no hay decodificador libre que los interprete.
- **Dolby** y **DTS → Directo al receptor** manda la señal intacta a una barra o un receptor, que es quien puede
  reproducir Atmos completo por HDMI. En ese caso el volumen, el ecualizador y el envolvente se ajustan allí, y no hay
  fundido. La salida HDMI u óptica debe ser la predeterminada del sistema y tener activados esos formatos (en
  PulseAudio y PipeWire, con `pavucontrol`, en **Dispositivos de salida → Avanzado**).

**Ver → Información del archivo** muestra el formato, los canales y lo que sale hacia los altavoces.

## Carátulas de internet

Si una canción no trae carátula, ni dentro del archivo ni como imagen en su carpeta, Plaython la busca por
artista y álbum (o artista y título) en [MusicBrainz](https://musicbrainz.org/) y baja la portada de
[Cover Art Archive](https://coverartarchive.org/), dos bases libres hechas por la comunidad. Solo se envían esos datos;
no hace falta cuenta. Cada carátula se baja una vez y queda en `~/.cache/plaython/caratulas`; borrar esa carpeta las
vuelve a buscar. Se apaga en **Ver → Buscar carátulas en internet**.

## Discos, tele, letras y subtítulos

- **DVD y Blu-ray:** **Archivo → Abrir disco**. El menú del disco se ve con mpv 0.42 o posterior; con uno anterior,
  eliges el título de una lista. Los discos comerciales suelen estar protegidos: para leerlos hacen falta `libdvdcss` o
  las claves de Blu-ray, que Plaython no incluye y dependen de tu sistema y de las leyes de tu país.
- **Enviar a la tele:** **Reproducción → Enviar a la tele**. La tele y el equipo tienen que estar en la misma red, y el
  cortafuegos debe dejar entrar la conexión. El archivo se envía tal cual: si la tele no conoce el formato, no lo abre.
- **Letras:** primero usa la del archivo o un `.lrc` o `.txt` con el mismo nombre. Con **Ver → Buscar letras en internet**
  encendido, las que falten vienen de [LRCLIB](https://lrclib.net/). Si el archivo no dice el artista, busca por el título
  y la duración.
- **Subtítulos de internet:** vienen de [OpenSubtitles](https://www.opensubtitles.com/es/consumers), que pide una clave de
  API gratuita. La creas una vez en tu cuenta y la pegas en la ventana de búsqueda.

## Radio

En **Radio**, en el panel de la izquierda, eliges el país y aparecen sus emisoras, de más a menos escuchadas. Después
puedes acotar por provincia, localidad, AM o FM, género o nombre, y marcar con ♥ las tuyas.

- Suenan por internet: no hace falta antena ni receptor.
- La lista viene de [Radio Browser](https://www.radio-browser.info/), un directorio que completa su comunidad. Muchas
  emisoras no dicen su provincia: búscalas por el nombre o con **Sin provincia indicada**. La frecuencia se saca del
  nombre de la emisora, así que puede faltar.
- La canción que suena se ve solo si la emisora la anuncia.
- Una emisora que no esté en la lista se abre con **Archivo → Abrir URL**.

## Archivos privados

**Archivo → Privado → Guardar archivos en privado** cifra cada archivo con AES-256, comprueba la copia y borra el original.
Se ven solo en Plaython y con la contraseña, sin pasar sin cifrar por el disco.

- **Si olvidas la contraseña no hay forma de recuperarlos**, tampoco pidiéndola aquí. Guarda una copia de lo importante.
- Borrar un archivo no siempre elimina su contenido del disco, sobre todo en un SSD. Si eso te preocupa, cifra también el
  disco entero.
- Están en `~/.local/share/plaython/privado`. Para cambiar de equipo, copia esa carpeta completa.

El bloqueo para niños evita toques en Plaython, pero no que cambien a otro programa.

## Privacidad

Plaython no recoge datos: no tiene métricas, publicidad, cuentas ni rastreadores. Tu biblioteca, tus listas y tus
ajustes se quedan en tu equipo.

Por su cuenta, solo se conecta a internet para esto, y todo se puede apagar:

- **Buscar carátulas que faltan:** envía el artista y el álbum (o el título) a MusicBrainz, y baja la imagen de Cover
  Art Archive. Se apaga en **Ver → Buscar carátulas en internet**.
- **Buscar letras:** viene apagado. Envía el artista, el título, el álbum y la duración a LRCLIB.
- **Radio:** cuando eliges un país, pide su lista de emisoras a Radio Browser, y al escuchar una se conecta a ella.
  Plaython no detecta dónde estás. Si la emisora dice qué canción suena, su carátula y su letra se buscan igual que las
  de tus archivos.
- **Avisar de versiones nuevas:** pregunta a GitHub, una vez al día, cuál es la última. Se apaga en **Ayuda → Avisar de
  versiones nuevas**. Con apt no lo hace, porque ya avisa el sistema.

Al buscar subtítulos, envía el título y una huella del vídeo a OpenSubtitles, con tu clave. La clave y el usuario quedan
en los ajustes de tu equipo; la contraseña no se guarda. Al enviar a la tele, el archivo va directo a ella por tu red.
En una sesión privada no busca carátulas ni letras, y de los archivos privados nunca envía nada.

Como en cualquier conexión, esos servicios ven tu dirección IP y la versión de Plaython. Si abres una dirección de
internet para reproducirla, Plaython se conecta a ella.

Para saber cuánto se usa, el autor solo mira los contadores públicos de descargas de GitHub y Launchpad.

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m plaython
.venv/bin/ruff check .
xvfb-run -a .venv/bin/pytest
```

Los textos del programa van dentro de `tr("…")`. Si cambias alguno, `bash idiomas.sh` (paquete `gettext`) pone al día las
traducciones, y una prueba avisa de lo que falte en inglés.

Cómo se arman y publican los paquetes: [empaquetado/LEEME.md](empaquetado/LEEME.md).

La web está en `docs/`, sin dependencias ni compilación. Para verla en local:
`python3 -m http.server -d docs`.
La simulación de la ventana usa los menús, textos, iconos y temas del programa: si cambian, `xvfb-run -a python3
empaquetado/demo-web.py` los pone al día.

## Errores e ideas

Abre un [aviso en GitHub](https://github.com/george0884/Plaython/issues) o escribe por
[Telegram](https://t.me/The_One_Ultimate_X). Ayuda decir qué distribución usas y qué muestra `plaython --version`.

## Donar

Plaython es gratis y sin publicidad. Si te gusta, puedes [ayudar a que siga creciendo](https://george0884.github.io/Plaython/#donar).

## Licencia

[GPL-3.0](LICENSE) © 2026 Oldtheone

Puedes usarlo, estudiarlo, cambiarlo y compartirlo. Si compartes una versión modificada, la licencia te pide conservar
el aviso de autoría, decir que la cambiaste y cuándo, y publicar su código con la misma licencia.

Los proyectos que usa, sus autores, sus licencias y dónde está su código: [CREDITOS.md](CREDITOS.md). Dolby, DTS y los
demás nombres son marcas de sus propietarios, sin relación con Plaython.

Hecho en Argentina por [Oldtheone](https://george0884.github.io/).
