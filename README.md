# Plaython

Reproductor de música y vídeo de código abierto para Linux. Reúne la
biblioteca de Windows Media Player, los atajos y el aire clásico de Winamp, y
las herramientas de vídeo de VLC.

**[Web del proyecto](https://george0884.github.io/Plaython/)**, con una demostración que suena.

![Biblioteca de álbumes](docs/noche.webp)

![Tema clásico con visualización](docs/clasico.webp)

![Las seis vistas: barras, barras clásicas, espectro, ondas, osciloscopio y carátula](docs/visualizaciones.webp)

![Carátula encontrada en internet](docs/caratula.webp)

## Qué hace

**Biblioteca**
- Canciones, artistas, álbumes con carátula, géneros y vídeos
- Búsqueda que ignora acentos y mayúsculas
- Favoritos, más reproducidas y añadidas recientemente
- Listas de reproducción, con importación y exportación M3U
- Editor de etiquetas, para una o varias pistas a la vez
- Carátulas de internet para las pistas que no traen ninguna (se puede apagar)

**Música**
- MP3, FLAC, OGG, Opus, M4A, WMA, WAV y casi cualquier otro formato
- Reproducción sin pausas entre pistas
- Fundido entre canciones, de 2 a 12 segundos
- Ecualizador de 10 bandas con ajustes predefinidos
- Sonido envolvente: altavoces virtuales con auriculares, o salida 5.1 y 7.1 también para el estéreo
- Detecta y muestra los canales de cada pista: mono, estéreo, 2.1, 5.1, 7.1…
- Formato, calidad, bits, muestreo y bitrate en pequeño bajo el título
- Dolby Digital, Dolby Digital Plus, TrueHD y DTS, decodificados o directos al receptor
- Cinco visualizaciones: barras, barras clásicas (bloques de colores y topes que bajan, como en los 90), espectro, ondas y osciloscopio. Se ven debajo de la carátula; el botón junto al ecualizador las enciende y apaga
- Cola que se reordena arrastrando, aleatorio y repetición
- Radio y otros flujos por URL

**Vídeo**
- MP4, MKV, AVI, WebM, MOV, WMV y más, con aceleración por hardware
- Subtítulos, pistas de audio y capítulos
- Brillo, contraste, zoom, giro, proporción y desentrelazado
- Sincronía de audio y subtítulos, avance por fotogramas y capturas

**Además**
- Velocidad de 0,5× a 2×, repetición de un tramo A-B y apagado automático
- Temas Noche, Clásico y Claro, modo compacto y pantalla completa
- Teclas multimedia y controles del escritorio (MPRIS)
- Recuerda la cola y la posición al cerrar

## Instalación

### Debian, Ubuntu y derivadas

Desde Debian 12 y Ubuntu 24.04 (también Kubuntu, Linux Mint 22, Pop!_OS, KDE neon...), en equipos de 64 bits (x86_64):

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

### Otras distribuciones

En la [última versión publicada](https://github.com/george0884/Plaython/releases/latest):

- **AppImage**, para cualquier distribución reciente (glibc 2.39 o posterior: Fedora 40, openSUSE Tumbleweed...). Dale
  permiso de ejecución (`chmod +x Plaython-*.AppImage`) y ábrela.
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
| `Ctrl+I` | Imagen, subtítulos y sincronía |
| `Ctrl+3` | Modo compacto |
| `Ctrl+F` | Buscar |

## Ecualizador, envolvente y Dolby

Están en el menú **Sonido**. El ecualizador también se abre con el botón que hay junto al volumen.

- **Sonido envolvente → Auriculares** coloca altavoces virtuales alrededor. **Altavoces 5.1** y **7.1** reparten el
  estéreo entre todos los altavoces; lo que ya viene en varios canales suena tal cual.
- **Dolby y DTS → Decodificar en Plaython** vale para cualquier equipo. De Dolby Atmos suenan sus canales normales,
  sin los objetos de altura: no hay decodificador libre que los interprete.
- **Dolby y DTS → Directo al receptor** manda la señal intacta a una barra o un receptor, que es quien puede
  reproducir Atmos completo por HDMI. En ese caso el volumen, el ecualizador y el envolvente se ajustan allí, y no hay
  fundido. La salida HDMI u óptica debe ser la predeterminada del sistema y tener activados esos formatos (en
  PulseAudio y PipeWire, con `pavucontrol`, en **Dispositivos de salida → Avanzado**).

**Ver → Información del archivo** muestra el formato, los canales y lo que sale hacia los altavoces.

## Carátulas de internet

Si una canción no trae carátula, ni dentro del archivo ni como imagen en su carpeta, Plaython la busca por
artista y álbum (o artista y título) en Deezer y, si no aparece, en iTunes. Solo se envían esos datos; no hace
falta cuenta. Cada carátula se baja una vez y queda en `~/.cache/plaython/covers`; borrar esa carpeta las
vuelve a buscar. Se apaga en **Ver → Buscar carátulas en internet**.

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m plaython
.venv/bin/ruff check .
xvfb-run -a .venv/bin/pytest
```

Cómo se arman y publican los paquetes: [empaquetado/LEEME.md](empaquetado/LEEME.md).

La web está en `docs/`, sin dependencias ni compilación. Para verla en local:
`python3 -m http.server -d docs`.

## Licencia

[GPL-3.0](LICENSE) © george0884

Puedes usarlo, estudiarlo, cambiarlo y compartirlo. Si compartes una versión modificada, la licencia te pide conservar
el aviso de autoría, decir que la cambiaste y cuándo, y publicar su código con la misma licencia.

Las tipografías de la web, Unbounded y Onest, usan la SIL Open Font License.
