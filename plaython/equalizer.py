"""Ecualizador gráfico: bandas, ajustes y cálculo de los filtros. Sin nada de interfaz.

Cada banda es un filtro que también mueve un poco a sus vecinas. Aquí se resuelve esa mezcla, para que lo que marca
cada control sea lo que de verdad suena en esa frecuencia.
"""

import json
import math
from functools import cache

from .i18n import N_, decimal

LIMIT = 12.0  # dB hacia cada lado
STEP = 0.5
RATE = 48000  # muestreo con el que se calcula; con otros, la diferencia solo se nota por encima de 15 kHz
# Cantidad de bandas -> frecuencias. Las de 31 y 15 son las normalizadas (ISO), a tercios y a dos tercios de octava.
BANDS = {
    10: (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000),
    15: (25, 40, 63, 100, 160, 250, 400, 630, 1000, 1600, 2500, 4000, 6300, 10000, 16000),
    31: (20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000)
    + (2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000),
}
# Ancho de cada filtro, en octavas: vez y media la separación entre bandas, para que la curva no haga ondas
WIDTH = {10: 1.5, 15: 1.0, 31: 0.5}
PRESETS = {  # con 10 bandas; para las demás cantidades se saca la misma curva
    N_("Plano"): (0,) * 10,
    N_("Rock"): (5, 4, 2, 0, -1, -1, 1, 3, 4, 5),
    N_("Pop"): (-1, 1, 3, 4, 3, 1, 0, -1, -1, -1),
    N_("Jazz"): (3, 2, 1, 2, -1, -1, 0, 1, 2, 3),
    N_("Clásica"): (4, 3, 2, 1, 0, 0, 0, 2, 3, 4),
    N_("Electrónica"): (5, 4, 1, 0, -2, 1, 0, 1, 4, 5),
    N_("Hip-hop"): (6, 5, 2, 3, -1, -1, 1, 0, 1, 3),
    N_("Acústica"): (3, 3, 2, 1, 1, 1, 2, 2, 2, 1),
    N_("Graves"): (7, 6, 5, 3, 1, 0, 0, 0, 0, 0),
    N_("Agudos"): (0, 0, 0, 0, 0, 1, 3, 4, 5, 6),
    N_("Voz"): (-3, -2, 0, 2, 4, 4, 3, 2, 0, -1),
    N_("Volumen bajo"): (7, 5, 2, 0, -1, -1, 0, 1, 3, 5),
}


def label(freq: float) -> str:
    """31.5 -> '31,5'; 1250 -> '1,25k'."""
    return decimal(f"{freq / 1000:g}k" if freq >= 1000 else f"{freq:g}")


def rounded(gain: float) -> float:
    return max(-LIMIT, min(LIMIT, round(gain / STEP) * STEP)) + 0.0  # + 0.0 convierte -0.0 en 0.0


def convert(gains, count: int) -> list[float]:
    """La misma curva con otra cantidad de bandas."""
    if len(gains) == count:
        return [float(gain) for gain in gains]
    source = [math.log2(freq) for freq in BANDS[len(gains)]]
    result = []
    for freq in BANDS[count]:
        x = math.log2(freq)
        if x <= source[0] or x >= source[-1]:
            result.append(rounded(gains[0] if x <= source[0] else gains[-1]))
            continue
        i = next(i for i in range(1, len(source)) if x <= source[i])
        part = (x - source[i - 1]) / (source[i] - source[i - 1])
        result.append(rounded(gains[i - 1] + (gains[i] - gains[i - 1]) * part))
    return result


def preset(name: str, count: int) -> list[float]:
    return convert(PRESETS[name], count)


def _peak(freq: float, center: float, width: float, gain: float) -> float:
    """Respuesta en dB del filtro «equalizer» de FFmpeg (RBJ) en una frecuencia."""
    w0 = 2 * math.pi * center / RATE
    alpha = math.sin(w0) * math.sinh(math.log(2) / 2 * width * w0 / math.sin(w0))
    amp = 10 ** (gain / 40)
    w = 2 * math.pi * freq / RATE
    # |1 + x + (1 - x)z^-2 - 2cos(w0)z^-1| sale igual arriba y abajo salvo por alpha: queda esta forma corta
    even = 2 * (math.cos(w) - math.cos(w0))
    odd = 2 * math.sin(w) * alpha
    return 10 * math.log10((even**2 + (odd * amp) ** 2) / (even**2 + (odd / amp) ** 2))


def response(filters, freqs) -> list[float]:
    """Curva resultante, en dB, de las ganancias de design()."""
    count = len(filters)
    active = [(center, gain) for center, gain in zip(BANDS[count], filters, strict=True) if gain]
    return [sum(_peak(freq, center, WIDTH[count], gain) for center, gain in active) for freq in freqs]


@cache
def _inverse(count: int) -> list[list[float]]:
    """Cuánto hay que mover cada filtro para que una sola banda suba 1 dB (inversa por Gauss-Jordan)."""
    bands = BANDS[count]
    rows = [
        [_peak(freq, center, WIDTH[count], 6) / 6 for center in bands] + [float(i == j) for j in range(count)]
        for i, freq in enumerate(bands)
    ]
    for i in range(count):  # la diagonal domina: no hace falta cambiar filas de lugar
        pivot = rows[i][i]
        rows[i] = [value / pivot for value in rows[i]]
        for j in range(count):
            if j != i and rows[j][i]:
                factor = rows[j][i]
                rows[j] = [value - factor * base for value, base in zip(rows[j], rows[i], strict=True)]
    return [row[count:] for row in rows]


def design(gains) -> list[float]:
    """Ganancia de cada filtro para que la respuesta en cada banda sea la pedida."""
    count = len(gains)
    if not any(gains):
        return [0.0] * count
    inverse = _inverse(count)
    filters = [0.0] * count
    error = list(gains)
    for _ in range(3):  # el ancho cambia un poco con la ganancia: se corrige lo que falta
        for i, row in enumerate(inverse):
            filters[i] += sum(a * b for a, b in zip(row, error, strict=True))
            filters[i] = max(-30.0, min(30.0, filters[i]))
        actual = response(filters, BANDS[count])
        error = [wanted - got for wanted, got in zip(gains, actual, strict=True)]
    return filters


def spread(low: float, high: float, count: int) -> list[float]:
    """Frecuencias repartidas por octavas entre dos extremos."""
    return [low * (high / low) ** (i / (count - 1)) for i in range(count)]


def default() -> dict:
    return {"on": True, "gains": [0.0] * 31, "preamp": 0.0, "auto": True, "presets": {}}


def _valid(gains) -> list[float] | None:
    try:
        return [rounded(float(gain)) for gain in gains] if len(gains) in BANDS else None
    except (TypeError, ValueError):
        return None


def read(text: str) -> dict:
    """Lee los ajustes guardados; los de antes de la 0.7 eran solo una lista de 10 bandas."""
    state = default()
    try:
        saved = json.loads(text)
    except ValueError:
        return state
    if isinstance(saved, list):
        gains = _valid(saved)
        return state | {"gains": convert(gains, 31)} if gains else state
    if not isinstance(saved, dict):
        return state
    state["on"] = bool(saved.get("on", True))
    state["auto"] = bool(saved.get("auto", True))
    state["gains"] = _valid(saved.get("gains")) or state["gains"]
    preamp = saved.get("preamp", 0)
    state["preamp"] = rounded(preamp) if isinstance(preamp, int | float) else 0.0
    if isinstance(saved.get("presets"), dict):
        own = {str(name): _valid(gains) for name, gains in saved["presets"].items()}
        state["presets"] = {name: gains for name, gains in own.items() if gains}
    return state


def volume(state: dict, filters) -> float:
    """Cambio de volumen previo, en dB. En automático baja lo que sube la curva, para que no distorsione."""
    level = state["preamp"]
    if state["auto"]:
        peak = max(response(filters, spread(20, 20000, 120)))
        level = min(level, -peak) if peak + level > 0 else level
    return level


def eq_filter(state: dict) -> str:
    """Filtro de mpv para el ecualizador; vacío si no cambia nada."""
    if not state["on"]:
        return ""
    filters = design(state["gains"])
    level = volume(state, filters)
    count = len(filters)
    parts = [
        f"equalizer=f={freq}:width_type=o:width={WIDTH[count]:.4f}:g={gain:.2f}"
        for freq, gain in zip(BANDS[count], filters, strict=True)
        if abs(gain) >= 0.01
    ]
    if abs(level) >= 0.01:
        parts.insert(0, f"volume={level:.2f}dB")
    if not parts:
        return ""
    # FFmpeg rechaza una banda por encima de la mitad del muestreo: los archivos de poca calidad se suben a 44,1 kHz
    rates = "|".join(map(str, (44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000)))
    text = ",".join([f"aformat=sample_rates={rates}", *parts])
    return f"lavfi=graph=%{len(text)}%{text}"
