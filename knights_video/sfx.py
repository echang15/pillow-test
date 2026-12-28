"""Sound design over the music: impacts on the hits, lightning crackle, whooshes on whip pans, slams on
the build's words, a riser into the second drop, and a goal horn with a crowd roar for the climax.
Everything is synthesized here from the same timeline the pictures use, then mixed onto the track."""
import subprocess
import wave
from pathlib import Path

import numpy as np

from .timeline import (BAR_S, BEAT_S, BUILD, DROP, DURATION_S, FINISH, HITS, HUSH, PEAK, RISE, RUSH,
                       SAMPLE_RATE, CLIMAX)

SR = SAMPLE_RATE
MUSIC = Path(__file__).resolve().parent.parent / "assets" / "music" / "walk-from-the-tunnel.mp3"


def _t(dur: float) -> np.ndarray:
    return np.arange(int(dur * SR)) / SR


def _noise(n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n).astype(np.float64)


def band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Band-pass by FFT mask with soft edges."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x))


def _add(buf: np.ndarray, t0: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0) -> None:
    """Mix mono `sig` into stereo `buf` at t0; pan -1 (left) .. 1 (right)."""
    a = int(round(t0 * SR))
    if a < 0:
        sig, a = sig[-a:], 0
    seg = sig[: max(0, len(buf) - a)] * gain
    buf[a:a + len(seg), 0] += seg * np.sqrt((1 - pan) / 2) * np.sqrt(2)
    buf[a:a + len(seg), 1] += seg * np.sqrt((1 + pan) / 2) * np.sqrt(2)


# ---- the sounds -----------------------------------------------------------------------------------------

def impact(seed: int = 1) -> np.ndarray:
    """Cinematic hit: a sub drop, a body thump and a cracking noise burst with a long tail."""
    t = _t(2.2)
    sub = np.sin(2 * np.pi * (38 * t + 60 * 0.08 * (1 - np.exp(-t / 0.08)))) * np.exp(-t / 0.7)
    thump = np.sin(2 * np.pi * 90 * t) * np.exp(-t / 0.09)
    crack = band(_noise(len(t), seed), 600, 9000) * np.exp(-t / 0.05) * 0.6
    tail = band(_noise(len(t), seed + 1), 150, 2500) * np.exp(-t / 0.6) * 0.12
    return (sub * 0.9 + thump * 0.6 + crack + tail) * 0.8


def crackle(seed: int, dur: float = 0.45) -> np.ndarray:
    """Electric crackle for a lightning bolt: bursts of bright noise."""
    t = _t(dur)
    rng = np.random.default_rng(seed)
    gate = np.zeros(len(t))
    for _ in range(9):
        a = int(rng.uniform(0, 0.7) * len(t))
        gate[a:a + int(rng.uniform(0.004, 0.03) * SR)] = rng.uniform(0.4, 1.0)
    gate = np.convolve(gate, np.ones(40) / 40, "same")
    zap = band(_noise(len(t), seed), 1500, 12000) * gate
    return zap * np.exp(-t / (dur * 0.6)) * 0.7


def whoosh(seed: int, dur: float = 0.34) -> np.ndarray:
    """Air rushing past: noise swept through a band that rises then falls, peaking in the middle."""
    t = _t(dur)
    n = _noise(len(t), seed)
    env = np.sin(np.pi * t / dur) ** 2
    lo, hi = band(n, 300, 1500), band(n, 1500, 6000)
    mix = np.clip(np.sin(np.pi * t / dur), 0, 1)
    return (lo * (1 - mix) + hi * mix) * env * 0.5


def slam() -> np.ndarray:
    """A short punchy thud for a card or word slamming in."""
    t = _t(0.4)
    body = np.sin(2 * np.pi * (60 * t + 80 * 0.03 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.12)
    snap = band(_noise(len(t), 99), 1000, 8000) * np.exp(-t / 0.015) * 0.5
    return (body + snap) * 0.7


def riser(dur: float, seed: int = 5) -> np.ndarray:
    """Noise and a tone both rising in pitch and level to the end."""
    t = _t(dur)
    p = t / dur
    n = _noise(len(t), seed)
    # sweep the noise by blending ever-higher bands
    bands = [band(n, f, f * 3) for f in (200, 600, 1800, 5000)]
    w = np.clip(p * (len(bands) - 1), 0, len(bands) - 1)
    noise = np.zeros(len(t))
    for k, b in enumerate(bands):
        noise += b * np.clip(1 - abs(w - k), 0, 1)
    tone = np.sin(2 * np.pi * np.cumsum(220 * 2 ** (2 * p)) / SR) * 0.25
    return (noise * 0.8 + tone) * p ** 2.2


def reverse_swell(dur: float, seed: int = 6) -> np.ndarray:
    """A reversed cymbal: bright noise that swells and cuts off dead."""
    t = _t(dur)
    return band(_noise(len(t), seed), 3000, 14000) * (t / dur) ** 3 * 0.9


def goal_horn(dur: float = 2.6) -> np.ndarray:
    """An arena goal horn: a low, brassy major chord with a little wobble."""
    t = _t(dur)
    env = np.minimum(1, t / 0.06) * np.minimum(1, (dur - t) / 0.4)
    wob = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t)
    out = np.zeros(len(t))
    for f, g in ((110, 1.0), (138.6, 0.7), (164.8, 0.6), (220, 0.3)):
        ph = 2 * np.pi * f * np.cumsum(wob) / SR
        saw = sum(np.sin(ph * k) / k for k in range(1, 14))
        out += saw * g
    return band(out, 80, 2400) * env * 0.22


def crowd(dur: float, seed: int = 11) -> np.ndarray:
    """A crowd roar: a few bands of noise, each with its own slow swell."""
    t = _t(dur)
    out = np.zeros(len(t))
    rng = np.random.default_rng(seed)
    for k, (lo, hi) in enumerate(((250, 700), (500, 1400), (900, 2600), (2000, 5000))):
        mod = 0.6 + 0.4 * np.sin(2 * np.pi * rng.uniform(0.2, 0.7) * t + rng.uniform(0, 6))
        out += band(_noise(len(t), seed + k), lo, hi) * mod * (1.0, 0.9, 0.6, 0.25)[k]
    env = np.minimum(1, t / 0.5) * np.minimum(1, (dur - t) / 1.2)
    return out * env * 0.35


# ---- the cue sheet ----------------------------------------------------------------------------------------

def cues() -> list[tuple[float, str, dict]]:
    """(time, sound, options) for every effect, from the same timeline as the pictures."""
    from .scenes import DROP_SLOTS  # the whip pans are wherever the drop's slots say

    out: list[tuple[float, str, dict]] = []
    hit_gain = {HITS[0]: 0.4, RISE: 0.55, DROP: 0.85, PEAK: 0.85, CLIMAX: 0.65, FINISH: 0.6}
    for h in HITS:
        out.append((h, "impact", {"gain": hit_gain[h]}))
    # lightning, wherever the scenes strike
    strikes = [RISE, DROP, DROP + 0.04, PEAK, FINISH, FINISH + 0.05]
    strikes += [DROP + b * BAR_S for b in (2, 4, 6)]
    strikes += [PEAK + b * BAR_S for b in range(4)] + [CLIMAX + b * BAR_S for b in range(3)]
    out += [(s, "crackle", {"gain": 0.35}) for s in strikes]
    # whip pans in the drop and the rush
    for t0, dur, _, _, _, whip_out in DROP_SLOTS:
        if whip_out:
            out.append((t0 + dur - 0.17, "whoosh", {"gain": 0.75, "pan": -0.4}))
    out += [(RUSH + k * BEAT_S - 0.17, "whoosh", {"gain": 0.75, "pan": -0.4}) for k in range(2, 16, 2)]
    # tension: a reversed swell through the silence, and a riser through the build
    out.append((HUSH + 0.1, "reverse", {"dur": DROP - HUSH - 0.1, "gain": 0.45}))
    out.append((BUILD - BAR_S, "riser", {"dur": 2 * BAR_S, "gain": 0.6}))
    out += [(BUILD + k * BEAT_S, "slam", {"gain": 0.4}) for k in range(4)]
    # the payoff
    out.append((CLIMAX, "horn", {"gain": 0.55}))
    out.append((CLIMAX - 0.2, "crowd", {"dur": FINISH - CLIMAX + 2.4, "gain": 0.7}))
    out.append((DROP, "crowd", {"dur": 3.0, "gain": 0.5}))
    out.append((FINISH, "crowd", {"dur": 2.6, "gain": 0.5}))
    return sorted(out, key=lambda c: c[0])


def render_sfx() -> np.ndarray:
    buf = np.zeros((int(DURATION_S * SR), 2))
    for k, (t0, name, o) in enumerate(cues()):
        g, pan = o.get("gain", 1.0), o.get("pan", 0.0)
        sig = {"impact": lambda: impact(k), "crackle": lambda: crackle(k), "whoosh": lambda: whoosh(k),
               "slam": slam, "riser": lambda: riser(o["dur"]), "reverse": lambda: reverse_swell(o["dur"]),
               "horn": goal_horn, "crowd": lambda: crowd(o["dur"], k)}[name]()
        _add(buf, t0, sig / (np.abs(sig).max() or 1), g, pan)   # every sound peak-normalized: gain = its peak
    return buf


def load_music(path: Path = MUSIC) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError(f"Music missing: {path}")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def mix(music_gain: float = 0.85, sfx_gain: float = 1.0) -> np.ndarray:
    """The music and the effects, trimmed to the video, faded at the very end, peak-limited."""
    n = int(DURATION_S * SR)
    music = load_music()[:n]
    music = np.pad(music, ((0, n - len(music)), (0, 0)))
    out = music * music_gain + render_sfx() * sfx_gain
    fade = int(0.6 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)[:, None]
    # soft knee limiter: transparent below 0.8, smoothly squashes peaks toward 1.0
    a = np.abs(out)
    over = a > 0.8
    out[over] = np.sign(out[over]) * (0.8 + 0.2 * np.tanh((a[over] - 0.8) / 0.2))
    return out


def write_wav(path: str, stereo: np.ndarray) -> None:
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
