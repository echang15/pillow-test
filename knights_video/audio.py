"""Synthesized hype track locked to the shared timeline (128 BPM, 16 bars)."""
import wave

import numpy as np

from .timeline import BAR_S, BARS, BEAT_S, DURATION_S, SAMPLE_RATE, beat_time

SR = SAMPLE_RATE
N_SAMPLES = int(SR * DURATION_S)
BASS_ROOTS = (55.0, 55.0, 65.41, 49.0)  # A1 A1 C2 G1, one per bar


def _t(dur: float) -> np.ndarray:
    return np.arange(int(dur * SR)) / SR


def _add(buf: np.ndarray, t0: float, sig: np.ndarray) -> None:
    a = int(round(t0 * SR))
    if a >= len(buf):
        return
    seg = sig[: len(buf) - a]
    buf[a:a + len(seg)] += seg if seg.ndim == 2 else seg[:, None]


def _lowpass(x: np.ndarray, n: int) -> np.ndarray:
    k = np.ones(n) / n
    return np.convolve(x, k, mode="same")


def _kick(dur=0.3, f0=48.0, sweep=130.0, decay=0.12) -> np.ndarray:
    t = _t(dur)
    phase = 2 * np.pi * (f0 * t + sweep * 0.03 * (1 - np.exp(-t / 0.03)))
    return np.sin(phase) * np.exp(-t / decay)


def _snare(rng, dur=0.25) -> np.ndarray:
    t = _t(dur)
    return (rng.standard_normal(len(t)) * 0.7 + np.sin(2 * np.pi * 190 * t) * 0.5) * np.exp(-t / 0.07)


def _hat(rng, dur=0.06) -> np.ndarray:
    t = _t(dur)
    n = np.diff(rng.standard_normal(len(t) + 1))
    return n * np.exp(-t / 0.015)


def _saw(f: float, t: np.ndarray) -> np.ndarray:
    return 2 * ((f * t) % 1.0) - 1


def synth_track() -> np.ndarray:
    rng = np.random.default_rng(7)
    buf = np.zeros((N_SAMPLES, 2))
    n_beats = BARS * 4
    build_start, peak_start, finish_start = 2 * BAR_S, 8 * BAR_S, 13 * BAR_S

    # Open: low drone and a riser into the build.
    t_open = _t(build_start)
    _add(buf, 0, (np.sin(2 * np.pi * 55 * t_open) + 0.5 * np.sin(2 * np.pi * 110.5 * t_open)) * 0.07
         * np.minimum(1, t_open / 1.0))
    t = _t(BAR_S)
    ramp = (t / BAR_S) ** 2
    start = int((build_start - BAR_S) * SR)
    for ch in range(2):
        buf[start:start + len(t), ch] += np.diff(rng.standard_normal(len(t) + 1)) * ramp * 0.16

    # Beat engine from the build onward.
    kick_env = np.zeros(N_SAMPLES)
    for n in range(n_beats):
        t0 = beat_time(n)
        if t0 < build_start or t0 >= finish_start:
            continue
        k = _kick() * 0.95
        _add(buf, t0, k)
        a = int(t0 * SR)
        e = np.exp(-_t(0.3) / 0.15)
        kick_env[a:a + len(e)] = np.maximum(kick_env[a:a + len(e)][: len(e)], e[: len(kick_env[a:a + len(e)])])
        if n % 4 in (1, 3):
            _add(buf, t0, _snare(rng) * 0.5)
        sixteenths = 4 if t0 >= peak_start else 2
        for s in range(sixteenths):
            _add(buf, t0 + s * BEAT_S / sixteenths, _hat(rng) * (0.05 if sixteenths == 2 else 0.07))

    # Ducked bass under the beat.
    bass = np.zeros(N_SAMPLES)
    t_all = np.arange(N_SAMPLES) / SR
    for bar in range(2, 13):
        a, b = int(bar * BAR_S * SR), int((bar + 1) * BAR_S * SR)
        f = BASS_ROOTS[bar % 4]
        tt = t_all[a:b]
        bass[a:b] = np.tanh(2.0 * np.sin(2 * np.pi * f * tt)) * 0.18
    buf += (bass * (1 - 0.9 * kick_env))[:, None]

    # Riser into the peak, horn stab and crowd swell.
    t = _t(BAR_S)
    ramp = (t / BAR_S) ** 2
    start = int((peak_start - BAR_S) * SR)
    for ch in range(2):
        buf[start:start + len(t), ch] += np.diff(rng.standard_normal(len(t) + 1)) * ramp * 0.2
    th = _t(BEAT_S * 2)
    horn = sum(_saw(f * m, th) for f in (220.0, 277.18, 329.63) for m in (1.0, 1.004)) / 6
    _add(buf, peak_start, _lowpass(horn, 6) * np.exp(-th / 0.5) * 0.25)
    tc = _t(finish_start - peak_start)
    swell = np.minimum(1, tc / 2.0) * 0.1
    for ch in range(2):
        crowd = _lowpass(rng.standard_normal(len(tc)), 40) * swell * 4
        buf[int(peak_start * SR):int(peak_start * SR) + len(tc), ch] += crowd

    # Logo-slam impact, then silence.
    ti = _t(1.6)
    _add(buf, finish_start, np.sin(2 * np.pi * 38 * ti) * np.exp(-ti / 0.6) * 0.9)
    _add(buf, finish_start, _lowpass(rng.standard_normal(len(ti)), 6) * np.exp(-ti / 0.25) * 0.8)
    _add(buf, finish_start, _kick(0.5, 45, 160, 0.2) * 0.9)
    tf = _t(DURATION_S - finish_start - 1.0)
    _add(buf, finish_start + 1.0, np.sin(2 * np.pi * 55 * tf) * 0.05 * np.linspace(1, 0, len(tf)) ** 2)

    # Macro dynamics: build climbs, peak hits harder, finish is untouched.
    gain = np.interp(t_all, [0, build_start, peak_start - 0.01, peak_start, finish_start - 0.01, finish_start],
                     [1.0, 0.7, 0.9, 1.2, 1.2, 1.0])
    buf *= gain[:, None]

    # Soft limiter, then fade out over the last second.
    out = np.tanh(buf * 1.1) * 0.97
    fade = np.ones(N_SAMPLES)
    fade[-SR:] = np.linspace(1, 0, SR)
    return (out * fade[:, None]).astype(np.float32)


def write_wav(path: str, samples: np.ndarray) -> None:
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
