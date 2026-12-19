"""TV-broadcast scenes. render_frame(i) is a pure function of the frame index."""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from . import fx
from .photos import ROOT, cover_crop, grade_photo, load_frames, load_shortlist
from .style import PALETTE, draw_text_fit
from .timeline import BAR_S, BEAT_S, DURATION_S, FPS, H, W, section_at

LOGO_MAX_SCALE = 1.5      # never show the 600x704 logo bigger than this
LOGO_REST_SCALE = 1.15
MAX_PHOTO_ZOOM = 2.0      # sources are 3200px wide (scripts/import_hd.py)
WORK_W = 2560             # graded frames are kept at this width: room to crop, bounded memory
SLANT = 140               # horizontal run of every slanted edge
BUILD_START, PEAK_START, TROPHY_START, FINISH_START = 2 * BAR_S, 8 * BAR_S, 12 * BAR_S, 13 * BAR_S
# One word per two beats in the build (12) and one per beat in the trophy bar (4): none repeat,
# and none repeat the end card ("LACE UP").
WORDS = ("HUNGRY", "PHYSICAL", "RELENTLESS", "FEARLESS", "FIERCE", "DRIVEN",
         "FOCUSED", "TOUGH", "UNSTOPPABLE", "LOYAL", "UNITED", "BRAVE")
TROPHY_WORDS = ("ONE TEAM", "ALL IN", "EARN IT", "BRING IT")

GREEN_DARK, INK, GREEN, GOLD, ICE = (PALETTE[k] for k in ("green_dark", "ink", "green", "gold", "ice"))


def _ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


# ---- cached assets -------------------------------------------------------------------------

def _prep(img: Image.Image) -> Image.Image:
    if img.width > WORK_W:
        img = img.resize((WORK_W, round(img.height * WORK_W / img.width)), Image.LANCZOS)
    return grade_photo(img)


@lru_cache(maxsize=1)
def _photos() -> dict[str, list]:
    """role -> [(entry, [graded frames])]. Stills are one-frame bursts."""
    out: dict[str, list] = {}
    for e in load_shortlist():
        out.setdefault(e["role"], []).append((e, [_prep(f) for f in load_frames(e)]))
    return out


def _pingpong(i: int, n: int) -> int:
    """Frame index that runs a burst forward then back (0..n-1..1..), so short bursts loop smoothly."""
    if n <= 1:
        return 0
    i %= 2 * n - 2
    return i if i < n else 2 * n - 2 - i


@lru_cache(maxsize=1)
def _logo() -> Image.Image:
    path = ROOT / "assets" / "logo.png"
    if not path.exists():
        raise FileNotFoundError(f"Logo missing: {path}. Run scripts/fetch_assets.py")
    return Image.open(path).convert("RGBA")


@lru_cache(maxsize=1)
def _backdrop() -> Image.Image:
    """Dark green gradient with faint diagonal slashes for the finish."""
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    top, bottom = np.array(GREEN_DARK, np.float32), np.array(INK, np.float32)
    arr = top * (1 - y) + bottom * y
    arr = arr * (0.75 + 0.25 * x)
    img = Image.fromarray(arr.astype(np.uint8))
    d = ImageDraw.Draw(img)
    for k, a in enumerate((0.10, 0.05)):
        off = W - 360 - k * 150
        d.polygon([(off + SLANT, 0), (off + SLANT + 60, 0), (off + 60, H), (off, H)],
                  fill=tuple(int(c * a + g * (1 - a)) for c, g in zip(GOLD, INK)))
    return img


def _shot(pair, size, zoom_mul=1.0, k: int = 0) -> Image.Image:
    entry, frames = pair
    return cover_crop(frames[k % len(frames)], size, tuple(entry["focus"]), min(entry.get("zoom", 1.0), MAX_PHOTO_ZOOM) * zoom_mul)


# ---- shared broadcast graphics -----------------------------------------------------------------

def _lower_third(img: Image.Image) -> None:
    d = ImageDraw.Draw(img)
    d.rectangle((0, H - 64, W, H), fill=(0, 0, 0))
    d.rectangle((0, H - 68, W, H - 64), fill=GOLD)
    draw_text_fit(d, "DELAWARE KNIGHTS HOCKEY", (48, H - 58, 620, H - 8), 40, ICE, tracking=6)


def _word_panel(img: Image.Image, word: str, since: float, y0: int = 380, y1: int = 700, pw: int = 980) -> None:
    """Slanted green slam panel with gold slash, sliding in `since` seconds after its beat."""
    p = _ease(since / (BEAT_S * 0.3))
    dx = -(1 - p) * (pw + SLANT + 40)
    d = ImageDraw.Draw(img)
    d.polygon([(dx, y0), (dx + pw + SLANT + 36, y0), (dx + pw + 36, y1), (dx, y1)], fill=GOLD)
    d.polygon([(dx, y0), (dx + pw + SLANT, y0), (dx + pw, y1), (dx, y1)], fill=GREEN_DARK)
    draw_text_fit(d, word, (int(dx) + 60, y0 + 20, int(dx) + pw - 20, y1 - 20), 280, ICE, tracking=10)


def _slant_strip(img: Image.Image, pair, x0: int, x1: int, zoom_mul: float = 1.0, k: int = 0) -> None:
    """Paste a slanted photo strip; the photo is cropped to the strip's own width, not a full-frame slice."""
    bx0, bx1 = max(0, x0 - 8), min(W, x1 + SLANT + 8)
    box = (bx0, 0, bx1, H)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon([(x0 + SLANT, 0), (x1 + SLANT, 0), (x1, H), (x0, H)], fill=255)
    edge = Image.new("L", (W, H), 0)
    ImageDraw.Draw(edge).polygon([(x0 + SLANT - 8, 0), (x1 + SLANT + 8, 0), (x1 + 8, H), (x0 - 8, H)], fill=255)
    img.paste(Image.new("RGB", (bx1 - bx0, H), GOLD), (bx0, 0), edge.crop(box))
    img.paste(_shot(pair, (bx1 - bx0, H), zoom_mul, k), (bx0, 0), mask.crop(box))


# ---- scenes ----------------------------------------------------------------------------------------

def _open(t: float) -> Image.Image:
    img = Image.new("RGB", (W, H), (0, 0, 0))
    s = LOGO_REST_SCALE
    logo = _logo().resize((round(600 * s), round(704 * s)), Image.LANCZOS)
    arr = np.asarray(logo, dtype=np.float32)
    cx = W * (-0.1 + 1.1 * _ease(t / 3.2))
    lx = (W - logo.width) // 2
    cols = np.arange(logo.width, dtype=np.float32) + lx
    beam = np.exp(-(((cols - cx) / 280.0) ** 2))
    arr[..., :3] *= (0.06 + 0.94 * beam)[None, :, None]
    layer = Image.fromarray(arr.astype(np.uint8), "RGBA")
    img.paste(layer, (lx, (H - logo.height) // 2), layer)
    return img


def _build(t: float) -> Image.Image:
    """Bars alternate: a still per beat with a punch-in, then a burst played as stop-motion across the bar."""
    p = _photos()
    beat = int(t / BEAT_S)
    since = t - beat * BEAT_S
    phase = since / BEAT_S
    bar = int((t - BUILD_START) / BAR_S)
    if bar % 2 == 0:
        stills = p["action"]
        pair = stills[((bar // 2) * 4 + beat % 4) % len(stills)]
        img = _shot(pair, (W, H), 1.0 + 0.16 * (1 - phase) ** 2).copy()
        img = fx.shake(img, round(12 * (1 - phase) ** 3), beat)
    else:
        pair = p["burst"][(bar // 2) % len(p["burst"])]
        frac = (t - BUILD_START - bar * BAR_S) / BAR_S
        n = len(pair[1])
        k = min(n - 1, int(frac * n))
        img = _shot(pair, (W, H), 1.0 + 0.06 * frac, k).copy()  # slow push-in under the stop-motion
        img = fx.shake(img, round(6 * (1 - phase) ** 3), beat)
    pair_start = (beat // 2) * 2
    word = WORDS[((pair_start - round(BUILD_START / BEAT_S)) // 2) % len(WORDS)]
    _word_panel(img, word, t - pair_start * BEAT_S, 600, 880)  # below the players' heads
    _lower_third(img)
    return img


def _peak(t: float) -> Image.Image:
    p = _photos()
    if t >= TROPHY_START:
        # payoff: the captain is handed the trophy and lifts it, one frame per half beat
        pair = p["trophy"][0]
        n = len(pair[1])
        k = min(n - 1, int((t - TROPHY_START) / BAR_S * n))
        beat = int((t - TROPHY_START) / BEAT_S)
        since = (t - TROPHY_START) - beat * BEAT_S
        img = _shot(pair, (W, H), 1.0 + 0.05 * (1 - since / BEAT_S) ** 2, k).copy()
        img = fx.shake(img, round(8 * (1 - since / BEAT_S) ** 3), 100 + beat)
        _word_panel(img, TROPHY_WORDS[beat % len(TROPHY_WORDS)], since, 720, 960, 820)  # low: keep his face clear
        _lower_third(img)
        return img
    # three slanted strips, each its own burst in stop-motion; a new set of three halfway through
    eighth = int((t - PEAK_START) / (BEAT_S / 2))
    strips = p["strip"]
    first = 3 * (int((t - PEAK_START) / (2 * BAR_S)) % max(1, len(strips) // 3))
    img = Image.new("RGB", (W, H), INK)
    edges = [-SLANT, 560, 1130, W + SLANT]
    for k in range(3):
        pair = strips[(first + k) % len(strips)]
        _slant_strip(img, pair, edges[k], edges[k + 1], 1.0 + 0.1 * (k % 2), _pingpong(eighth + 2 * k, len(pair[1])))
    _lower_third(img)
    return img


def _finish(t: float) -> Image.Image:
    f = t - FINISH_START
    img = _backdrop().copy()
    s = LOGO_REST_SCALE + (LOGO_MAX_SCALE - LOGO_REST_SCALE) * (1 - _ease(f / 0.25))
    logo = _logo().resize((round(600 * s), round(704 * s)), Image.LANCZOS)
    cx, cy = 520, H // 2 - 20
    # shockwave ring behind the logo
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    r = 80 + 1300 * _ease(f / 0.9)
    a = int(255 * max(0.0, 1 - f / 0.9))
    ImageDraw.Draw(ring).ellipse((cx - r, cy - r, cx + r, cy + r), outline=GOLD + (a,), width=14)
    img.paste(ring, (0, 0), ring)
    img.paste(logo, (cx - logo.width // 2, cy - logo.height // 2), logo)
    d = ImageDraw.Draw(img)
    if f >= BEAT_S:
        k = _ease((f - BEAT_S) / 0.2)
        shade = tuple(int(c * k) for c in ICE)
        draw_text_fit(d, "DELAWARE KNIGHTS HOCKEY.", (940, 300, 1840, 480), 130, shade, tracking=8)
    if f >= 2 * BEAT_S:
        pop = 1 + 0.3 * (1 - _ease((f - 2 * BEAT_S) / 0.2))
        draw_text_fit(d, "LACE UP.", (940, 500, 1840, 800), round(300 * pop), GOLD, tracking=10)
    _lower_third(img)
    return img


def _flash_amount(t: float) -> float:
    if BUILD_START - BEAT_S / 2 <= t < BUILD_START:
        return (t - (BUILD_START - BEAT_S / 2)) / (BEAT_S / 2)
    for start, peak, length in ((BUILD_START, 1.0, 0.25), (PEAK_START, 0.7, 0.25), (FINISH_START, 1.0, 0.5)):
        if start <= t < start + length:
            return peak * (1 - (t - start) / length)
    return 0.0


def render_frame(i: int) -> np.ndarray:
    t = i / FPS
    section = section_at(t)
    img = {"open": _open, "build": _build, "peak": _peak, "finish": _finish}[section](t)
    frame = np.asarray(img)
    frame = fx.vignette(frame, 0.55 if section != "finish" else 0.3)
    frame = fx.grain(frame, i, 0.015)  # sharp sources: grain is texture now, not a mask
    frame = fx.flash(frame, _flash_amount(t))
    fade = min(1.0, max(0.0, DURATION_S - t))
    if fade < 1.0:
        frame = (frame.astype(np.float32) * fade).astype(np.uint8)
    return frame
