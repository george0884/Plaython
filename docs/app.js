"use strict";

// ---------- Música de demostración, generada nota a nota con Web Audio ----------

// Textos que cambian solos, en el idioma de la página
const ENGLISH = document.documentElement.lang === "en";
const TEXT = ENGLISH
  ? { pause: "Pause", start: "Hit play", pausing: "Pause", play: "Play", seconds: "seconds", gapless: "Gapless", copied: "Copied", press: "Press Ctrl+C", copy: "Copy" }
  : { pause: "Pausa", start: "Dale al play", pausing: "Pausar", play: "Reproducir", seconds: "segundos", gapless: "Sin pausas", copied: "Copiado", press: "Pulsa Ctrl+C", copy: "Copiar" };
const NAMES = ENGLISH
  ? { Plano: "Flat", "Clásica": "Classical", "Electrónica": "Electronic", Graves: "Bass", Voz: "Vocal", Amanecer: "Sunrise", Autopista: "Highway" }
  : {};
const named = (text) => NAMES[text] || text;

const LENGTH = 32; // segundos de cada pista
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
const TRACKS = [
  { title: "Amanecer", bpm: 120, chords: [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 67]], lead: [0, 2, 3, 1, 2, 3, 1, 2], wave: "triangle", kick: [0, 4, 8, 12] },
  { title: "Autopista", bpm: 105, chords: [[50, 57, 60, 65], [58, 62, 65, 69], [53, 57, 60, 67], [48, 52, 55, 62]], lead: [3, 1, 0, 1, 2, 1, 0, 2], wave: "square", kick: [0, 6, 10] },
];

const $ = (id) => document.getElementById(id);
const hertz = (note) => 440 * 2 ** ((note - 69) / 12);
const calm = matchMedia("(prefers-reduced-motion: reduce)");

let audio, input, preamp, filters, analyser, master, noise;
let decks = []; // la última es la que suena; las demás se están apagando
let playing = false;
let current = 0;
let offset = 0; // posición guardada mientras no suena
let gains = [...PRESETS.Plano];

function setup() {
  audio = new (window.AudioContext || window.webkitAudioContext)();
  input = audio.createGain();
  preamp = audio.createGain();
  analyser = new AnalyserNode(audio, { fftSize: 4096, smoothingTimeConstant: 0.78 });
  master = audio.createGain();
  filters = BANDS.map((frequency) => new BiquadFilterNode(audio, { type: "peaking", frequency, Q: 1.4 }));
  [input, preamp, ...filters, analyser, master, new DynamicsCompressorNode(audio, { threshold: -10 }), audio.destination]
    .reduce((from, to) => from.connect(to));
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

function playStep(deck, step, at) {
  const { track, gain: out } = deck;
  const sixteenth = 15 / track.bpm;
  const inBar = step % 16;
  const bar = Math.floor(step / 16);
  const chord = track.chords[bar % 4];
  if (track.kick.includes(inBar)) {
    tone(out, "sine", 130, at, 0.32, 0.75, 2000).frequency.exponentialRampToValueAtTime(42, at + 0.12);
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

function startDeck(index, position, fade) {
  const now = audio.currentTime + 0.05;
  const track = TRACKS[index];
  const gain = audio.createGain();
  gain.connect(input);
  const sixteenth = 15 / track.bpm;
  const deck = { track, gain, start: now - position, step: Math.ceil(position / sixteenth), sixteenth };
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
}

const curve = (shape) => Float32Array.from({ length: 64 }, (_, i) => Math.max(0, shape((i / 63) * (Math.PI / 2))));

function schedule() {
  if (!playing) return;
  const horizon = audio.currentTime + 0.25;
  const active = decks[decks.length - 1];
  const fade = Number($("fade").value);
  // La siguiente entra justo al final o, con fundido, unos segundos antes.
  if (position() >= LENGTH - fade - 0.05) startDeck((current + 1) % TRACKS.length, 0, fade);
  for (const deck of decks) {
    const end = Math.min(deck.until ?? Infinity, deck.start + LENGTH);
    for (let at; (at = deck.start + deck.step * deck.sixteenth) < horizon && at < end; deck.step++) {
      playStep(deck, deck.step, Math.max(at, audio.currentTime));
    }
  }
  decks = decks.filter((deck) => {
    const alive = !(deck.until < audio.currentTime - 1);
    if (!alive) deck.gain.disconnect();
    return alive;
  });
  if (active !== decks[decks.length - 1]) drawWaves();
}

function position() {
  const deck = decks[decks.length - 1];
  return deck ? Math.max(0, Math.min(LENGTH, audio.currentTime - deck.start)) : offset;
}

// ---------- Controles ----------

function clearDecks() {
  for (const deck of decks) {
    deck.gain.gain.cancelScheduledValues(0);
    deck.gain.gain.value = 0;
    deck.gain.disconnect();
  }
  decks = [];
}

async function play(index = current, from = null) {
  if (!audio) setup();
  await audio.resume();
  playing = true;
  if (from !== null || !decks.length) startDeck(index, from ?? offset, 0);
  schedule();
  showState();
}

async function pausePlayback() {
  if (!playing) return;
  playing = false;
  showState();
  await audio.suspend(); // congela también las notas ya programadas
}

function stopPlayback() {
  if (!audio) return;
  playing = false;
  clearDecks();
  offset = 0;
  showState();
  showTime();
}

function change(step) {
  const index = (current + step + TRACKS.length) % TRACKS.length;
  if (playing) play(index, 0);
  else {
    clearDecks();
    offset = 0;
    current = index;
    showTrack();
    showTime();
  }
}

const actions = {
  toggle: () => (playing ? pausePlayback() : play()),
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
    if (label) label.textContent = playing ? TEXT.pause : TEXT.start;
    else button.setAttribute("aria-label", playing ? TEXT.pausing : TEXT.play);
  }
  requestDraw();
}

function showTrack() {
  $("title").textContent = named(TRACKS[current].title);
  $("cover").textContent = named(TRACKS[current].title)[0];
  $("cover").classList.toggle("second", current === 1);
}

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
let seeking = false;

function showTime() {
  const now = position();
  $("time").textContent = `${clock(now)} / ${clock(LENGTH)}`;
  if (!seeking) {
    $("seek").value = (now / LENGTH) * 1000;
    fill($("seek"));
  }
}

function fill(range) {
  const { min, max, value } = range;
  range.style.setProperty("--fill", `${((value - min) / (max - min)) * 100}%`);
}

function applyVolume() {
  if (master) master.gain.setTargetAtTime(($("volume").value / 100) ** 2, audio.currentTime, 0.02);
}

function applyEqualizer() {
  if (!audio) return;
  preamp.gain.setTargetAtTime(10 ** (-Math.max(0, ...gains) / 20), audio.currentTime, 0.02);
  filters.forEach((filter, i) => filter.gain.setTargetAtTime(gains[i], audio.currentTime, 0.02));
}

// ---------- Ecualizador ----------

const bandInputs = BANDS.map((frequency, i) => {
  const name = frequency >= 1000 ? `${frequency / 1000}k` : String(frequency);
  const label = document.createElement("label");
  label.innerHTML = `<b>0</b><span class="track"><input type="range" min="-12" max="12" value="0" aria-label="${name} Hz"></span>${name}`;
  $("bands").append(label);
  const range = label.querySelector("input");
  range.addEventListener("input", () => { gains[i] = Number(range.value); showGains(); });
  return range;
});
for (const name of Object.keys(PRESETS)) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = named(name);
  button.dataset.preset = name;
  button.addEventListener("click", () => { gains = [...PRESETS[name]]; showGains(); });
  $("presets").append(button);
}

function showGains() {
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
    const at = now > LENGTH / 2 && !fading ? now - LENGTH + middle + fade / 2 : now + begin;
    if (at > 0 && at < span) {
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
$("volume").addEventListener("input", applyVolume);
$("seek").addEventListener("input", () => { seeking = true; });
$("seek").addEventListener("change", () => {
  seeking = false;
  const target = ($("seek").value / 1000) * (LENGTH - 0.5);
  if (playing) play(current, target);
  else {
    clearDecks();
    offset = target;
    showTime();
  }
});
$("fade").addEventListener("input", () => {
  const seconds = Number($("fade").value);
  $("fade-value").textContent = seconds ? `${seconds} ${TEXT.seconds}` : TEXT.gapless;
  drawWaves();
});
$("hear-fade").addEventListener("click", () => play(current, LENGTH - Number($("fade").value) - 3));

function setTheme(name) {
  document.documentElement.dataset.theme = name;
  $("shot").src = `${name}.webp`;
  for (const button of document.querySelectorAll("[data-theme-name]")) {
    button.setAttribute("aria-pressed", button.dataset.themeName === name);
  }
  document.querySelector('meta[name="theme-color"]').content = color("--panel");
  try { localStorage.setItem("tema", name); } catch { /* sin almacenamiento: no se recuerda */ }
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
