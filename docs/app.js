"use strict";

// ---------- Música de demostración: dos temas grabados y otros generados nota a nota con Web Audio ----------

// Textos que cambian solos, en el idioma de la página
const ENGLISH = document.documentElement.lang === "en";
const TEXT = ENGLISH
  ? { pause: "Pause", loading: "Loading…", start: "Hit play", pausing: "Pause", play: "Play", seconds: "seconds", gapless: "Gapless", copied: "Copied", press: "Press Ctrl+C", copy: "Copy", made: "Made in your browser" }
  : { pause: "Pausa", loading: "Cargando…", start: "Dale al play", pausing: "Pausar", play: "Reproducir", seconds: "segundos", gapless: "Sin pausas", copied: "Copiado", press: "Pulsa Ctrl+C", copy: "Copiar", made: "Creado en tu navegador" };
const NAMES = ENGLISH
  ? { Plano: "Flat", "Clásica": "Classical", "Electrónica": "Electronic", Graves: "Bass", Voz: "Vocal", Leyenda: "Legend", "Neón": "Neon", Amanecer: "Sunrise", Autopista: "Highway" }
  : {};
const named = (text) => NAMES[text] || text;

const BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
const PRESETS = {
  Plano: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
  Rock: [5, 4, 2, 0, -1, -1, 1, 3, 4, 5],
  Pop: [-1, 1, 3, 4, 3, 1, 0, -1, -1, -1],
  Jazz: [3, 2, 1, 2, -1, -1, 0, 1, 2, 3],
  "Clásica": [4, 3, 2, 1, 0, 0, 0, 2, 3, 4],
  "Electrónica": [5, 4, 1, 0, -2, 1, 0, 1, 4, 5],
  Graves: [7, 6, 5, 3, 1, 0, 0, 0, 0, 0],
  Voz: [-3, -2, 0, 2, 4, 4, 3, 2, 0, -1],
};
const here = (file) => new URL(file, document.currentScript.src);
// Los temas propios; la partitura de Leyenda está en empaquetado/leyenda.mid
const TRACKS = [
  { title: "Leyenda", artist: "Oldtheone", length: 115, file: here("leyenda.mp3"), level: 1 },
  { title: "Neón", artist: "Oldtheone", length: 99, file: here("neon.mp3"), level: 0.7 },
  { title: "Amanecer", length: 32, bpm: 120, chords: [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 67]], lead: [0, 2, 3, 1, 2, 3, 1, 2], wave: "triangle", kick: [0, 4, 8, 12] },
  { title: "Autopista", length: 32, bpm: 105, chords: [[50, 57, 60, 65], [58, 62, 65, 69], [53, 57, 60, 67], [48, 52, 55, 62]], lead: [3, 1, 0, 1, 2, 1, 0, 2], wave: "square", kick: [0, 6, 10] },
];

const $ = (id) => document.getElementById(id);
const hertz = (note) => 440 * 2 ** ((note - 69) / 12);
const calm = matchMedia("(prefers-reduced-motion: reduce)");

let audio, input, cross, preamp, filters, analyser, master, noise, sides;
let decks = []; // la última es la que suena; las demás se están apagando
let playing = false;
let loading = false;
let current = 0;
let offset = 0; // posición guardada mientras no suena
let queue = TRACKS; // la simulación del programa pone aquí la suya
let following = () => (current + 1) % queue.length; // qué sigue; -1 si no sigue nada
let rate = 1; // velocidad
let level = 60; // volumen, de 0 a 200
let muted = false;
const eq = { on: true, count: 10, freqs: BANDS, gains: [...PRESETS.Plano], preamp: 0, auto: true };
const changed = (what) => document.dispatchEvent(new CustomEvent("sonido", { detail: what }));

function setup() {
  audio = new (window.AudioContext || window.webkitAudioContext)();
  input = audio.createGain();
  preamp = audio.createGain();
  analyser = new AnalyserNode(audio, { fftSize: 4096, smoothingTimeConstant: 0.78 });
  master = audio.createGain();
  const limiter = new DynamicsCompressorNode(audio, { threshold: -10 });
  input.connect(preamp);
  analyser.connect(master).connect(limiter).connect(audio.destination);
  // Auriculares: cada oído oye también el otro lado, un poco más tarde y más apagado
  cross = new GainNode(audio, { gain: 0 });
  const split = new ChannelSplitterNode(audio, { numberOfOutputs: 2 });
  const merge = new ChannelMergerNode(audio, { numberOfInputs: 2 });
  const late = new DelayNode(audio, { delayTime: 0.0005 });
  const stereo = new GainNode(audio, { channelCount: 2, channelCountMode: "explicit" });
  input.connect(stereo).connect(late).connect(new BiquadFilterNode(audio, { type: "lowpass", frequency: 1300 })).connect(split);
  split.connect(merge, 0, 1);
  split.connect(merge, 1, 0);
  merge.connect(cross).connect(preamp);
  // Cada lado por separado, para el osciloscopio
  const both = new ChannelSplitterNode(audio, { numberOfOutputs: 2 });
  analyser.connect(new GainNode(audio, { channelCount: 2, channelCountMode: "explicit" })).connect(both);
  sides = [0, 1].map((side) => {
    const node = new AnalyserNode(audio, { fftSize: 1024 });
    both.connect(node, side);
    return node;
  });
  noise = audio.createBuffer(1, audio.sampleRate / 4, audio.sampleRate);
  noise.getChannelData(0).forEach((_, i, data) => { data[i] = Math.random() * 2 - 1; });
  applyEqualizer();
  applyVolume();
  setInterval(schedule, 50);
}

function tone(out, type, frequency, at, length, level, cutoff) {
  const osc = new OscillatorNode(audio, { type, frequency });
  const filter = new BiquadFilterNode(audio, { type: "lowpass", frequency: cutoff });
  const gain = audio.createGain();
  gain.gain.setValueAtTime(0, at);
  gain.gain.linearRampToValueAtTime(level, at + Math.min(0.02, length / 4));
  gain.gain.exponentialRampToValueAtTime(0.0001, at + length);
  osc.connect(filter).connect(gain).connect(out);
  osc.start(at);
  osc.stop(at + length);
  return osc;
}

function hit(out, at, level, length, frequency) {
  const source = new AudioBufferSourceNode(audio, { buffer: noise });
  const filter = new BiquadFilterNode(audio, { type: "highpass", frequency });
  const gain = audio.createGain();
  gain.gain.setValueAtTime(level, at);
  gain.gain.exponentialRampToValueAtTime(0.0001, at + length);
  source.connect(filter).connect(gain).connect(out);
  source.start(at);
  source.stop(at + length);
}

/** A otra velocidad, los temas grabados van en trocitos solapados: así no cambia el tono. */
const GRAIN = 0.07;
function playGrain(deck, step, at) {
  const from = step * GRAIN * deck.rate;
  if (from >= deck.track.buffer.duration) return;
  const source = new AudioBufferSourceNode(audio, { buffer: deck.track.buffer });
  const gain = new GainNode(audio, { gain: 0 });
  gain.gain.setValueAtTime(0, at);
  gain.gain.linearRampToValueAtTime(1, at + GRAIN);
  gain.gain.linearRampToValueAtTime(0, at + GRAIN * 2);
  source.connect(gain).connect(deck.gain);
  source.start(at, from, GRAIN * 2);
}

function playStep(deck, step, at) {
  if (deck.track.file) return playGrain(deck, step, at);
  const { track, gain: out, sixteenth } = deck;
  const inBar = step % 16;
  const bar = Math.floor(step / 16);
  const chord = track.chords[bar % 4];
  if (track.kick.includes(inBar)) {
    tone(out, "sine", 130, at, 0.32, 0.75, 2000).frequency.exponentialRampToValueAtTime(42, at + 0.12);
  }
  if (track.soft) { // de fondo para los vídeos: solo acordes y unas notas sueltas
    if (inBar === 0) for (const note of chord) tone(out, "triangle", hertz(note), at, sixteenth * 18, 0.09, 1100);
    if (inBar % 8 === 4) tone(out, "sine", hertz(chord[track.lead[(inBar / 4 + bar) % 8]] + 12), at, sixteenth * 7, 0.1, 2400);
    return;
  }
  if (inBar === 4 || inBar === 12) hit(out, at, 0.22, 0.16, 1800);
  if (inBar % 2 === 0) hit(out, at, inBar % 4 ? 0.13 : 0.06, 0.05, 7500);
  if (inBar % 4 === 2 || inBar === 0) tone(out, "sawtooth", hertz(chord[0] - 24), at, sixteenth * 2, 0.32, 420);
  if (inBar === 0) for (const note of chord) tone(out, "sawtooth", hertz(note), at, sixteenth * 16, 0.045, 1500);
  if (inBar % 2 === 0) {
    const note = chord[track.lead[(inBar / 2 + bar) % 8]] + 12 * (bar % 2 ? 2 : 1);
    tone(out, track.wave, hertz(note), at, sixteenth * 3, track.wave === "square" ? 0.05 : 0.14, 3600);
  }
}

const duration = () => queue[current].length;
const ready = (track) => !track.file || track.buffer;

// El tema de orquesta se descarga solo si alguien lo va a escuchar
function load(track) {
  if (!track.file || track.buffer) return Promise.resolve();
  track.request ??= fetch(track.file)
    .then((answer) => (answer.ok ? answer.arrayBuffer() : Promise.reject(new Error(answer.statusText))))
    .then((data) => audio.decodeAudioData(data))
    .then((buffer) => { track.buffer = buffer; })
    .finally(() => { track.request = null; });
  return track.request;
}

function startDeck(index, position, fade) {
  const now = audio.currentTime + 0.05;
  const track = queue[index];
  const gain = audio.createGain();
  const trim = new GainNode(audio, { gain: track.level ?? 1 });
  gain.connect(trim).connect(input);
  const whole = track.file && rate === 1;
  const sixteenth = whole ? 0 : track.file ? GRAIN : 15 / track.bpm / rate;
  const deck = { track, gain, trim, rate, start: now - position / rate, step: sixteenth && Math.ceil(position / rate / sixteenth), sixteenth };
  if (whole) {
    deck.source = new AudioBufferSourceNode(audio, { buffer: track.buffer });
    deck.source.connect(gain);
    deck.source.start(now, position);
  }
  for (const old of decks) {
    old.gain.gain.cancelScheduledValues(0);
    if (fade) {
      old.gain.gain.setValueCurveAtTime(curve(Math.cos), now, fade);
      old.until = now + fade;
    } else {
      old.gain.gain.setTargetAtTime(0, now, 0.01);
      old.until = now;
    }
  }
  if (fade) gain.gain.setValueCurveAtTime(curve(Math.sin), now, fade);
  decks.push(deck);
  current = index;
  showTrack();
  if (queue[following()]) load(queue[following()]).catch(() => {});
}

const curve = (shape) => Float32Array.from({ length: 64 }, (_, i) => Math.max(0, shape((i / 63) * (Math.PI / 2))));

function schedule() {
  if (!playing) return;
  const horizon = audio.currentTime + 0.25;
  const active = decks[decks.length - 1];
  const fade = Number($("fade").value);
  // La siguiente entra justo al final o, con fundido, unos segundos antes.
  const left = (duration() - position()) / active.rate;
  const next = following();
  if (next >= 0 && ready(queue[next]) ? left <= fade + 0.05 : left <= 0.05) {
    if (next < 0) return stopPlayback();
    if (!ready(queue[next])) return void play(next, 0);
    startDeck(next, queue[next].saved?.() ?? 0, fade);
  }
  for (const deck of decks) {
    if (deck.source) continue;
    const end = Math.min(deck.until ?? Infinity, deck.start + deck.track.length / deck.rate);
    for (let at; (at = deck.start + deck.step * deck.sixteenth) < horizon && at < end; deck.step++) {
      playStep(deck, deck.step, Math.max(at, audio.currentTime));
    }
  }
  decks = decks.filter((deck) => {
    const alive = !(deck.until < audio.currentTime - 1);
    if (!alive) silence(deck);
    return alive;
  });
  if (active !== decks[decks.length - 1]) drawWaves();
}

function position() {
  const deck = decks[decks.length - 1];
  return deck ? Math.max(0, Math.min(duration(), (audio.currentTime - deck.start) * deck.rate)) : offset;
}

// ---------- Controles ----------

function silence(deck) {
  deck.source?.stop();
  deck.trim.disconnect();
}

function clearDecks() {
  for (const deck of decks) {
    deck.gain.gain.cancelScheduledValues(0);
    deck.gain.gain.value = 0;
    silence(deck);
  }
  decks = [];
}

let request = 0; // solo cuenta la última orden mientras algo se descarga

async function play(index = current, from = null, also = null) {
  if (!audio) setup();
  const turn = (request += 1);
  loading = false;
  await audio.resume();
  const needed = [queue[index], also].filter((track) => track && !ready(track));
  if (needed.length) {
    if (playing) await pausePlayback();
    clearDecks();
    offset = from ?? offset;
    current = index;
    loading = true;
    showTrack();
    showState();
    try {
      await Promise.all(needed.map(load));
    } catch {
      if (!ready(queue[index])) { // sin conexión: una que no necesite descarga
        index = queue.findIndex(ready);
        if (index < 0) { queue = TRACKS; index = TRACKS.findIndex(ready); }
        from = 0;
      }
    }
    if (turn !== request) return;
    loading = false;
    from ??= offset;
    await audio.resume();
  }
  playing = true;
  if (from !== null || !decks.length) startDeck(index, from ?? offset, 0);
  schedule();
  showState();
}

function cancelLoading() {
  if (!loading) return;
  request += 1;
  loading = false;
  showState();
}

async function pausePlayback() {
  cancelLoading();
  if (!playing) return;
  playing = false;
  showState();
  await audio.suspend(); // congela también las notas ya programadas
}

function stopPlayback() {
  if (!audio) return;
  cancelLoading();
  playing = false;
  clearDecks();
  offset = 0;
  showState();
  showTime();
}

function change(step) {
  const index = (current + step + queue.length) % queue.length;
  if (playing || loading) play(index, 0);
  else {
    clearDecks();
    offset = 0;
    current = index;
    showTrack();
    showTime();
  }
}

const actions = {
  toggle: () => (playing || loading ? pausePlayback() : play()),
  play: () => play(),
  pause: pausePlayback,
  stop: stopPlayback,
  next: () => change(1),
  previous: () => (position() > 5 && playing ? play(current, 0) : change(-1)),
};
const KEYS = { z: "previous", x: "play", c: "pause", v: "stop", b: "next" };

function showState() {
  for (const button of document.querySelectorAll('[data-do="toggle"]')) {
    button.querySelector("use").setAttribute("href", playing ? "#i-pause" : "#i-play");
    const label = button.querySelector("[data-label]");
    if (label) label.textContent = loading ? TEXT.loading : playing ? TEXT.pause : TEXT.start;
    else button.setAttribute("aria-label", loading ? TEXT.loading : playing ? TEXT.pausing : TEXT.play);
  }
  requestDraw();
  changed("state");
}

const coverOf = (text) => {
  const hue = [...text].reduce((sum, letter) => sum + letter.codePointAt(0) * 7, 0) % 360;
  return `linear-gradient(135deg, hsl(${hue} 34% 38%), hsl(${(hue + 40) % 360} 46% 19%))`;
};

function showTrack() {
  const track = queue[current];
  $("title").textContent = named(track.title);
  $("artist").textContent = track.artist ?? TEXT.made;
  $("cover").textContent = named(track.title)[0];
  $("cover").style.background = coverOf(named(track.album ?? track.title));
  changed("track");
}

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
let seeking = false;

function showTime() {
  const now = position();
  $("time").textContent = `${clock(now)} / ${clock(duration())}`;
  if (!seeking) {
    $("seek").value = (now / duration()) * 1000;
    fill($("seek"));
  }
}

function fill(range) {
  const { min, max, value } = range;
  range.style.setProperty("--fill", `${((value - min) / (max - min)) * 100}%`);
}

function applyVolume() {
  if (master) master.gain.setTargetAtTime(muted ? 0 : (level / 100) ** 2, audio.currentTime, 0.02);
}

function setVolume(value) {
  level = value;
  $("volume").value = Math.min(100, value);
  fill($("volume"));
  applyVolume();
  changed("volume");
}

function applyEqualizer() {
  if (audio) {
    if (filters?.length !== eq.count) {
      preamp.disconnect();
      filters?.forEach((filter) => filter.disconnect());
      filters = eq.freqs.map((frequency) => new BiquadFilterNode(audio, { type: "peaking", frequency, Q: { 10: 1.4, 15: 2.1, 31: 4.3 }[eq.count] }));
      [preamp, ...filters, analyser].reduce((from, to) => from.connect(to));
    }
    const lower = eq.auto ? Math.max(0, ...eq.gains) : 0;
    preamp.gain.setTargetAtTime(eq.on ? 10 ** ((eq.preamp - lower) / 20) : 1, audio.currentTime, 0.02);
    filters.forEach((filter, i) => filter.gain.setTargetAtTime(eq.on ? eq.gains[i] : 0, audio.currentTime, 0.02));
  }
  changed("equalizer");
}

/** La misma curva con otra cantidad de bandas. */
function convert(gains, from, to) {
  if (from === to) return [...gains];
  return to.map((frequency) => {
    const after = from.findIndex((other) => other >= frequency);
    if (after < 1) return gains[after < 0 ? gains.length - 1 : 0];
    const part = Math.log2(frequency / from[after - 1]) / Math.log2(from[after] / from[after - 1]);
    return Math.round((gains[after - 1] + (gains[after] - gains[after - 1]) * part) * 2) / 2;
  });
}

// ---------- Ecualizador ----------

const bandInputs = BANDS.map((frequency, i) => {
  const name = frequency >= 1000 ? `${frequency / 1000}k` : String(frequency);
  const label = document.createElement("label");
  label.innerHTML = `<b>0</b><span class="track"><input type="range" min="-12" max="12" value="0" aria-label="${name} Hz"></span>${name}`;
  $("bands").append(label);
  const range = label.querySelector("input");
  range.addEventListener("input", () => {
    const gains = convert(eq.gains, eq.freqs, BANDS);
    gains[i] = Number(range.value);
    setGains(gains);
  });
  return range;
});
for (const name of Object.keys(PRESETS)) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = named(name);
  button.dataset.preset = name;
  button.addEventListener("click", () => setGains([...PRESETS[name]]));
  $("presets").append(button);
}

function setGains(gains, count = 10, freqs = BANDS) {
  Object.assign(eq, { on: true, gains, count, freqs });
  showGains();
}

function showGains() {
  const gains = eq.on ? convert(eq.gains, eq.freqs, BANDS) : [...PRESETS.Plano];
  bandInputs.forEach((range, i) => {
    range.value = gains[i];
    fill(range);
    range.closest("label").querySelector("b").textContent = (gains[i] > 0 ? "+" : "") + gains[i];
  });
  for (const button of $("presets").children) {
    button.setAttribute("aria-pressed", String(PRESETS[button.dataset.preset]) === String(gains));
  }
  applyEqualizer();
}

// ---------- Dibujo ----------

function prepare(canvas) {
  const ratio = Math.min(devicePixelRatio || 1, 2);
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (canvas.width !== Math.round(width * ratio)) canvas.width = Math.round(width * ratio);
  if (canvas.height !== Math.round(height * ratio)) canvas.height = Math.round(height * ratio);
  const context = canvas.getContext("2d");
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  return { context, width, height };
}
const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

const spectrum = $("spectrum");
let heights = [];
let peaks = [];
let frame = 0;
let visible = true;
const bins = new Uint8Array(2048);

function drawSpectrum(time) {
  const { context, width, height } = prepare(spectrum);
  const step = width < 700 ? 11 : 17;
  const count = Math.floor(width / step);
  if (playing) analyser.getByteFrequencyData(bins);
  const gradient = context.createLinearGradient(0, 0, 0, height);
  gradient.addColorStop(0, color("--second"));
  gradient.addColorStop(0.45, color("--accent"));
  gradient.addColorStop(1, color("--base"));
  context.fillStyle = gradient;
  for (let i = 0; i < count; i++) {
    const x = i / count;
    let target;
    if (playing) {
      const low = Math.floor(30 * 130 ** x / (audio.sampleRate / 4096));
      const high = Math.max(low + 1, Math.floor(30 * 130 ** ((i + 1) / count) / (audio.sampleRate / 4096)));
      let top = 0;
      for (let b = low; b < high && b < bins.length; b++) top = Math.max(top, bins[b]);
      target = (top / 255) ** 1.7 * (0.7 + 1.1 * x);
    } else {
      const t = calm.matches ? 0 : time / 1000;
      target = 0.14 + 0.42 * x + 0.13 * Math.sin(x * 9 + t * 0.8) + 0.1 * Math.sin(x * 31 - t * 1.3);
    }
    heights[i] = (heights[i] ?? target) + (target - (heights[i] ?? target)) * (playing ? 0.5 : 0.08);
    peaks[i] = Math.max(heights[i], (peaks[i] ?? 0) - 0.006);
    const bar = Math.max(3, Math.min(1, heights[i]) * height * 0.92);
    context.globalAlpha = 0.85;
    context.beginPath();
    context.roundRect(i * step + 2, height - bar, step - 5, bar, [3, 3, 0, 0]);
    context.fill();
    if (playing) context.fillRect(i * step + 2, height - Math.min(1, peaks[i]) * height * 0.92 - 7, step - 5, 3);
  }
}

function draw(time) {
  frame = 0;
  if (visible) drawSpectrum(time);
  if (playing) {
    showTime();
    drawWaves();
  }
  if (playing || (visible && !calm.matches)) requestDraw();
}
function requestDraw() {
  if (!frame) frame = requestAnimationFrame(draw);
}
new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; requestDraw(); }).observe(spectrum);

/** Las dos pistas como ondas, solapadas tanto como dure el fundido. */
function drawWaves() {
  const canvas = $("waves");
  const { context, width, height } = prepare(canvas);
  const fade = Number($("fade").value);
  const span = 26; // segundos que caben en el dibujo
  const middle = span / 2;
  const toX = (second) => (second / span) * width;
  const wave = (from, to, y, name, seed, gainAt) => {
    context.fillStyle = color(name);
    for (let x = toX(from); x < toX(to); x += 6) {
      const s = (x / width) * span;
      const shape = 0.35 + 0.65 * Math.abs(Math.sin(s * 3.1 + seed) * Math.cos(s * 1.3 + seed * 2) + 0.3 * Math.sin(s * 11 + seed));
      const size = Math.max(3, shape * gainAt(s) * height * 0.36);
      context.beginPath();
      context.roundRect(x, y - size / 2, 3.5, size, 2);
      context.fill();
    }
  };
  const begin = middle - fade / 2;
  const progress = (s) => (fade ? Math.min(1, Math.max(0, (s - begin) / fade)) : s >= middle ? 1 : 0);
  if (fade) {
    context.fillStyle = color("--accent");
    context.globalAlpha = 0.12;
    context.fillRect(toX(begin), 0, toX(fade), height);
    context.globalAlpha = 1;
  }
  wave(0, middle + fade / 2, height * 0.29, "--accent", 1, (s) => Math.cos((progress(s) * Math.PI) / 2));
  wave(begin, span, height * 0.71, "--second", 4, (s) => Math.sin((progress(s) * Math.PI) / 2) || 0);
  // Cabezal: solo cuando la canción que suena está cerca del cambio.
  if (playing) {
    const now = position();
    const fading = decks.length > 1 && decks[decks.length - 2].until > audio.currentTime;
    const at = now > duration() / 2 && !fading ? now - duration() + middle + fade / 2 : now + begin;
    if (rate === 1 && at > 0 && at < span) {
      context.fillStyle = color("--text");
      context.fillRect(toX(at) - 1, 0, 2, height);
    }
  }
}

// ---------- Eventos ----------

document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-do]");
  if (button) actions[button.dataset.do]();
});
document.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.altKey || event.metaKey || event.repeat) return;
  const key = event.key.toLowerCase();
  if (KEYS[key]) actions[KEYS[key]]();
  for (const cap of document.querySelectorAll("kbd")) if (cap.textContent.toLowerCase() === key) cap.classList.add("down");
});
document.addEventListener("keyup", () => {
  for (const cap of document.querySelectorAll("kbd.down")) cap.classList.remove("down");
});

for (const range of document.querySelectorAll('input[type="range"]')) {
  fill(range);
  range.addEventListener("input", () => fill(range));
}
$("volume").addEventListener("input", () => setVolume(Number($("volume").value)));
$("seek").addEventListener("input", () => { seeking = true; });
function seekTo(seconds) {
  const target = Math.min(Math.max(0, seconds), duration() - 0.5);
  if (playing) play(current, target);
  else {
    clearDecks();
    offset = target;
    showTime();
  }
  changed("seek");
}
$("seek").addEventListener("change", () => {
  seeking = false;
  seekTo(($("seek").value / 1000) * duration());
});
$("fade").addEventListener("input", () => {
  const seconds = Number($("fade").value);
  $("fade-value").textContent = seconds ? `${seconds} ${TEXT.seconds}` : TEXT.gapless;
  drawWaves();
  changed("fade");
});
$("hear-fade").addEventListener("click", () => play(current, duration() - Number($("fade").value) - 3, queue[following()]));

function setTheme(name) {
  document.documentElement.dataset.theme = name;
  $("shot").src = `${name}.webp`;
  for (const button of document.querySelectorAll("[data-theme-name]")) {
    button.setAttribute("aria-pressed", button.dataset.themeName === name);
  }
  document.querySelector('meta[name="theme-color"]').content = color("--panel");
  try { localStorage.setItem("tema", name); } catch { /* sin almacenamiento: no se recuerda */ }
  changed("theme");
  drawWaves();
  drawSpectrum(performance.now());
  requestDraw();
}
for (const button of document.querySelectorAll("[data-theme-name]")) {
  button.addEventListener("click", () => setTheme(button.dataset.themeName));
}

document.querySelectorAll("[data-copy]").forEach((button) => button.addEventListener("click", async () => {
  const command = button.parentElement.querySelector("code");
  try {
    await navigator.clipboard.writeText(command.textContent);
    button.textContent = TEXT.copied;
  } catch {
    getSelection().selectAllChildren(command); // sin permiso: lo deja seleccionado
    button.textContent = TEXT.press;
  }
  setTimeout(() => { button.textContent = TEXT.copy; }, 2000);
}));

addEventListener("resize", () => { drawWaves(); requestDraw(); });
let saved = null;
try { saved = localStorage.getItem("tema"); } catch { /* sin almacenamiento */ }
if (saved && document.querySelector(`[data-theme-name="${CSS.escape(saved)}"]`)) setTheme(saved);
showGains();
drawWaves();
requestDraw();

// Lo que usa la simulación del programa (demo.js)
const Sonido = {
  tracks: TRACKS, eq, convert, play, seekTo, setVolume, setGains, showGains, coverOf, named, clock, color,
  pause: pausePlayback,
  stop: stopPlayback,
  position,
  state: () => ({ track: queue[current], index: current, playing, loading, level, muted, rate, fade: Number($("fade").value), active: playing || loading || offset > 0 || decks.length > 0 }),
  setQueue(list, index, follow) { queue = list; current = index; following = follow; },
  reload(from) { clearDecks(); offset = from; showTrack(); showTime(); },
  setRate(value) { const now = position(); rate = value; if (playing) play(current, now); else if (decks.length) { clearDecks(); offset = now; } changed("rate"); },
  setMuted(on) { muted = on; applyVolume(); changed("volume"); },
  setSurround(on) { if (!audio) setup(); cross.gain.setTargetAtTime(on ? 0.45 : 0, audio.currentTime, 0.05); },
  setFade(seconds) { $("fade").value = seconds; fill($("fade")); $("fade").dispatchEvent(new Event("input")); },
  analysers: () => ({ analyser, sides }),
};

// ---------- Donar: quien llega por el enlace, también desde el programa, ya ve las opciones ----------

const openDonate = () => { if (location.hash === "#donar") document.querySelector(".donate").open = true; };
addEventListener("hashchange", openDonate);
document.addEventListener("click", (event) => { if (event.target.closest('a[href="#donar"]')) document.querySelector(".donate").open = true; });
openDonate();
