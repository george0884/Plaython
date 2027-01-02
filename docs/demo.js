"use strict";

// Simulación de Plaython en la web: la ventana del programa, con sus menús, textos, iconos y temas de verdad
// (demo-datos.js). Suena con el motor de app.js; la biblioteca y los vídeos son de ejemplo.
{
  const root = document.getElementById("demo-app");
  const T = (text, values = {}) => ((ENGLISH && DEMO.en[text]) || text).replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);
  const own = (spanish, english) => (ENGLISH ? english : spanish); // textos que son solo de la simulación
  const decimal = (number) => (ENGLISH ? String(number) : String(number).replace(".", ","));
  const plain = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const time = (seconds) => {
    const whole = Math.max(0, Math.floor(seconds));
    const hours = Math.floor(whole / 3600);
    const rest = [Math.floor(whole / 60) % 60, whole % 60];
    return hours ? `${hours}:${rest.map((n) => String(n).padStart(2, "0")).join(":")}` : `${rest[0]}:${String(rest[1]).padStart(2, "0")}`;
  };

  /** Un elemento, con sus atributos, sus eventos (on…) y su contenido. */
  function el(tag, attributes = {}, ...children) {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes)) {
      if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
      else if (value === true) node.setAttribute(name, "");
      else if (value !== false && value != null) node.setAttribute(name, value);
    }
    node.append(...children.flat().filter((child) => child != null && child !== false));
    return node;
  }
  const icon = (name) => {
    const span = el("span", { class: "ico", "aria-hidden": "true" });
    span.innerHTML = `<svg viewBox="0 0 24 24">${DEMO.icons[name].replaceAll('"C"', '"currentColor"')}</svg>`;
    return span;
  };
  const tool = (name, tip, onclick, extra = {}) => el("button", { type: "button", class: "tool", title: tip, "aria-label": tip, onclick, ...extra }, icon(name));
  const slider = (attributes) => {
    const range = el("input", { type: "range", ...attributes });
    fill(range);
    range.addEventListener("input", () => fill(range));
    return range;
  };

  // ---------- Biblioteca de ejemplo: cada canción suena, generada nota a nota ----------

  const CHORDS = [
    [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 67]],
    [[50, 57, 60, 65], [58, 62, 65, 69], [53, 57, 60, 67], [48, 52, 55, 62]],
    [[52, 55, 59, 62], [48, 52, 55, 59], [55, 59, 62, 66], [50, 54, 57, 62]],
    [[48, 52, 55, 59], [57, 60, 64, 67], [50, 53, 57, 60], [55, 59, 62, 65]],
  ];
  const LEADS = [[0, 2, 3, 1, 2, 3, 1, 2], [3, 1, 0, 1, 2, 1, 0, 2], [0, 1, 2, 3, 2, 1, 3, 2], [2, 3, 0, 2, 1, 3, 2, 0]];
  const KICKS = [[0, 4, 8, 12], [0, 6, 10], [0, 8], [0, 3, 8, 11]];
  const ALBUMS = [
    ["Los Faroles", "The Lanterns", "Calle Vieja", "Old Street", "Rock", "Rock", 2019, 132, "square", ["Esquina", "Corner"], ["Última parada", "Last Stop"], ["Regreso", "Homecoming"]],
    ["Luna Sur", "South Moon", "Horizonte", "Horizon", "Pop", "Pop", 2021, 112, "triangle", ["Ventana abierta", "Open Window"], ["Verano largo", "Long Summer"], ["Postal", "Postcard"]],
    ["Marea Alta", "High Tide", "Costa Norte", "North Coast", "Indie", "Indie", 2017, 98, "sine", ["Espuma", "Foam"], ["Faro", "Lighthouse"], ["Sal", "Salt"]],
    ["Río Claro", "Clear River", "Piedra y Agua", "Stone and Water", "Folk", "Folk", 2015, 90, "triangle", ["Puente", "Bridge"], ["Molino", "Mill"], ["Orilla", "Riverside"]],
    ["Trío Ámbar", "Amber Trio", "Madrugada", "Small Hours", "Jazz", "Jazz", 2023, 84, "sine", ["Café tarde", "Late Coffee"], ["Lluvia fina", "Light Rain"], ["Dos pasos", "Two Steps"]],
  ];
  const library = [];
  const add = (track) => library.push(Object.assign(track, { id: library.length, plays: track.plays ?? (library.length * 7) % 19, favorite: track.favorite ?? false, kind: track.kind ?? "audio" }));
  const MINE = [[own("Orquesta", "Orchestral"), "MP3 · 44,1 kHz · 128 kb/s"], [T("Electrónica"), "MP3 · 44,1 kHz · 160 kb/s"], [T("Electrónica"), "FLAC"], [T("Electrónica"), "FLAC"]];
  Sonido.tracks.forEach((track, i) => add(Object.assign(track, { artist: "Oldtheone", album: track.title, genre: MINE[i][0], year: 2027, plays: 24 - i * 3, favorite: i < 2, quality: MINE[i][1] })));
  ALBUMS.forEach((data, a) => data.slice(9).forEach((names, n) => {
    const shift = [0, 3, -2][n];
    add({
      title: own(...names), artist: own(data[0], data[1]), album: own(data[2], data[3]), genre: own(data[4], data[5]), year: data[6],
      length: 96 + ((a * 37 + n * 53) % 110), bpm: data[7] + n * 4, wave: data[8], quality: "FLAC",
      chords: CHORDS[(a + n) % 4].map((chord) => chord.map((note) => note + shift)), lead: LEADS[(a + n * 2) % 4], kick: KICKS[(a + n) % 4],
      favorite: a === 1 && n === 1,
    });
  }));
  const backdrop = { soft: true, bpm: 72, chords: CHORDS[0], lead: LEADS[2], wave: "sine", kick: [] };
  add({ ...backdrop, kind: "video", title: own("Viaje a la montaña", "Journey to the mountains"), length: 6480, sound: "Dolby Digital 5.1", codec: "dolby", quality: "48 kHz · 448 kb/s", file_type: "mkv", year: 2026, sky: (t) => t });
  add({ ...backdrop, chords: CHORDS[3], kind: "video", title: own("Amanecer en el valle", "Sunrise in the valley"), length: 2700, sound: "DTS 5.1", codec: "dts", quality: "48 kHz · 1509 kb/s", file_type: "mkv", year: 2025, sky: (t) => 1 - t });
  for (const track of library) {
    track.sound ??= T("Estéreo");
    if (track.quality === "FLAC") track.quality = `FLAC · ${T("Sin pérdida")} · 16 bits · 44,1 kHz · ${610 + ((track.id * 41) % 190)} kb/s`;
    track.quality = ENGLISH ? track.quality.replaceAll(",", ".") : track.quality;
    if (track.kind === "video") {
      track.artist = track.album = track.genre = "";
      track.position = 0;
      track.saved = () => (state.resume ? track.position : 0);
    }
  }
  const audio = library.filter((track) => track.kind === "audio");
  const name = (track) => Sonido.named(track.title);
  const label = (track) => (track.artist ? `${track.artist} – ${name(track)}` : name(track));
  const cover = (track, tag = "span") => el(tag, { class: "cov", style: `background:${Sonido.coverOf(Sonido.named(track.album || track.title))}` }, el("b", {}, Sonido.named(track.album || track.title)[0]));

  const playlists = [
    { name: own("Fiesta", "Party"), tracks: audio.slice(1, 9) },
    { name: own("Para el coche", "Road Trip"), tracks: audio.slice(8, 15) },
  ];

  // ---------- Estado ----------

  const state = {
    view: ["songs", null], query: "", sort: null, selected: null, now: false,
    queue: [...Sonido.tracks], shuffle: false, repeat: "off", random: -1,
    visual: "", lastVisual: "Barras", bigVisual: false, theme: "", accent: "", surround: "No",
    dolby: "Decodificar en Plaython", dts: "Decodificar en Plaython",
    remaining: "", resume: true, mode: "normal", showQueue: true, online: true, lyrics: true, onlineLyrics: false, private: false, leveling: "No", loop: null, sleep: "No", sleepTimer: 0,
    audioTrack: 0, subtitle: 0, aspect: "Automática", turn: "Normal", deinterlace: false, adjust: {}, presets: {}, folders: [own("~/Música", "~/Music"), own("~/Vídeos", "~/Videos")],
  };
  const now = () => Sonido.state();
  const isVideo = () => now().active && now().track.kind === "video";
  const videoVisible = () => state.now && isVideo();

  function following() {
    const { index } = now();
    if (state.sleep === "Al acabar la pista") return -1;
    if (state.repeat === "one") return index;
    if (state.shuffle && state.queue.length > 1) {
      if (state.random < 0 || state.random >= state.queue.length || state.random === index) state.random = (index + 1 + Math.floor(Math.random() * (state.queue.length - 1))) % state.queue.length;
      return state.random;
    }
    if (index + 1 < state.queue.length) return index + 1;
    return state.repeat === "all" ? 0 : -1;
  }
  const syncQueue = (index) => Sonido.setQueue(state.queue, index, following);

  function jump(index) {
    const track = state.queue[index];
    if (!track) return;
    keepPosition();
    const from = track.saved?.() ?? 0;
    syncQueue(index);
    if (track.kind === "video") showNow();
    Sonido.play(index, from);
    if (from) setTimeout(() => notice(T("Sigue en {time}. Con «Anterior» vuelve al principio.", { time: time(from) }), 5000), 100);
  }
  function playTracks(tracks, index = 0) {
    keepPosition();
    state.queue = [...tracks];
    jump(index);
    drawQueue();
  }
  function enqueue(tracks, next) {
    const { index, active } = now();
    if (next && active) state.queue.splice(index + 1, 0, ...tracks);
    else state.queue.push(...tracks);
    syncQueue(Math.min(index, state.queue.length - 1));
    drawQueue();
  }
  function keepPosition() {
    const { track, active } = now();
    if (!active || track.kind !== "video" || !state.resume) return;
    const at = Sonido.position();
    track.position = at > 10 && at < track.length - 10 ? at : 0;
  }
  const toggle = () => {
    const { playing, loading, active, index } = now();
    if (playing || loading) Sonido.pause();
    else if (active) Sonido.play();
    else jump(Math.min(index, state.queue.length - 1));
  };
  const stop = () => { keepPosition(); Sonido.stop(); };
  const next = () => {
    const { index } = now();
    const target = state.repeat === "one" || state.sleep === "Al acabar la pista" ? (index + 1) % state.queue.length : following();
    if (target < 0) stop();
    else jump(target);
  };
  const previous = () => {
    const { index, active } = now();
    if (active && Sonido.position() > 5) { now().track.position = 0; Sonido.seekTo(0); }
    else jump((index - 1 + state.queue.length) % state.queue.length);
  };
  const skip = (seconds) => now().active && Sonido.seekTo(Sonido.position() + seconds);

  // ---------- La ventana ----------

  const title = el("span", { class: "win-name" }, "Plaython");
  const menuBar = el("div", { class: "win-menu", role: "menubar" });
  const side = el("div", { class: "side" });
  const heading = el("h3", {});
  const count = el("span", { class: "count" });
  const back = tool("back", T("Volver"), () => showView(state.view[0]));
  const search = el("input", { type: "search", class: "search", placeholder: T("Buscar (Ctrl+F)"), "aria-label": T("Buscar"), oninput: () => { state.query = search.value; drawView(); } });
  const content = el("div", { class: "content" });
  const browser = el("div", { class: "browser" }, el("div", { class: "head" }, back, heading, count, search), content);
  const videoCanvas = el("canvas", {});
  const notes = el("div", { class: "osd", "aria-live": "polite" });
  const subtitles = el("div", { class: "subs" });
  const film = el("div", { class: "film" }, videoCanvas, subtitles, notes);
  const art = el("div", { class: "art" });
  const visual = el("canvas", { class: "visual", "aria-hidden": "true" });
  const visualName = el("span", {});
  const visualBar = el("div", { class: "visual-bar" },
    tool("back", T("Visualización anterior"), () => cycleVisual(-1)), visualName,
    tool("forward", T("Visualización siguiente (Ctrl+K)"), () => cycleVisual(1)),
    tool("expand", T("Ampliar la visualización"), () => { state.bigVisual = !state.bigVisual; drawNow(); }));
  const nowPage = el("div", { class: "now-page" }, film, art, visual, visualBar);
  const queueTitle = el("div", { class: "queue-title" });
  const queueList = el("div", { class: "queue-list" });
  const queuePanel = el("div", { class: "queue" }, queueTitle, queueList);
  const body = el("div", { class: "win-body" }, side, el("div", { class: "main" }, browser, nowPage), queuePanel);

  const elapsed = el("button", { type: "button", class: "clock", title: T("Tiempo transcurrido: toca para ver lo que falta"), onclick: () => toggleRemaining("elapsed") }, "0:00");
  const total = el("button", { type: "button", class: "clock", title: T("Duración: toca para ver lo que falta"), onclick: () => toggleRemaining("total") }, "0:00");
  const seek = slider({ min: 0, max: 1000, value: 0, class: "seek", "aria-label": T("Posición") });
  const thumb = el("button", { type: "button", class: "thumb", title: T("Ver la canción en primer plano (Ctrl+2)"), onclick: () => { if (now().active) { state.visual = ""; showNow(); } } });
  const songName = el("b", {});
  const songArtist = el("span", {});
  const sound = el("em", {});
  const quality = el("small", {});
  const buttons = {
    shuffle: tool("shuffle", T("Aleatorio"), () => { state.shuffle = !state.shuffle; state.random = -1; drawTransport(); }),
    previous: tool("previous", T("Anterior"), previous),
    play: tool("play", T("Reproducir"), toggle, { class: "tool big" }),
    next: tool("next", T("Siguiente"), next),
    stop: tool("stop", T("Detener"), stop),
    repeat: tool("repeat", T("Repetir: no"), () => { state.repeat = { off: "all", all: "one", one: "off" }[state.repeat]; drawTransport(); }),
    mute: tool("volume", T("Silenciar"), () => Sonido.setMuted(!now().muted)),
    equalizer: el("button", { type: "button", class: "sound-button", title: T("Ecualizador (Ctrl+E)"), onclick: () => openEqualizer() }, "EQ"),
    surround: el("button", { type: "button", class: "sound-button", "aria-haspopup": "menu", onclick: (event) => popup(menuAt("Sonido", "Sonido envolvente"), event.currentTarget, true) }, "Surround"),
    dolby: el("button", { type: "button", class: "sound-button", "aria-haspopup": "menu", onclick: (event) => popup(menuAt("Sonido", "Dolby"), event.currentTarget, true) }, "Dolby"),
    dts: el("button", { type: "button", class: "sound-button", "aria-haspopup": "menu", onclick: (event) => popup(menuAt("Sonido", "DTS"), event.currentTarget, true) }, "DTS"),
    visual: tool("visualization", T("Mostrar la visualización"), () => setVisual(state.visual ? "" : state.lastVisual)),
    queue: tool("queue", T("Mostrar la cola"), () => toggleQueue()),
    float: tool("float", T("Ventana flotante (Ctrl+4)"), () => setMode(state.mode === "floating" ? "normal" : "floating")),
    mini: tool("mini", T("Modo compacto"), () => setMode(state.mode === "mini" ? "normal" : "mini")),
    full: tool("fullscreen", T("Pantalla completa"), () => toggleFull()),
  };
  for (const key of ["visual", "queue", "mini"]) buttons[key].dataset.hide = ""; // no caben en la ventana flotante
  const volume = slider({ min: 0, max: 200, value: 60, class: "volume", "aria-label": T("Volumen"), title: "60 %" });
  const transport = el("div", { class: "transport" },
    el("div", { class: "times" }, elapsed, seek, total),
    el("div", { class: "row" },
      el("div", { class: "track" }, thumb, el("div", { class: "info" }, songName, songArtist, el("span", { class: "format" }, sound, quality))),
      el("div", { class: "keys" }, buttons.shuffle, buttons.previous, buttons.play, buttons.next, buttons.stop, buttons.repeat),
      el("div", { class: "more" }, buttons.mute, volume, buttons.equalizer, buttons.surround, buttons.dolby, buttons.dts, buttons.visual, buttons.queue, buttons.float, buttons.mini, buttons.full)));
  const message = el("span", { "aria-live": "polite" });
  const status = el("div", { class: "status" }, message, el("span", {}, "RAM 318 MB"));
  const previewImage = el("canvas", { width: 320, height: 180 });
  const previewTime = el("span", {});
  const preview = el("div", { class: "preview", hidden: true }, previewImage, previewTime);
  const win = el("div", { class: "win", role: "application", tabindex: "-1", "aria-label": own("Simulación de Plaython", "Plaython simulation") },
    el("div", { class: "win-title", "aria-hidden": "true" }, title, el("i", {}), el("i", {}), el("i", {})), menuBar, body, transport, status, preview);
  const notebook = el("div", { class: "notes", "aria-hidden": "true" });
  notebook.innerHTML = own(
    "<b>Ideas para el viaje</b><p>Salir temprano, antes de que haya gente en el sendero.<p>Llevar abrigo: de noche refresca aunque el día sea cálido.<p>Parar en el mirador para ver la puesta de sol.<p>Volver por el lago.",
    "<b>Ideas for the trip</b><p>Leave early, before the trail gets busy.<p>Bring a coat: nights are cold even after a warm day.<p>Stop at the viewpoint to watch the sunset.<p>Come back along the lake.");
  root.replaceChildren(notebook, win);

  let messageTimer = 0;
  function say(text, milliseconds = 4000) {
    message.textContent = text;
    clearTimeout(messageTimer);
    messageTimer = setTimeout(() => { message.textContent = ""; }, milliseconds);
  }
  let noticeTimer = 0;
  function notice(text, milliseconds = 1200) {
    if (!videoVisible()) return say(text, milliseconds);
    notes.textContent = text;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => { notes.textContent = ""; }, milliseconds);
  }

  // ---------- Vistas ----------

  const VIEWS = [["songs", T("Canciones")], ["artist", T("Artistas")], ["album", T("Álbumes")], ["genre", T("Géneros")], ["videos", T("Vídeos")], ["favorites", T("Favoritos")], ["most_played", T("Más reproducidas")], ["recent", T("Añadidas recientemente")], ["folders", T("Carpetas")], ["radio", T("Radio")], ["private", T("Privado")]];
  const grouped = (view) => ["artist", "album", "genre"].includes(view);

  function drawSide() {
    const entry = (text, key, value, onclick, menu) => el("button", {
      type: "button", class: "entry", "aria-current": String(!state.now && state.view[0] === key && (key !== "playlist" || state.view[1] === value)),
      onclick: () => { onclick(); win.classList.remove("side-open"); }, oncontextmenu: menu,
    }, text);
    side.replaceChildren(
      el("button", { type: "button", class: "entry top-entry", "aria-current": String(state.now), onclick: () => { showNow(); win.classList.remove("side-open"); } }, T("Reproducción en curso")),
      el("div", { class: "section" }, T("BIBLIOTECA")),
      ...VIEWS.map(([key, text]) => entry(text, key, null, () => showView(key))),
      el("div", { class: "section" }, T("LISTAS")),
      ...playlists.map((list) => entry(list.name, "playlist", list, () => showView("playlist", list), (event) => popup([
        { text: T("Reproducir"), run: () => playTracks(list.tracks) },
        { text: T("Cambiar nombre…"), run: () => ask(T("Cambiar nombre"), T("Nombre:"), list.name, (value) => { list.name = value; drawSide(); drawView(); }) },
        { text: T("Exportar a M3U…"), run: () => onlyHere() },
        { text: T("Eliminar lista"), run: () => confirmBox(T("¿Eliminar la lista «{name}»? Los archivos no se borran.", { name: list.name }), T("Eliminar"), () => { playlists.splice(playlists.indexOf(list), 1); showView("songs"); }) },
      ], event))),
      el("span", { class: "version" }, `Plaython ${DEMO.version}`));
  }

  function showView(view, value = null) {
    if (view !== state.view[0] || value !== state.view[1]) { state.query = search.value = ""; state.sort = null; state.selected = null; }
    state.view = [view, value];
    state.now = false;
    if (state.mode === "floating") setMode("normal");
    drawPages();
    drawView();
  }
  function showNow() {
    state.now = true;
    drawPages();
  }
  function drawPages() {
    browser.hidden = state.now;
    nowPage.hidden = !state.now;
    drawSide();
    drawNow();
  }

  function viewTracks() {
    const [view, value] = state.view;
    let tracks = {
      songs: audio, videos: library.filter((track) => track.kind === "video"), favorites: library.filter((track) => track.favorite),
      most_played: [...library].filter((track) => track.plays).sort((a, b) => b.plays - a.plays), recent: [...library].reverse(),
      playlist: value?.tracks, folders: library.filter((track) => value === null || (track.kind === "video") === (value === 1)),
    }[view] ?? audio.filter((track) => track[view] === value);
    const words = plain(state.query).split(/\s+/).filter(Boolean);
    if (words.length) tracks = tracks.filter((track) => words.every((word) => plain(`${name(track)} ${track.artist} ${track.album} ${track.genre}`).includes(word)));
    if (state.sort) {
      const [field, down] = state.sort;
      const key = (track) => (field === "title" ? name(track) : track[field]);
      tracks = [...tracks].sort((a, b) => (typeof key(a) === "string" ? key(a).localeCompare(key(b)) : key(a) - key(b)) * (down ? -1 : 1));
    }
    return tracks;
  }

  // Emisoras inventadas: aquí suenan los temas de la simulación
  const PLACES = own(["Buenos Aires", "Córdoba", "Santa Fe"], ["California", "New York", "Texas"]);
  const CITIES = own(["La Plata", "Villa María", "Rosario"], ["Oakland", "Albany", "Austin"]);
  const STATIONS = [
    ["Radio Horizonte", "FM 99.9", "Rock", 0, "MP3 · 128 kb/s"], ["Aurora", "FM 102.3", "Pop", 1, "AAC+ · 64 kb/s"],
    ["La Posta", "AM 790", "Folk", 2, "MP3 · 96 kb/s"], ["Nocturna", "", "Ambient", 0, "MP3 · 320 kb/s"],
    ["Del Lago", "AM 1230", "Jazz", 1, "MP3 · 64 kb/s"], ["Ritmo Sur", "FM 95.1", "Pop", 2, "AAC · 128 kb/s"],
  ].map(([title, dial, genre, place, quality], i) => ({ title: `${title} ${CITIES[place]}`, dial, genre, place: PLACES[place], quality, track: i % audio.length, favorite: false }));
  const radio = { country: "", place: "", city: "", band: "", playing: null };
  function drawRadio() {
    const choose = (label, key, options) => el("select", { "aria-label": label, onchange: (event) => { radio[key] = event.target.value; drawRadio(); } },
      options.map(([value, text]) => el("option", { value, selected: radio[key] === value }, text)));
    heading.textContent = T("Radio");
    const bar = el("div", { class: "radio-bar" }, choose(T("País"), "country", [["", T("Elige tu país…")], ["♥", `♥ ${T("Mis emisoras")}`], ["here", own("Argentina", "United States")]]));
    const words = plain(state.query).split(/\s+/).filter(Boolean);
    const shown = !radio.country ? [] : STATIONS.filter((one) => {
      const text = plain(`${one.title} ${one.genre} ${one.place}`);
      if (radio.country === "♥" ? !one.favorite : (radio.place && one.place !== radio.place) || !text.includes(plain(radio.city))) return false;
      return (radio.band === "?" ? !one.dial : one.dial.startsWith(radio.band)) && words.every((word) => text.includes(word));
    });
    if (radio.country === "here") {
      const city = el("input", { type: "text", class: "search", placeholder: T("Localidad…"), "aria-label": T("Localidad…"), value: radio.city, onchange: (event) => { radio.city = event.target.value; drawRadio(); } });
      bar.append(choose(T("Provincia o estado"), "place", [["", T("Todas las provincias")], ...PLACES.map((one) => [one, one])]), city,
        choose(T("AM o FM"), "band", [["", T("AM y FM")], ["FM", "FM"], ["AM", "AM"], ["?", T("Sin dial")]]));
    }
    count.textContent = shown.length || "";
    if (!radio.country || (radio.country === "♥" && !shown.length)) {
      content.replaceChildren(bar, el("div", { class: "empty" }, radio.country ? el("p", {}, T("Marca emisoras con ♥ y aparecerán aquí.")) : [el("p", {}, T("Elige tu país para ver sus emisoras.")), el("p", {}, T("Plaython no detecta dónde estás."))]));
      return;
    }
    const rows = shown.map((one) => {
      const play = () => {
        radio.playing = one;
        playTracks([audio[one.track]]);
        drawRadio();
        say(own(`${one.title} es una emisora inventada. En el programa, suenan las de verdad.`, `${one.title} is a made-up station. In the app, you hear the real ones.`), 7000);
      };
      const heart = el("button", { type: "button", "aria-pressed": String(one.favorite), "aria-label": one.favorite ? T("Quitar de mis emisoras") : T("Guardar en mis emisoras"), onclick: (event) => { event.stopPropagation(); one.favorite = !one.favorite; drawRadio(); } }, one.favorite ? "♥" : "♡");
      return el("tr", { tabindex: "0", class: radio.playing === one ? "playing" : "", ondblclick: play, onkeydown: (event) => { if (event.key === "Enter" && event.target.tagName === "TR") play(); } },
        el("td", { class: "c-favorite" }, heart),
        el("td", { class: "c-title" }, el("button", { type: "button", class: "touch-play", tabindex: "-1", "aria-label": T("Reproducir"), onclick: play }, icon("play")), one.title),
        ...[["artist", one.dial], ["genre", one.genre], ["album", one.place], ["plays", one.quality]].map(([name_, text]) => el("td", { class: `c-${name_}` }, text)));
    });
    const heads = [["favorite", "♥"], ["title", T("Emisora")], ["artist", T("Dial")], ["genre", T("Género")], ["album", T("Lugar")], ["plays", T("Calidad")]];
    content.replaceChildren(bar, el("table", { class: "radio" }, el("thead", {}, el("tr", {}, heads.map(([name_, text]) => el("th", { class: `c-${name_}` }, text)))), el("tbody", {}, rows)));
  }

  const COLUMNS = [["♥", "favorite"], [T("Título"), "title"], [T("Artista"), "artist"], [T("Álbum"), "album"], [T("Género"), "genre"], [T("Año"), "year"], [T("Duración"), "length"], [T("Veces"), "plays"]];
  function drawView() {
    const [view, value] = state.view;
    back.hidden = !((grouped(view) || view === "folders") && value !== null);
    if (view === "radio") { drawRadio(); return; }
    if (view === "private") {
      heading.textContent = T("Privado");
      count.textContent = "";
      content.replaceChildren(el("div", { class: "empty" }, el("p", {}, T("Guarda aquí, cifrados y con contraseña, los vídeos y canciones que nadie más deba ver.")),
        el("button", { type: "button", class: "push", onclick: PROGRAM.vault }, T("Crear la contraseña…"))));
      return;
    }
    if (view === "folders" && value === null && !state.query) {
      heading.textContent = T("Carpetas");
      count.textContent = state.folders.length;
      content.replaceChildren(el("div", { class: "folder-list" }, state.folders.map((folder, i) => el("button", { type: "button", class: "entry", onclick: () => showView("folders", i) },
        icon("folder"), `${folder.slice(2)}   (${library.filter((track) => (track.kind === "video") === (i === 1)).length})`))));
      return;
    }
    if (grouped(view) && value === null) {
      const groups = new Map();
      for (const track of audio) groups.set(track[view], [...(groups.get(track[view]) ?? []), track]);
      const shown = [...groups].filter(([text]) => plain(Sonido.named(text)).includes(plain(state.query))).sort(([a], [b]) => a.localeCompare(b));
      heading.textContent = VIEWS.find(([key]) => key === view)[1];
      count.textContent = shown.length;
      content.replaceChildren(el("div", { class: "grid" }, shown.map(([text, tracks]) => el("button", { type: "button", class: "group", onclick: () => showView(view, text) },
        cover(view === "album" ? tracks[0] : { title: text, album: text }), el("span", {}, Sonido.named(text)), view === "album" && el("span", {}, tracks[0].artist)))));
      return;
    }
    const tracks = viewTracks();
    heading.textContent = view === "playlist" ? value.name : view === "folders" && value !== null ? state.folders[value].slice(2) : value !== null ? Sonido.named(value) : VIEWS.find(([key]) => key === view)[1];
    count.textContent = tracks.length;
    if (!tracks.length) {
      const text = state.query ? T("No hay nada por aquí todavía.") : view === "favorites" ? T("Marca pistas con ♥ y aparecerán aquí.") : view === "playlist" ? T("Lista vacía. Añade pistas con el botón derecho.") : T("No hay nada por aquí todavía.");
      content.replaceChildren(el("p", { class: "empty" }, text));
      return;
    }
    const sorted = state.sort?.[0];
    const heads = COLUMNS.map(([text, field]) => el("th", { class: `c-${field}`, "aria-sort": sorted === field ? (state.sort[1] ? "descending" : "ascending") : null },
      el("button", { type: "button", onclick: () => { state.sort = [field, sorted === field && !state.sort[1]]; drawView(); } }, text)));
    const rows = tracks.map((track, i) => {
      const menu = (event) => { select(row, track); popup(trackMenu([track]), event); };
      const row = el("tr", { tabindex: "0", class: track === now().track && now().active ? "playing" : "", "aria-selected": String(state.selected === track),
        onclick: () => select(row, track), ondblclick: () => playTracks(tracks, i), oncontextmenu: menu,
        onkeydown: (event) => { if (event.key === "Enter") playTracks(tracks, i); } },
      COLUMNS.map(([, field]) => {
        if (field === "favorite") return el("td", { class: "c-favorite" }, el("button", { type: "button", "aria-pressed": String(track.favorite), "aria-label": track.favorite ? T("Quitar de favoritos") : T("Añadir a favoritos"), onclick: (event) => { event.stopPropagation(); favorite([track]); } }, track.favorite ? "♥" : "♡"));
        if (field === "title") return el("td", { class: "c-title" }, el("button", { type: "button", class: "touch-play", tabindex: "-1", "aria-label": T("Reproducir"), onclick: (event) => { event.stopPropagation(); playTracks(tracks, i); } }, icon("play")), el("span", {}, name(track)));
        return el("td", { class: `c-${field}` }, field === "length" ? time(track.length) : field === "album" || field === "genre" ? Sonido.named(track[field]) : String(track[field]));
      }), el("td", { class: "c-menu" }, el("button", { type: "button", tabindex: "-1", "aria-label": own("Más opciones", "More options"), onclick: (event) => { event.stopPropagation(); menu(event); } }, "⋯")));
      return row;
    });
    content.replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, heads, el("th", { class: "c-menu" }))), el("tbody", {}, rows)));
  }
  function select(row, track) {
    state.selected = track;
    content.querySelector('tr[aria-selected="true"]')?.setAttribute("aria-selected", "false");
    row.setAttribute("aria-selected", "true");
  }
  function favorite(tracks) {
    const on = !tracks.every((track) => track.favorite);
    for (const track of tracks) track.favorite = on;
    drawView();
  }
  const listMenu = (tracks) => [
    { text: T("Nueva lista…"), run: () => newPlaylist(tracks) }, {},
    ...playlists.map((list) => ({ text: list.name, run: () => { list.tracks.push(...tracks); say(`${list.name}: ${list.tracks.length}`); drawView(); } })),
  ];
  const trackMenu = (tracks) => [
    { text: T("Reproducir"), run: () => playTracks(tracks) },
    { text: T("Reproducir a continuación"), run: () => enqueue(tracks, true) },
    { text: T("Añadir a la cola"), run: () => enqueue(tracks) },
    { text: T("Añadir a una lista"), menu: () => listMenu(tracks) }, {},
    { text: tracks.every((track) => track.favorite) ? T("Quitar de favoritos") : T("Añadir a favoritos"), run: () => favorite(tracks) },
    { text: T("Editar información…"), run: () => editTags(tracks[0]) },
    ...(state.view[0] === "playlist" ? [{}, { text: T("Quitar de la lista"), run: () => { state.view[1].tracks = state.view[1].tracks.filter((track) => !tracks.includes(track)); drawView(); } }] : []),
  ];

  // ---------- Cola ----------

  function drawQueue() {
    queueTitle.textContent = T("Cola ({count})", { count: state.queue.length });
    const { index, active } = now();
    queueList.replaceChildren(...state.queue.map((track, i) => el("button", {
      type: "button", class: "queue-item", draggable: "true", "aria-current": String(active && i === index),
      onclick: (event) => { if (event.detail === 0 || matchMedia("(pointer: coarse)").matches) jump(i); },
      ondblclick: () => jump(i),
      oncontextmenu: (event) => popup([
        { text: T("Reproducir"), run: () => jump(i) },
        { text: T("Quitar de la cola"), run: () => removeFromQueue(i) },
        { text: T("Añadir a una lista"), menu: () => listMenu([track]) }, {},
        { text: T("Guardar como lista…"), run: saveQueue },
        { text: T("Vaciar la cola"), run: () => { stop(); state.queue = [now().track]; syncQueue(0); drawQueue(); } },
      ], event),
      ondragstart: (event) => event.dataTransfer.setData("text/plain", String(i)),
      ondragover: (event) => event.preventDefault(),
      ondrop: (event) => { event.preventDefault(); moveInQueue(Number(event.dataTransfer.getData("text/plain")), i); },
    }, active && i === index && icon("play"), label(track))));
  }
  function removeFromQueue(i) {
    const { index } = now();
    if (state.queue.length < 2) return stop();
    state.queue.splice(i, 1);
    if (i === index) { stop(); syncQueue(i % state.queue.length); Sonido.reload(0); } else syncQueue(index - (i < index));
    drawQueue();
  }
  function moveInQueue(from, to) {
    if (!state.queue[from] || from === to) return;
    const playing = state.queue[now().index];
    state.queue.splice(to, 0, ...state.queue.splice(from, 1));
    syncQueue(state.queue.indexOf(playing));
    drawQueue();
  }
  const saveQueue = () => newPlaylist([...state.queue]);
  const newPlaylist = (tracks = []) => ask(T("Nueva lista"), T("Nombre:"), "", (value) => {
    if (playlists.some((list) => list.name === value)) return box(T("Nombre repetido"), el("p", {}, T("Ya existe una lista con ese nombre.")));
    const list = { name: value, tracks: [...tracks] };
    playlists.push(list);
    showView("playlist", list);
  });
  function toggleQueue() {
    if (root.clientWidth < 760) win.classList.toggle("queue-open");
    else state.showQueue = !state.showQueue;
    win.classList.toggle("no-queue", !state.showQueue);
    drawTransport();
  }

  // ---------- Reproducción en curso: vídeo, carátula y visualizaciones ----------

  function drawNow() {
    const { track, active } = now();
    const video = isVideo();
    film.hidden = !video;
    const visible = !video && active && state.visual;
    art.hidden = video || (visible && state.bigVisual);
    visual.hidden = visualBar.hidden = !visible;
    nowPage.classList.toggle("with-visual", Boolean(visible));
    nowPage.classList.toggle("big-visual", Boolean(visible && state.bigVisual));
    visualName.textContent = T(state.visual || "Barras");
    art.replaceChildren(...(active ? [cover(track, "div"), el("strong", {}, name(track)), el("span", {}, [track.artist, track.album && Sonido.named(track.album)].filter(Boolean).join("  ·  "))] : [el("span", {}, T("Elige algo para reproducir"))]));
    videoCanvas.style.transform = `rotate(${parseInt(state.turn, 10) || 0}deg) scale(${(2 ** (state.adjust["video-zoom"] ?? 0)) * (/90|270/.test(state.turn) ? 0.56 : 1)})`;
    const { brightness = 0, contrast = 0, saturation = 0, hue = 0, gamma = 0 } = state.adjust;
    videoCanvas.style.filter = `brightness(${1 + (brightness + gamma / 2) / 100}) contrast(${1 + contrast / 100}) saturate(${1 + saturation / 100}) hue-rotate(${hue * 1.8}deg)`;
    videoCanvas.style.aspectRatio = { "4:3": "4 / 3", "21:9": "21 / 9" }[state.aspect] ?? "16 / 9";
    subtitles.style.fontSize = `${1.25 * (state.adjust["sub-scale"] ?? 1)}em`;
    subtitles.style.bottom = `${6 + (100 - (state.adjust["sub-pos"] ?? 100)) * 0.8}%`;
  }

  // Un paisaje dibujado aquí, que pasa del día a la noche
  const SKY = [[0, [70, 140, 205], [200, 226, 240], [66, 108, 120]], [0.45, [66, 92, 160], [252, 196, 140], [70, 72, 104]], [0.62, [52, 44, 104], [250, 128, 84], [52, 38, 70]], [0.8, [20, 22, 58], [92, 62, 110], [24, 22, 44]], [1, [8, 12, 34], [30, 42, 82], [12, 16, 32]]];
  const shade = (t, which) => {
    const i = Math.max(1, SKY.findIndex(([at]) => t <= at));
    const [a, b] = [SKY[i - 1], SKY[i]];
    return a[which].map((value, channel) => value + (b[which][channel] - value) * ((t - a[0]) / (b[0] - a[0])));
  };
  const rgb = (values) => `rgb(${values.map((value) => Math.round(Math.min(255, value))).join()})`;
  const ridge = (x, seed, size) => [1, 2, 3, 4, 5, 6].reduce((sum, k) => sum + (size / k ** 1.25) * Math.sin(x * 8.17 * k + seed * k * 1.7), 0);
  const stars = Array.from({ length: 150 }, (_, i) => [(i * 0.618034) % 1, ((i * 0.3779) % 1) * 0.5, 0.3 + ((i * 0.77) % 0.7)]);
  function drawScene(canvas, track, second) {
    const c = canvas.getContext("2d");
    const { width: w, height: h } = canvas;
    const t = Math.min(1, Math.max(0, track.sky(second / track.length)));
    const low = shade(t, 2);
    const air = c.createLinearGradient(0, 0, 0, h * 0.72);
    air.addColorStop(0, rgb(shade(t, 1)));
    air.addColorStop(1, rgb(low));
    c.fillStyle = air;
    c.fillRect(0, 0, w, h);
    const night = Math.max(0, (t - 0.68) / 0.32);
    if (night) for (const [x, y, bright] of stars) {
      c.fillStyle = `rgb(255 255 255 / ${night * bright})`;
      c.fillRect(x * w, y * h, w / 640, w / 640);
    }
    const sun = (0.15 + t * 0.5) * h;
    if (t < 0.8) {
      const glow = c.createRadialGradient(0.615 * w, sun, 0, 0.615 * w, sun, 0.24 * w);
      glow.addColorStop(0, "rgb(255 214 140 / .9)");
      glow.addColorStop(1, "rgb(255 190 110 / 0)");
      c.fillStyle = glow;
      c.fillRect(0, 0, w, h);
      c.fillStyle = "#ffecbe";
      c.beginPath(); c.arc(0.615 * w, sun, 0.032 * w, 0, 7); c.fill();
    }
    if (night) {
      c.fillStyle = `rgb(236 236 230 / ${night})`;
      c.beginPath(); c.arc(0.27 * w, (0.52 - night * 0.3) * h, 0.026 * w, 0, 7); c.fill();
    }
    c.fillStyle = `rgb(255 255 255 / ${0.2 - night * 0.15})`; // nubes, que se mueven
    for (let i = 0; i < 4; i++) {
      const x = (((i * 0.31 + second * (0.004 + i * 0.0012)) % 1.3) - 0.15) * w;
      c.beginPath();
      for (const [dx, up, r] of [[-0.045, 0, 0.02], [0, 0.008, 0.026], [0.045, 0, 0.018]]) { c.moveTo(x + dx * w, (0.12 + i * 0.07) * h); c.ellipse(x + dx * w, (0.12 + i * 0.07 - up) * h, r * 2 * w, r * 0.42 * w, 0, 0, 2 * Math.PI); }
      c.fill();
    }
    [[0.574, 0.05, 1.1, 0.25], [0.667, 0.042, 2.3, 0.5], [0.77, 0.032, 4.1, 0.78]].forEach(([base, size, seed, near]) => {
      const dark = shade(t, 3);
      c.fillStyle = rgb(low.map((value, channel) => value * (1 - near) * 0.8 + dark[channel] * (near + 0.1)));
      c.beginPath(); c.moveTo(0, h);
      for (let x = 0; x <= 100; x++) c.lineTo((x / 100) * w, (base - ridge(x / 100, seed, size)) * h);
      c.lineTo(w, h); c.fill();
    });
  }
  const LANGUAGES = [own("Español", "Spanish"), own("Inglés", "English")];
  const SPOKEN = [["El sendero empieza detrás del río.", "Si salimos ahora, llegamos con luz.", "Mira el cielo: ya está cambiando.", "Desde aquí se ve todo el valle."], ["The trail starts behind the river.", "If we leave now, we will get there in daylight.", "Look at the sky: it is already changing.", "You can see the whole valley from here."]];
  function drawVideo() {
    const ratio = Math.min(devicePixelRatio || 1, 1.5);
    const width = Math.round(film.clientWidth * ratio);
    if (videoCanvas.width !== width) { videoCanvas.width = width; videoCanvas.height = Math.round((width * 9) / 16); }
    const at = Sonido.position();
    drawScene(videoCanvas, now().track, at);
    const delay = state.adjust["sub-delay"] ?? 0;
    const beat = Math.floor((at - delay) / 4);
    subtitles.textContent = state.subtitle && beat >= 0 && (at - delay) % 4 < 3.2 ? SPOKEN[state.subtitle - 1][beat % 4] : "";
  }

  // Ratón sobre el vídeo: rueda para el volumen y arrastrar para avanzar o retroceder
  film.addEventListener("wheel", (event) => {
    if (!win.contains(document.activeElement)) return; // de paso por la página, no se roba la rueda
    event.preventDefault();
    setVolume(now().level + (event.deltaY < 0 ? 5 : -5));
  }, { passive: false });
  let drag = null;
  film.addEventListener("pointerdown", (event) => {
    if (event.button) return;
    win.focus({ preventScroll: true });
    drag = { x: event.clientX, from: Sonido.position(), target: null };
  });
  film.addEventListener("pointermove", (event) => {
    if (!drag || (drag.target === null && Math.abs(event.clientX - drag.x) < 10)) return;
    film.setPointerCapture(event.pointerId);
    const { length } = now().track;
    drag.target = Math.min(length - 1, Math.max(0, drag.from + ((event.clientX - drag.x) / film.clientWidth) * 120));
    const moved = Math.round(drag.target - drag.from);
    notice(`${time(drag.target)}  (${moved < 0 ? "−" : "+"}${time(Math.abs(moved))})`);
  });
  for (const end of ["pointerup", "pointercancel"]) film.addEventListener(end, () => { if (drag?.target != null) Sonido.seekTo(drag.target); drag = null; });
  nowPage.addEventListener("dblclick", (event) => { if (!event.target.closest("button")) { if (state.mode === "floating") setMode("normal"); else toggleFull(); } });

  const VISUALS = ["Barras", "Barras clásicas", "Espectro", "Ondas", "Osciloscopio"];
  function setVisual(name) {
    state.visual = name;
    if (name) { state.lastVisual = name; if (now().active && !isVideo()) showNow(); }
    visual.getContext("2d").clearRect(0, 0, visual.width, visual.height);
    drawNow();
    drawTransport();
  }
  const cycleVisual = (step) => setVisual(VISUALS[(VISUALS.indexOf(state.visual || state.lastVisual) + step + VISUALS.length) % VISUALS.length]);
  const data = new Uint8Array(2048);
  const sideData = [new Float32Array(1024), new Float32Array(1024)];
  let tops = [];
  function drawVisual() {
    const { analyser, sides } = Sonido.analysers();
    const ratio = Math.min(devicePixelRatio || 1, 1.5);
    const [w, h] = [Math.round(visual.clientWidth * ratio), Math.round(visual.clientHeight * ratio)];
    if (visual.width !== w || visual.height !== h) { visual.width = w; visual.height = h; }
    if (!analyser || !now().playing) return;
    const c = visual.getContext("2d");
    analyser.getByteFrequencyData(data);
    const at = (x) => { // nivel de 0 a 1 en un punto del ancho, con las frecuencias en escala musical
      const bin = (30 * 600 ** x) / (48000 / 4096);
      return (data[Math.min(2047, Math.round(bin))] / 255) * (0.8 + 0.35 * x);
    };
    if (state.visual === "Barras" || state.visual === "Barras clásicas") {
      const classic = state.visual === "Barras clásicas";
      const n = classic ? 40 : 110;
      c.fillStyle = "#000"; c.fillRect(0, 0, w, h);
      for (let i = 0; i < n; i++) {
        const value = Math.min(1, at(i / n) ** 1.5);
        const x = (i * w) / n;
        if (!classic) { c.fillStyle = "#3aa0ff"; c.fillRect(x, h - value * h * 1.06, w / n + 1, h); c.fillStyle = "#7ee0ff"; c.fillRect(x, h - value * h * 0.94, w / n + 1, h); continue; }
        tops[i] = Math.max(value, (tops[i] ?? 0) - 0.008);
        for (let level = 0; level < 36; level++) {
          if (level / 36 > value && Math.round(tops[i] * 36) !== level) continue;
          const y = level / 36;
          c.fillStyle = y > 0.5 ? `rgb(255 ${Math.round(208 - (y - 0.5) * 352)} 20)` : `rgb(${Math.round(32 + y * 446)} ${Math.round(224 - y * 32)} 50)`;
          c.fillRect(x + 1, h - ((level + 1) * h) / 36, w / n - 2, h / 36 - Math.max(1, h / 130));
        }
      }
    } else if (state.visual === "Espectro") {
      const step = Math.max(1, Math.round(h / 160));
      c.drawImage(visual, 0, step);
      for (let x = 0; x < w; x += 3) {
        const value = at(x / w) ** 2;
        c.fillStyle = `rgb(${Math.min(255, value * 620 - 40)} ${Math.min(255, value * 460)} ${Math.min(255, value * 300 + value * 200)})`;
        c.fillRect(x, 0, 3, step);
      }
    } else {
      sides.forEach((side, i) => side.getFloatTimeDomainData(sideData[i]));
      if (state.visual === "Ondas") {
        const step = Math.max(2, Math.round(w / 420));
        c.drawImage(visual, -step, 0);
        c.fillStyle = "#000"; c.fillRect(w - step, 0, step, h);
        sideData.forEach((samples, i) => {
          const peak = Math.min(0.95, samples.reduce((top, value) => Math.max(top, Math.abs(value)), 0) * 1.3);
          c.fillStyle = ["#2a8ae8", "#ab5cc4"][i];
          const size = Math.max(1, peak * h * (i ? 0.62 : 1));
          c.fillRect(w - step, (h - size) / 2, step, size);
        });
      } else {
        c.fillStyle = "rgb(0 0 0 / .16)"; c.fillRect(0, 0, w, h);
        c.fillStyle = "#5a8cff";
        for (let i = 0; i < 1024; i++) {
          const [l, r] = [sideData[0][i], sideData[1][i]];
          c.fillRect(w / 2 + (r - l) * h * 0.75, h / 2 - (l + r) * h * 0.55, 1.6 * ratio, 1.6 * ratio);
        }
      }
    }
  }

  // ---------- Controles de abajo ----------

  const swap = (button, name) => button.firstChild.replaceWith(icon(name));
  const mark = (button, mode, tip) => { button.dataset.state = mode; button.title = tip; button.setAttribute("aria-label", `${button.textContent}. ${tip}`); };
  function drawTransport() {
    const { track, playing, active, muted } = now();
    swap(buttons.play, playing ? "pause" : "play");
    buttons.play.title = playing ? T("Pausa") : T("Reproducir");
    buttons.play.setAttribute("aria-label", buttons.play.title);
    swap(buttons.mute, muted ? "muted" : "volume");
    buttons.shuffle.setAttribute("aria-pressed", String(state.shuffle));
    swap(buttons.repeat, state.repeat === "one" ? "one" : "repeat");
    buttons.repeat.setAttribute("aria-pressed", String(state.repeat !== "off"));
    buttons.repeat.title = T("Repetir: {mode}", { mode: { off: T("no"), all: T("toda la cola"), one: T("esta pista") }[state.repeat] });
    buttons.visual.setAttribute("aria-pressed", String(Boolean(state.visual)));
    buttons.queue.setAttribute("aria-pressed", String(root.clientWidth < 760 ? win.classList.contains("queue-open") : state.showQueue));
    const eqOn = Sonido.eq.on && (Sonido.eq.preamp || Sonido.eq.gains.some(Boolean));
    mark(buttons.equalizer, eqOn ? "set" : "", eqOn ? T("Ecualizador (Ctrl+E): activado") : T("Ecualizador (Ctrl+E)"));
    mark(buttons.surround, state.surround === "No" ? "" : "set", T("Sonido envolvente: {name}", { name: T(state.surround).toLowerCase() }));
    for (const codec of ["dolby", "dts"]) mark(buttons[codec], active && track.codec === codec ? "playing" : state[codec] === "Decodificar en Plaython" ? "" : "set", `${T(state[codec])}\n${codecNote(codec)}`);
    title.textContent = active ? `${label(track)} – Plaython` : "Plaython";
    thumb.replaceChildren(active ? cover(track) : "");
    thumb.hidden = !active;
    songName.textContent = active ? name(track) : T("Elige algo para reproducir");
    songArtist.textContent = active ? track.artist : "";
    sound.textContent = active ? track.sound : "";
    quality.textContent = quality.title = active ? track.quality : "";
  }
  const codecNote = (codec) => {
    const { track, active } = now();
    if (!active) return T("No suena nada");
    return track.codec === codec ? T("Suena: {sound}", { sound: track.sound }) : T("La pista que suena no es {title}", { title: codec === "dolby" ? "Dolby" : "DTS" });
  };
  function toggleRemaining(which) {
    state.remaining = state.remaining === which ? "" : which;
    drawTime();
  }
  let sliding = false;
  function drawTime() {
    const { track, active } = now();
    const length = active ? track.length : 0;
    const at = sliding ? (seek.value / 1000) * length : active ? Sonido.position() : 0;
    const left = `-${time(length - at)}`;
    elapsed.textContent = state.remaining === "elapsed" && active ? left : time(at);
    total.textContent = state.remaining === "total" && active ? left : time(length);
    if (!sliding) { seek.value = length ? (at / length) * 1000 : 0; fill(seek); }
  }
  seek.addEventListener("input", () => { sliding = true; drawTime(); });
  seek.addEventListener("change", () => { sliding = false; if (now().active) Sonido.seekTo((seek.value / 1000) * now().track.length); });
  seek.addEventListener("pointermove", (event) => {
    if (!now().active || state.mode === "mini") return;
    const bar = seek.getBoundingClientRect();
    const second = Math.min(1, Math.max(0, (event.clientX - bar.left) / bar.width)) * now().track.length;
    preview.hidden = false;
    previewImage.hidden = !isVideo(); // con la música basta el tiempo
    previewTime.textContent = time(second);
    if (isVideo()) drawScene(previewImage, now().track, second);
    const area = win.getBoundingClientRect();
    preview.style.left = `${Math.min(area.width - preview.offsetWidth - 6, Math.max(6, event.clientX - area.left - preview.offsetWidth / 2))}px`;
    preview.style.top = `${bar.top - area.top - preview.offsetHeight - 6}px`;
  });
  for (const end of ["pointerleave", "pointercancel"]) seek.addEventListener(end, () => { preview.hidden = true; });
  seek.addEventListener("pointerup", (event) => { if (event.pointerType !== "mouse") preview.hidden = true; });

  function setVolume(value) {
    Sonido.setVolume(Math.min(200, Math.max(0, value)));
    if (videoVisible()) notice(T("Volumen: {percent} %", { percent: now().level }));
  }
  volume.addEventListener("input", () => setVolume(Math.abs(volume.value - 100) < 5 ? 100 : Number(volume.value)));
  function drawVolume() {
    const { level } = now();
    volume.value = level;
    volume.title = `${level} %`;
    volume.classList.toggle("boosted", level > 100);
    fill(volume);
  }

  // ---------- Modos de la ventana ----------

  function setMode(mode) {
    leaveFull();
    state.mode = mode;
    root.dataset.mode = mode;
    if (mode === "floating") showNow();
    buttons.float.title = mode === "floating" ? T("Volver a la ventana completa (Esc)") : T("Ventana flotante (Ctrl+4)");
    closeMenus();
    wake();
  }
  const isFull = () => win.classList.contains("full");
  function toggleFull() {
    if (isFull()) return leaveFull();
    if (state.mode !== "normal") setMode("normal");
    showNow();
    win.classList.add("full");
    win.requestFullscreen?.().catch(() => {}); // sin permiso, llena la página
    wake();
  }
  function leaveFull() {
    if (!isFull()) return;
    win.classList.remove("full", "idle");
    if (document.fullscreenElement === win) document.exitFullscreen();
  }
  document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement) leaveFull(); });
  let idle = 0;
  function wake() {
    win.classList.remove("idle");
    clearTimeout(idle);
    if (isFull() || state.mode === "floating") idle = setTimeout(() => { if (!transport.matches(":hover") && !win.querySelector(".pop, .box")) win.classList.add("idle"); }, 2500);
  }
  win.addEventListener("pointermove", wake);
  win.addEventListener("pointerdown", wake);

  function applyTheme() {
    const page = plain(document.documentElement.dataset.theme ?? "noche");
    const themeName = state.theme || Object.keys(DEMO.themes).find((name) => plain(name) === page) || "Noche";
    for (const [key, value] of Object.entries(DEMO.themes[themeName][state.accent])) win.style.setProperty(`--${key}`, value);
    win.style.colorScheme = ["Claro", "Sepia", "Lavanda"].includes(themeName) ? "light" : "dark";
    state.shownTheme = themeName;
  }

  // ---------- Menús ----------

  const onlyHere = () => box("Plaython", el("p", {}, own("En la simulación no se tocan archivos. En tu equipo, aquí se abre la ventana de tu escritorio para elegirlos.", "The simulation does not touch any files. On your computer, this opens your desktop's file window.")));
  const about = () => {
    const link = (url, text) => el("a", { href: url, target: "_blank", rel: "noopener" }, text);
    box(T("Acerca de Plaython"), el("div", {}, el("p", {}, el("b", {}, `Plaython ${DEMO.version}`), el("br"), T("Reproductor de música y vídeo de código abierto.")),
      el("p", {}, T("Hecho por {author}", { author: "Oldtheone" }), " · ", link("https://george0884.github.io/", T("sus otros programas")), el("br"), link("https://george0884.github.io/Plaython/", "george0884.github.io/Plaython"), el("br"), link("https://github.com/george0884/Plaython", "github.com/george0884/Plaython")),
      el("p", {}, "© 2026 Oldtheone", el("br"), T("Software libre con licencia GPL-3.0: úsalo, cámbialo y compártelo."))),
      [[T("Donar"), () => { location.hash = ""; location.hash = "donar"; }], [T("Cerrar")]]);
  };
  const details = () => {
    const { track, active } = now();
    if (!active) return;
    const rows = track.kind === "video"
      ? [["Formato", "Matroska"], ["Vídeo", "H.264"], ["Resolución", "1920×1080"], ["Fotogramas", "24"], ["Audio", track.sound], ["Muestreo", "48 kHz"]]
      : [["Formato", track.quality.split(" · ")[0]], ["Audio", track.sound], ["Muestreo", decimal(44.1) + " kHz"], ["Tasa de audio", track.quality.split(" · ").pop()]];
    box(T("Información del archivo"), el("dl", { class: "facts" }, rows.map(([text, value]) => [el("dt", {}, ENGLISH ? DEMO.en[text] ?? text : text), el("dd", {}, value)])));
  };
  // Para que demo-web.py incluya sus traducciones: T("Formato") T("Vídeo") T("Resolución") T("Fotogramas") T("Audio") T("Muestreo") T("Tasa de audio")
  const loopAB = () => {
    if (!now().active) return;
    if (!state.loop) { state.loop = [Sonido.position()]; say(T("Inicio del tramo marcado (A)")); }
    else if (state.loop.length === 1) { state.loop.push(Math.max(Sonido.position(), state.loop[0] + 1)); say(T("Repitiendo el tramo A-B")); }
    else { state.loop = null; say(T("Tramo A-B desactivado")); }
  };
  const frame = (step) => { if (isVideo()) { Sonido.pause(); Sonido.seekTo(Sonido.position() + step / 24); notice(time(Sonido.position())); } };
  const scan = () => {
    let done = 0;
    const timer = setInterval(() => {
      done = Math.min(library.length, done + 3);
      say(T("Analizando la biblioteca: {done} de {total}", { done, total: library.length }));
      if (done === library.length) { clearInterval(timer); say(T("Biblioteca al día ({changes} cambios)", { changes: 0 })); }
    }, 90);
  };
  const setSleep = (text) => {
    state.sleep = text;
    clearTimeout(state.sleepTimer);
    const minutes = { "15 minutos": 15, "30 minutos": 30, "1 hora": 60, "2 horas": 120 }[text];
    if (minutes) state.sleepTimer = setTimeout(() => { stop(); state.sleep = "No"; }, minutes * 60000);
  };
  const setCodec = (codec) => (text) => {
    state[codec] = text;
    if (!text.startsWith("Decodificar")) say(T("Con {name} directo, el volumen, el ecualizador y el envolvente se ajustan en el receptor", { name: codec === "dolby" ? "Dolby" : "DTS" }), 6000);
  };

  // Lo que necesita tus archivos, tu red o tus aparatos: aquí solo se explica
  const PROGRAM = (() => {
    const tell = (title, spanish, english) => () => box(title, el("p", {}, own(spanish, english)));
    return {
      vault: tell(T("Privado"), "En el programa, creas una contraseña y los archivos que elijas quedan cifrados en tu equipo: solo se ven aquí, con ella. Si la olvidas, no hay forma de recuperarlos.", "In the app, you create a password and the files you choose are encrypted on your computer: they can only be seen here, with it. If you forget it, there is no way to recover them."),
      cast: tell(T("Enviar a la tele"), "En el programa, aquí aparecen las teles DLNA y los Chromecast de tu red. Eliges uno y lo manejas desde esta ventana.", "In the app, the DLNA TVs and Chromecasts on your network appear here. Choose one and control it from this window."),
      disc: tell(T("Abrir disco"), "En el programa, aquí abres un DVD o un Blu-ray: el disco, una carpeta o una imagen .iso.", "In the app, this opens a DVD or Blu-ray: the disc, a folder or an .iso image."),
      subtitles: tell(T("Aspecto de los subtítulos"), "En el programa eliges la letra, el tamaño, los colores y el borde, y lo ves al momento sobre el vídeo.", "In the app you choose the font, size, colors and outline, and see it right away on the video."),
      kids: tell(T("Bloqueo para niños"), "En el programa eliges un PIN: el vídeo sigue, y el teclado y el ratón no hacen nada en Plaython hasta que lo escribas.", "In the app you choose a PIN: the video keeps playing, and the keyboard and mouse do nothing in Plaython until you enter it."),
    };
  })();

  // Qué hace cada opción del menú, por su ruta en español
  const RUN = {
    "Archivo/Abrir archivos…": onlyHere, "Archivo/Abrir carpeta…": onlyHere, "Archivo/Importar lista M3U…": onlyHere,
    "Archivo/Abrir URL…": () => ask(T("Abrir URL"), T("Dirección (radio, vídeo o archivo):"), "https://", () => say(own("En la simulación no se abre ninguna dirección", "The simulation does not open any address"))),
    "Archivo/Carpetas de la biblioteca…": () => openFolders(), "Archivo/Actualizar biblioteca": scan,
    "Archivo/Nueva lista…": () => newPlaylist(), "Archivo/Guardar la cola como lista…": saveQueue,
    "Archivo/Salir": () => { stop(); setMode("normal"); showView("songs"); say(own("Aquí la ventana se queda abierta", "The window stays open here")); },
    "Reproducción/Reproducir / Pausa": toggle, "Reproducción/Detener": stop, "Reproducción/Pausar": () => Sonido.pause(),
    "Reproducción/Anterior": previous, "Reproducción/Siguiente": next, "Reproducción/Retroceder 10 s": () => skip(-10), "Reproducción/Avanzar 10 s": () => skip(10),
    "Reproducción/Subir volumen": () => setVolume(now().level + 5), "Reproducción/Bajar volumen": () => setVolume(now().level - 5), "Reproducción/Silenciar": () => Sonido.setMuted(!now().muted),
    "Reproducción/Repetir tramo A-B": loopAB, "Reproducción/Enviar a la tele…": PROGRAM.cast,
    "Archivo/Privado/Ver lo privado": () => showView("private"), "Archivo/Privado/Guardar archivos en privado…": PROGRAM.vault,
    "Archivo/Privado/Cerrar lo privado": () => showView("private"), "Archivo/Privado/Cambiar la contraseña…": PROGRAM.vault,
    "Vídeo/Aspecto de los subtítulos…": PROGRAM.subtitles, "Vídeo/Menú del disco": PROGRAM.disc, "Vídeo/Bloqueo para niños…": PROGRAM.kids,
    "Sonido/Ecualizador…": () => openEqualizer(),
    "Vídeo/Imagen y sincronía…": () => openAdjust(), "Vídeo/Fotograma anterior": () => frame(-1), "Vídeo/Fotograma siguiente": () => frame(1),
    "Vídeo/Capturar imagen": () => say(isVideo() ? T("Captura guardada en {path}", { path: own("~/Imágenes/Plaython", "~/Pictures/Plaython") }) : T("No hay ninguna imagen que capturar")),
    "Ver/Biblioteca": () => showView(...state.view), "Ver/Reproducción en curso": () => showNow(), "Ver/Buscar": () => { showView(...state.view); search.focus(); },
    "Ver/Visualización/Siguiente visualización": () => cycleVisual(1), "Ver/Información del archivo": details,
    "Ver/Modo compacto": () => setMode(state.mode === "mini" ? "normal" : "mini"), "Ver/Ventana flotante": () => setMode(state.mode === "floating" ? "normal" : "floating"), "Ver/Pantalla completa": () => toggleFull(),
    "Ayuda/Instalar como aplicación": () => { location.hash = "instalar"; }, "Ayuda/Quitar del sistema": () => say(T("Plaython no está instalado en el sistema")),
    "Ayuda/Privacidad": () => { const text = el("div", {}); text.innerHTML = T(DEMO.privacy).replace("{updates}", ""); box(T("Privacidad"), text); }, "Ayuda/Acerca de Plaython": about,
  };
  // Opciones con marca: leer y cambiar
  const CHECK = {
    "Vídeo/Desentrelazar": [() => state.deinterlace, (on) => { state.deinterlace = on; }],
    "Vídeo/Seguir cada vídeo donde lo dejaste": [() => state.resume, (on) => { state.resume = on; if (!on) for (const track of library) if (track.kind === "video") track.position = 0; }],
    "Ver/Buscar carátulas en internet": [() => state.online, (on) => { state.online = on; }],
    "Ver/Letra de la canción": [() => state.lyrics, (on) => { state.lyrics = on; if (on) say(own("Las canciones de la simulación son instrumentales", "The songs in the simulation are instrumental")); }],
    "Ver/Buscar letras en internet": [() => state.onlineLyrics, (on) => { state.onlineLyrics = on; }],
    "Archivo/Privado/Sesión privada (no anota nada)": [() => state.private, (on) => { state.private = on; say(on ? T("No se anota nada de lo que ves o escuchas") : ""); }],
    "Ver/Cola": [() => state.showQueue, () => toggleQueue()],
  };
  const keep = (key, after) => [() => state[key], (text) => { state[key] = text; after?.(); }];
  const CHOICE = {
    "Reproducción/Velocidad": [() => `${now().rate}×`, (text) => Sonido.setRate(parseFloat(text))],
    "Reproducción/Fundido entre canciones": [() => (now().fade ? `${now().fade} segundos` : "No (sin pausas)"), (text) => Sonido.setFade(parseInt(text, 10) || 0)],
    "Reproducción/Apagado automático": [() => state.sleep, setSleep],
    "Sonido/Sonido envolvente": keep("surround", () => Sonido.setSurround(state.surround.startsWith("Auriculares"))),
    "Sonido/Volumen parejo entre canciones": keep("leveling"),
    "Sonido/Dolby": [() => state.dolby, setCodec("dolby")], "Sonido/DTS": [() => state.dts, setCodec("dts")],
    "Vídeo/Proporción": keep("aspect", () => drawNow()), "Vídeo/Girar": keep("turn", () => drawNow()),
    "Ver/Visualización": [() => state.visual || "Ninguna (carátula)", (text) => setVisual(text === "Ninguna (carátula)" ? "" : text)],
    "Ver/Tema": [() => state.shownTheme, (text) => { state.theme = text; applyTheme(); }],
    "Ver/Color": [() => state.accent || "El del tema", (text) => { state.accent = text === "El del tema" ? "" : text; applyTheme(); }],
    "Ver/Idioma": [() => own("Español", "English"), (text) => { if (text !== own("Español", "English") && text !== "El del sistema") location.href = `${document.querySelector(".lang").href}#demo`; }],
  };
  const pick = (options, current, set) => options.map((text, i) => ({ text, radio: true, on: current === i, run: () => set(i) }));
  const DYNAMIC = {
    "Archivo/Abrir disco": () => [{ text: T("Imagen .iso…"), run: PROGRAM.disc }, { text: T("Carpeta de un disco…"), run: PROGRAM.disc }],
    "Sonido/Salida de sonido": () => [{ text: T("La del sistema"), radio: true, on: true }],
    "Vídeo/Pista de audio": () => (isVideo() ? pick(LANGUAGES, state.audioTrack, (i) => { state.audioTrack = i; }) : [{ text: T("Ninguna"), off: true }]),
    "Vídeo/Subtítulos": () => (isVideo() ? [...pick([T("Sin subtítulos"), ...LANGUAGES], state.subtitle, (i) => { state.subtitle = i; drawVideo(); }), {}, { text: T("Cargar archivo…"), run: onlyHere }] : [{ text: T("Sin subtítulos"), radio: true, on: true }]),
    "Vídeo/Capítulos": () => (isVideo() ? [1, 2, 3, 4].map((number) => ({ text: `${T("Capítulo {number}", { number })}  ·  ${time(((number - 1) * now().track.length) / 4)}`, run: () => Sonido.seekTo(((number - 1) * now().track.length) / 4) })) : [{ text: T("Ninguno"), off: true }]),
  };

  /** Las opciones de un menú del programa, listas para mostrar. */
  function build(entries, path) {
    return entries.map((entry, i) => {
      if (!entry.t) {
        const codec = { "Sonido/Dolby": "dolby", "Sonido/DTS": "dts" }[path];
        return codec && i === 0 ? { text: codecNote(codec), off: true } : {};
      }
      const here = `${path}/${entry.t}`;
      const item = { text: T(entry.t), key: entry.k?.[0] };
      if (entry.m) return { ...item, menu: () => DYNAMIC[here]?.() ?? build(entry.m, here) };
      if (entry.r) {
        const [get, set] = CHOICE[path];
        return { ...item, radio: true, on: get() === entry.t, color: path === "Ver/Color" ? DEMO.accents[entry.t] : null, run: () => { set(entry.t); drawTransport(); } };
      }
      if (entry.c) return { ...item, check: true, on: CHECK[here][0](), run: () => CHECK[here][1](!CHECK[here][0]()) };
      return { ...item, run: RUN[here] };
    });
  }
  const menuAt = (...names) => {
    const top = DEMO.menu.find((entry) => entry.t === names[0]);
    return names[1] ? build(top.m.find((entry) => entry.t === names[1]).m, names.join("/")) : build(top.m, names[0]);
  };

  let hover = 0;
  function closeMenus(from = 0) {
    clearTimeout(hover);
    [...win.querySelectorAll(".pop")].slice(from).forEach((pop) => pop.remove());
    if (!from) menuBar.querySelectorAll("[aria-expanded]").forEach((button) => button.setAttribute("aria-expanded", "false"));
  }
  /** Abre un menú junto a un botón, donde se hizo clic o al lado de la opción que lo contiene. */
  function popup(items, origin, above = false, depth = 0) {
    if (origin instanceof Event) { origin.preventDefault(); origin.stopPropagation(); }
    closeMenus(depth);
    const pop = el("div", { class: "pop", role: "menu" }, items.map((item) => {
      if (!item.text) return el("hr", {});
      const button = el("button", {
        type: "button", role: item.radio ? "menuitemradio" : item.check ? "menuitemcheckbox" : "menuitem", class: item.radio ? "radio" : item.check ? "check" : "",
        "aria-checked": item.radio || item.check ? String(Boolean(item.on)) : null, disabled: Boolean(item.off), "aria-haspopup": item.menu ? "menu" : null,
        onclick: () => { if (item.menu) return popup(item.menu(), button, false, depth + 1); closeMenus(); win.focus({ preventScroll: true }); item.run?.(); },
        onpointerenter: (event) => { // con un respiro: así se puede ir en diagonal hasta el submenú
          clearTimeout(hover);
          const open = win.querySelectorAll(".pop")[depth + 1];
          if (event.pointerType !== "mouse" || open?.owner === button) return;
          hover = setTimeout(() => { if (!pop.isConnected) return; if (item.menu) popup(item.menu(), button, false, depth + 1); else closeMenus(depth + 1); }, open ? 260 : 60);
        },
      }, item.color && el("i", { style: `background:${item.color}` }), el("span", {}, item.text), item.key && el("kbd", {}, keyName(item.key)), item.menu && el("b", {}, "›"));
      return button;
    }));
    pop.owner = origin;
    win.append(pop);
    const area = win.getBoundingClientRect();
    const size = pop.getBoundingClientRect();
    const near = origin instanceof Event ? { left: origin.clientX, right: origin.clientX, top: origin.clientY, bottom: origin.clientY } : origin.getBoundingClientRect();
    let [x, y] = depth ? [near.right - 2, near.top - 5] : [near.left, above ? near.top - size.height - 4 : near.bottom];
    if (depth && x + size.width > area.right - 4) x = near.left - size.width + 2;
    pop.style.left = `${Math.max(4, Math.min(x - area.left, area.width - size.width - 4))}px`;
    pop.style.top = `${Math.max(4, Math.min(y - area.top, area.height - size.height - 4))}px`;
    return pop;
  }
  const keyName = (key) => (ENGLISH ? key : key.replace("Shift", "Mayús").replace("Space", "Espacio").replace("Left", "Izquierda").replace("Right", "Derecha").replace("Up", "Arriba").replace("Down", "Abajo"));
  menuBar.append(
    el("button", { type: "button", class: "burger", "aria-label": T("Biblioteca"), onclick: () => win.classList.toggle("side-open") }, "☰"),
    ...DEMO.menu.map((entry) => {
      const open = () => { popup(menuAt(entry.t), button); button.setAttribute("aria-expanded", "true"); };
      const button = el("button", { type: "button", role: "menuitem", "aria-haspopup": "menu", "aria-expanded": "false",
        onclick: () => (button.getAttribute("aria-expanded") === "true" ? closeMenus() : open()),
        onpointerenter: (event) => { if (event.pointerType === "mouse" && menuBar.querySelector('[aria-expanded="true"]') && button.getAttribute("aria-expanded") !== "true") open(); } }, T(entry.t));
      return button;
    }));
  document.addEventListener("pointerdown", (event) => { if (!event.target.closest?.(".pop, .win-menu [aria-expanded]")) closeMenus(); });

  // ---------- Ventanas pequeñas ----------

  function box(text, inside, actions = [[T("Cerrar")]], wide = false) {
    const close = () => { panel.remove(); win.focus({ preventScroll: true }); };
    win.querySelectorAll(".box").forEach((other) => other.remove());
    const panel = el("div", { class: wide ? "box wide" : "box", role: "dialog", "aria-label": text },
      el("div", { class: "box-title" }, text, el("button", { type: "button", "aria-label": T("Cerrar"), onclick: close }, "✕")),
      el("div", { class: "box-body" }, inside, actions.length > 0 && el("div", { class: "box-actions" }, actions.map(([caption, run]) => el("button", { type: "button", class: "push", onclick: () => { close(); run?.(); } }, caption)))));
    win.append(panel);
    (panel.querySelector(".box-body input, .box-body select") ?? panel.querySelector("button")).focus({ preventScroll: true });
    return panel;
  }
  function ask(text, question, value, done) {
    const field = el("input", { type: "text", class: "search", value });
    const accept = () => { if (field.value.trim()) done(field.value.trim()); };
    const panel = box(text, el("label", { class: "ask" }, question, field), [[T("Guardar"), accept], [T("Cancelar")]]);
    field.addEventListener("keydown", (event) => { if (event.key === "Enter") { panel.remove(); accept(); } });
  }
  const confirmBox = (text, yes, run) => box("Plaython", el("p", {}, text), [[yes, run], [T("Cancelar")]]);
  function editTags(track) {
    const fields = [["Título", "title"], ["Artista", "artist"], ["Álbum", "album"], ["Género", "genre"], ["Año", "year"]].map(([text, key]) => [key, el("input", { type: "text", class: "search", value: key === "title" ? name(track) : Sonido.named(String(track[key])) }), T(text)]);
    box(T("Editar información"), el("div", { class: "form" }, fields.map(([, field, text]) => el("label", {}, text, field))), [[T("Guardar"), () => {
      for (const [key, field] of fields) track[key] = key === "year" ? parseInt(field.value, 10) || track.year : field.value.trim() || track[key];
      drawView(); drawQueue(); drawTransport(); drawNow();
    }], [T("Cancelar")]]);
  }
  function openFolders() {
    const list = el("ul", { class: "folders" }, state.folders.map((folder) => el("li", {}, folder)));
    box(T("Carpetas de la biblioteca"), el("div", {}, el("p", {}, T("Quitar una carpeta no borra sus archivos.")), list), [[T("Añadir…"), onlyHere], [T("Cerrar")]]);
  }
  function openAdjust() {
    const rows = DEMO.adjust.map(([text, option, low, high, initial, divisor]) => {
      const show = (raw) => decimal(raw / divisor);
      const value = el("output", {}, show((state.adjust[option] ?? initial / divisor) * divisor));
      const range = slider({ min: low, max: high, value: Math.round((state.adjust[option] ?? initial / divisor) * divisor), "aria-label": T(text) });
      const change = () => { state.adjust[option] = range.value / divisor; value.textContent = show(range.value); drawNow(); };
      range.addEventListener("input", change);
      return { row: el("label", {}, T(text), range, value), reset: () => { range.value = initial; fill(range); change(); } };
    });
    const reset = el("button", { type: "button", class: "push", onclick: () => rows.forEach((row) => row.reset()) }, T("Restablecer"));
    box(T("Imagen y sincronía"), el("div", {}, el("div", { class: "form sliders" }, rows.map(({ row }) => row)), el("div", { class: "box-actions" }, reset)), []).classList.add("aside");
  }

  function openEqualizer() {
    const eq = Sonido.eq;
    if (eq.count === 10 && !eq.gains.some(Boolean)) Sonido.setGains(Array(31).fill(0), 31, DEMO.bands[31]); // como al abrir el programa
    const signed = (value) => decimal((value > 0 ? "+" : value < 0 ? "−" : "") + Math.abs(value));
    const curve = el("canvas", { class: "curve", title: T("Arrastra para dibujar la curva") });
    const bands = el("div", { class: "faders" });
    const on = el("input", { type: "checkbox", onchange: () => { eq.on = on.checked; Sonido.showGains(); } });
    const auto = el("input", { type: "checkbox", onchange: () => { eq.auto = auto.checked; Sonido.showGains(); } });
    const lower = el("small", {});
    const presets = el("select", { "aria-label": T("Ajuste"), onchange: () => {
      const saved = state.presets[presets.value] ?? DEMO.presets[presets.value];
      if (saved) Sonido.setGains(Sonido.convert(saved, saved.length === 10 ? DEMO.bands[10] : DEMO.bands[saved.length], eq.freqs), eq.count, eq.freqs);
    } });
    const counts = el("select", { "aria-label": T("Cantidad de bandas"), onchange: () => {
      const to = DEMO.bands[counts.value];
      Sonido.setGains(Sonido.convert(eq.gains, eq.freqs, to), to.length, to);
    } }, Object.keys(DEMO.bands).reverse().map((n) => el("option", { value: n }, T("{count} bandas", { count: n }))));
    const fader = (text, value, change) => {
      const number = el("b", {}, signed(value));
      const range = el("input", { type: "range", min: -12, max: 12, step: 0.5, value, class: "fader", "aria-label": text, ondblclick: () => change(0), oninput: () => change(Number(range.value)) });
      return { node: el("div", {}, number, range, el("small", {}, text)), set: (now) => { range.value = now; range.style.setProperty("--low", `${50 + Math.min(0, now) / 0.24}%`); range.style.setProperty("--high", `${50 + Math.max(0, now) / 0.24}%`); number.textContent = signed(now); } };
    };
    const preamp = fader("dB", eq.preamp, (value) => { eq.preamp = value; Sonido.showGains(); });
    const change = (i, value) => { eq.gains[i] = value; Sonido.showGains(); };
    let faders = [];
    const save = el("button", { type: "button", class: "push", title: T("Guarda esta curva con un nombre"), onclick: () => ask(T("Guardar ajuste"), T("Nombre:"), "", (value) => { state.presets[value] = [...eq.gains]; openEqualizer(); }) }, T("Guardar…"));
    const reset = el("button", { type: "button", class: "push", title: T("Todas las bandas y el preamplificador a cero"), onclick: () => { eq.preamp = 0; Sonido.setGains(Array(eq.count).fill(0), eq.count, eq.freqs); } }, T("Restablecer"));
    const panel = box(T("Ecualizador"), el("div", { class: "equalizer" },
      el("div", { class: "eq-top" }, el("label", { class: "tick", title: T("Apágalo y enciéndelo para comparar con el sonido original") }, on, T("Activado")), presets, save, el("span", { class: "grow" }), counts, reset),
      el("div", { class: "eq-main" }, el("div", { class: "faders pre" }, el("small", {}, T("Preamp")), preamp.node), el("div", { class: "eq-right" }, curve, bands)),
      el("div", { class: "eq-top" }, el("label", { class: "tick", title: T("Baja el volumen justo lo que sube la curva") }, auto, T("Evitar distorsión")), lower, el("span", { class: "grow" }), el("small", { class: "tip" }, T("Doble clic en un control: a cero")))), [], true);

    function draw() {
      if (!panel.isConnected) return document.removeEventListener("sonido", refresh);
      if (faders.length !== eq.count) {
        faders = eq.freqs.map((frequency, i) => fader(decimal(frequency >= 1000 ? `${frequency / 1000}k` : frequency), 0, (value) => change(i, value)));
        bands.replaceChildren(...faders.map(({ node }) => node));
        bands.style.setProperty("--count", eq.count);
      }
      faders.forEach((item, i) => item.set(eq.gains[i]));
      preamp.set(eq.preamp);
      on.checked = eq.on;
      auto.checked = eq.auto;
      counts.value = eq.count;
      const all = { ...DEMO.presets, ...state.presets };
      const same = Object.keys(all).find((key) => String(Sonido.convert(all[key], DEMO.bands[all[key].length], eq.freqs)) === String(eq.gains));
      presets.replaceChildren(!same && el("option", { value: "" }, T("Personalizado")), ...Object.keys(all).map((key) => el("option", { value: key }, T(key))));
      if (!same) presets.prepend(presets.options[0]);
      presets.value = same ?? "";
      lower.textContent = T("Volumen previo: {gain} dB", { gain: signed(Math.round((eq.preamp - (eq.auto ? Math.max(0, ...eq.gains) : 0)) * 10) / 10) });
      const { context: c, width: w, height: h } = prepare(curve);
      const style = getComputedStyle(win);
      const [line, accent, muted] = ["--line", "--accent", "--muted"].map((key) => style.getPropertyValue(key));
      const y = (gain) => h / 2 - (gain / 15) * (h / 2);
      c.strokeStyle = line; c.fillStyle = muted; c.font = "11px Onest, sans-serif"; c.lineWidth = 1;
      for (const gain of [12, 6, 0, -6, -12]) { c.globalAlpha = gain ? 0.5 : 1; c.beginPath(); c.moveTo(0, y(gain)); c.lineTo(w, y(gain)); c.stroke(); c.globalAlpha = 1; c.fillText(`${signed(gain)}${gain === 12 ? " dB" : ""}`, 5, y(gain) - 3); }
      const points = eq.gains.map((gain, i) => [((i + 0.5) / eq.count) * w, y(eq.on ? gain : 0)]);
      c.beginPath(); c.moveTo(0, points[0][1]);
      points.forEach(([x, top], i) => { const [px, py] = points[i - 1] ?? [0, points[0][1]]; c.bezierCurveTo((px + x) / 2, py, (px + x) / 2, top, x, top); });
      c.lineTo(w, points.at(-1)[1]);
      c.strokeStyle = accent; c.lineWidth = 2; c.stroke();
      c.lineTo(w, y(0)); c.lineTo(0, y(0)); c.globalAlpha = 0.16; c.fillStyle = accent; c.fill(); c.globalAlpha = 1;
      c.fillStyle = style.getPropertyValue("--base");
      for (const [x, top] of points) { c.beginPath(); c.arc(x, top, 3, 0, 7); c.fill(); c.stroke(); }
    }
    const refresh = (event) => { if (!event || event.detail === "equalizer") draw(); };
    const paint = (event) => {
      if (!event.buttons) return;
      const area = curve.getBoundingClientRect();
      const i = Math.min(eq.count - 1, Math.max(0, Math.floor(((event.clientX - area.left) / area.width) * eq.count)));
      change(i, Math.max(-12, Math.min(12, Math.round((0.5 - (event.clientY - area.top) / area.height) * 30 * 2) / 2)));
    };
    curve.addEventListener("pointerdown", (event) => { curve.setPointerCapture(event.pointerId); paint(event); });
    curve.addEventListener("pointermove", paint);
    document.addEventListener("sonido", refresh);
    draw();
  }

  // ---------- Teclado: los atajos del programa, menos los que son del navegador ----------

  const BROWSER = ["Ctrl+O", "Ctrl+Shift+O", "Ctrl+U", "F5", "Ctrl+N", "Ctrl+S", "Ctrl+Q", "Ctrl+R", "Ctrl+P", "Ctrl+J", "Ctrl+L", "F11"];
  const SHORTCUTS = {};
  (function collect(entries, path) {
    for (const entry of entries) {
      const here = path ? `${path}/${entry.t}` : entry.t;
      for (const key of entry.k ?? []) if (!BROWSER.includes(key)) SHORTCUTS[key.toLowerCase()] = CHECK[here] ? () => CHECK[here][1](!CHECK[here][0]()) : RUN[here];
      if (entry.m) collect(entry.m, here);
    }
  })(DEMO.menu, "");
  win.addEventListener("keydown", (event) => {
    const typing = event.target.matches('input[type="text"], input[type="search"], select');
    if (event.key === "Escape") {
      if (win.querySelector(".pop")) closeMenus();
      else if (win.querySelector(".box")) win.querySelector(".box").remove();
      else if (isFull()) leaveFull();
      else if (state.mode !== "normal") setMode("normal");
      return;
    }
    const pop = event.target.closest(".pop");
    if (pop && ["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const options = [...pop.querySelectorAll("button:not(:disabled)")];
      return options[(options.indexOf(event.target) + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length].focus();
    }
    if (typing || event.altKey || event.metaKey) return;
    if (event.key === " " && event.target.matches("button, [type=checkbox]")) return event.stopPropagation();
    if (event.target.matches('[type="range"]') && event.key.startsWith("Arrow")) return;
    const key = [event.ctrlKey && "ctrl", event.shiftKey && "shift", event.key === " " ? "space" : event.key.toLowerCase().replace("arrow", "")].filter(Boolean).join("+");
    const run = SHORTCUTS[key];
    if (!run) return;
    event.preventDefault();
    event.stopPropagation();
    run();
  });

  // ---------- Al día con lo que suena ----------

  let lastTrack = null;
  document.addEventListener("sonido", ({ detail }) => {
    if (detail === "volume") drawVolume();
    if (detail === "theme" && !state.theme) applyTheme();
    if (detail === "track" && now().track !== lastTrack) {
      lastTrack = now().track;
      state.loop = null;
      state.random = -1;
      if (now().playing) lastTrack.plays += 1;
      if (now().playing && lastTrack.kind === "video") showNow();
    }
    if (["state", "track"].includes(detail)) { drawQueue(); drawNow(); if (!state.now) markPlaying(); }
    if (detail === "state" && !now().active && lastTrack?.kind === "video") drawNow();
    drawTransport();
    drawTime();
  });
  const markPlaying = () => { if (content.querySelector("table")) { const top = content.scrollTop; drawView(); content.scrollTop = top; } };

  let seen = false;
  let last = 0;
  function tick(at) {
    if (!seen) return;
    requestAnimationFrame(tick);
    if (at - last < 30) return;
    last = at;
    const { playing, active } = now();
    if (active) drawTime();
    if (playing && state.loop?.length === 2 && Sonido.position() >= state.loop[1]) Sonido.seekTo(state.loop[0]);
    if (state.mode === "mini") return;
    if (videoVisible()) drawVideo();
    else if (state.now && state.visual && active) drawVisual();
  }
  new IntersectionObserver(([entry]) => {
    const was = seen;
    seen = entry.isIntersecting;
    if (seen && !was) requestAnimationFrame(tick);
  }).observe(root);

  // Sugerencias debajo de la ventana
  const TRY = {
    video: () => playTracks(library.filter((track) => track.kind === "video")),
    equalizer: () => openEqualizer(),
    visual: () => { if (!now().active || isVideo()) playTracks(audio.slice(0, 4), 1); cycleVisual(state.visual ? 1 : 0); showNow(); },
    theme: () => { const names = Object.keys(DEMO.themes); state.theme = names[(names.indexOf(state.shownTheme) + 1) % names.length]; applyTheme(); },
    floating: () => { if (state.mode !== "floating" && !isVideo()) TRY.video(); setMode(state.mode === "floating" ? "normal" : "floating"); },
  };
  for (const button of document.querySelectorAll("[data-try]")) button.addEventListener("click", () => TRY[button.dataset.try]());

  syncQueue(0);
  root.dataset.mode = "normal";
  applyTheme();
  drawPages();
  drawView();
  drawQueue();
  drawVolume();
  drawTransport();
}
