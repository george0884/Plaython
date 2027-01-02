# Registro de cambios

Las versiones de **Plaython**. Los números siguen [Versionado Semántico](https://semver.org/lang/es/).

## [0.13.0] — 2027-01-02

- **Radio:** emisoras de todo el mundo por internet. Eliges país, provincia y localidad, y filtras por AM, FM, género o
  nombre. Plaython no detecta dónde estás ni se conecta hasta que eliges.
- Si la emisora dice qué está sonando, se ven la canción y el artista, y también la carátula y la letra si las tienes
  encendidas.
- Marca con ♥ tus emisoras para tenerlas juntas en **Mis emisoras**. Si se corta la conexión, vuelve a intentarlo.

## [0.12.1] — 2027-01-02

- Las letras de internet también se encuentran si el archivo no dice el artista: se buscan por el título y la duración,
  o por el nombre del archivo. Si no hay letra o falla la conexión, lo avisa abajo.
- Botón **Donar** en **Ayuda → Acerca de Plaython** y en la web.
- Acerca de y la bienvenida explican la licencia con un texto más claro.

## [0.12.0] — 2027-01-01

- **Letras de canciones** junto a la carátula. Si están sincronizadas siguen la música, y al tocar una línea salta ahí.
  Lee las que trae el archivo o un `.lrc` al lado. Buscarlas en internet viene apagado: **Ver → Buscar letras en
  internet**.
- **Privado:** guarda vídeos y canciones cifrados y con contraseña. No aparecen en la biblioteca, el historial ni el
  panel del escritorio. Si olvidas la contraseña, no se pueden recuperar.
- **Sesión privada:** lo que veas o escuches no queda anotado. En **Archivo → Privado**.
- **Bloqueo para niños** con PIN: el vídeo sigue y Plaython no atiende el teclado ni el ratón. **Vídeo → Bloqueo para
  niños** o `Ctrl+Mayús+L`.
- **Enviar a la tele**, por DLNA o Chromecast, y manejarla desde aquí. Al terminar, sigue en el equipo por donde iba.
- **DVD y Blu-ray**, del disco, una carpeta o una imagen `.iso`. Con mpv 0.42 o posterior se ve el menú del disco; con
  uno anterior, la lista de sus títulos.
- **Volumen parejo entre canciones**, por canción o por disco. Usa el dato del archivo y, si no lo trae, lo mide.
- **Salida de sonido:** elige parlantes, auriculares o HDMI. Si la desconectas usa la del sistema, y vuelve al conectarla.
- **Aspecto de los subtítulos:** letra, tamaño, color, borde y fondo. Y **Subtítulos → Buscar en internet**, con una
  clave gratuita de OpenSubtitles.
- **Carpetas** en la biblioteca, tal como están en el disco.

## [0.11.0] — 2027-01-01

- Cada vídeo sigue donde lo dejaste, aunque hayas visto otros o cerrado el programa. **Anterior** vuelve al principio, y
  se puede apagar en **Vídeo → Seguir cada vídeo donde lo dejaste**.
- Volumen hasta el 200 %, para películas que se oyen bajo. Por encima del 100 % la barra cambia de color y un limitador
  evita la distorsión. Al abrir el programa nunca pasa del 100 %.
- Ratón sobre el vídeo: la rueda cambia el volumen, y arrastrar de lado a lado avanza o retrocede.
- Miniatura de la escena al pasar por la barra de tiempo.
- Ventana flotante, siempre encima mientras haces otra cosa: **Ver → Ventana flotante** o `Ctrl+4`.
- Al tocar un tiempo de la barra de reproducción, cambia por lo que falta. Otro toque lo devuelve.
- En los vídeos sin sonido, la carátula y el título ya no quedan corridos hacia el medio.

## [0.10.0] — 2027-01-01

- **Plaython en inglés.** Se abre en el idioma del sistema: en español si lo es, y si no, en inglés. Se puede elegir en
  **Ver → Idioma**. La web y el README también están en inglés.
- Sumar otro idioma es traducir un archivo, sin programar: [TRANSLATING.md](TRANSLATING.md).
- Los botones propios del sistema, como Cancelar, salen en el mismo idioma que el programa.
- El copyright figura a nombre de Oldtheone en el programa, los paquetes, la web y el README.

## [0.9.0] — 2027-01-01

- Seis temas nuevos: Medianoche (negro puro), Bosque, Atardecer, Ciruela, Sepia y Lavanda. Con Noche, Clásico y Claro,
  son nueve.
- **Ver → Color** cambia el color de los controles de cualquier tema: ocho variantes, o el propio del tema.
- **Ayuda → Acerca de Plaython** enlaza la web, el código y los otros programas de Oldtheone.
- Ventana de bienvenida, una sola vez: licencia, privacidad y qué puede buscar en internet. Hasta pulsar **Empezar**,
  Plaython no busca nada por su cuenta.

## [0.8.1] — 2027-01-01

- Abajo a la derecha se ve la memoria RAM que usa Plaython.
- **Ayuda → Privacidad** explica que Plaython no recoge datos, a qué se conecta y cómo apagarlo.

## [0.8.0] — 2026-12-30

- Botones **EQ**, **Surround**, **Dolby** y **DTS** junto a los controles de reproducción. Se iluminan cuando están
  activados, y Dolby y DTS también cuando la pista que suena los trae.
- Dolby y DTS se ajustan por separado: uno puede ir directo al receptor y el otro decodificarse aquí.
- Las carátulas de internet vienen ahora de MusicBrainz y Cover Art Archive, dos bases libres. Las que se habían bajado
  de Deezer e iTunes se borran, porque sus condiciones no permiten guardarlas, y se vuelven a buscar.
- Créditos y licencias de todo lo que usa Plaython, en `CREDITOS.md` y en **Ayuda → Acerca de Plaython**.
- PPA de Launchpad para Ubuntu 24.04, 26.04 y 26.10.
- La AppImage lleva dentro la licencia de cada biblioteca, y cada versión indica dónde está su código fuente.

## [0.7.0] — 2026-12-30

- Ecualizador nuevo de 31 bandas (también de 15 y de 10), con la curva a la vista: se puede dibujar con el ratón. Tiene
  preamplificador, protección contra distorsión, encendido y apagado para comparar, y ajustes propios con nombre.
- El ecualizador compensa la influencia de cada banda en sus vecinas: lo que marca cada control es lo que suena.
- La AppImage se instala como aplicación: al abrirla lo ofrece, y queda en el menú y en «Abrir con…». Al abrir una
  versión más nueva, ofrece actualizar la instalada. También está en el menú **Ayuda**, igual que quitarla.
- «Abrir con…» aparece en todos los formatos que reproduce: se suman AIFF, APE, WavPack, Musepack, MIDI, AC3, DTS, M4B,
  MKA, TS, 3GP, ASF y RealMedia, y WAV y AVI en los escritorios más nuevos.
- En la AppImage, los enlaces abren bien el navegador del sistema.

## [0.6.0] — 2026-12-30

- Paquetes para instalar: `.deb` con repositorio apt, AppImage y paquete de Arch.
- Con apt, las versiones nuevas llegan con las actualizaciones del sistema. En los demás casos avisa el programa, una
  vez al día; se apaga en **Ayuda → Avisar de versiones nuevas**.

## [0.5.0] — 2026-12-30

- Un clic en la carátula pequeña abre la canción en primer plano, con la visualización debajo.
- El botón de visualización la enciende o apaga y recuerda la última.

## [0.4.0] — 2026-12-30

- Sonido envolvente para auriculares, 5.1 y 7.1, y paso directo de Dolby y DTS al receptor.
- Canales, formato, calidad y bitrate de cada pista bajo el título.
