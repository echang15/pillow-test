"""The arena look (shared with ~/Documents/code/knights-roster-intro): type, light beams, haze, lightning,
wipes, and the camera effects (whip pans, zoom blur, RGB split). Layers are RGBA PIL images; frame
effects take and return HxWx3 float32 arrays."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .style import FONT_PATH, PALETTE
from .timeline import H, W

INK, GREEN_DARK, GREEN, GOLD, ICE = (PALETTE[k] for k in ("ink", "green_dark", "green", "gold", "ice"))
SLANT = 0.18  # horizontal run per unit of height for every slanted edge


def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x ** 3


# ---- type -------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size)


@lru_cache(maxsize=256)
def text(s: str, size: int, fill=ICE, stroke: int = 0, stroke_fill=GOLD, tracking: int = 0, hollow: bool = False) -> Image.Image:
    """Tight RGBA image of `s`. hollow=True draws only the outline (stroke) in stroke_fill."""
    f = font(size)
    pad = stroke + 4
    widths = [f.getlength(ch) for ch in s]
    w = int(sum(widths) + tracking * max(0, len(s) - 1)) + 2 * pad
    asc, desc = f.getmetrics()
    img = Image.new("RGBA", (w, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = pad
    for ch, cw in zip(s, widths):
        fill_c = (0, 0, 0, 0) if hollow else fill + (255,)
        d.text((x, pad), ch, font=f, fill=fill_c, stroke_width=stroke, stroke_fill=stroke_fill + (255,))
        x += cw + tracking
    return img.crop(img.getbbox() or (0, 0, 1, 1))


def fit_text(s: str, max_w: int, max_size: int, **kw) -> Image.Image:
    size = max_size
    while size > 20:
        img = text(s, size, **kw)
        if img.width <= max_w:
            return img
        size -= 6
    return text(s, size, **kw)


def paste(base: Image.Image, layer: Image.Image, xy, alpha: float = 1.0, scale: float = 1.0) -> None:
    """Alpha-composite `layer` onto RGBA `base` at xy (top-left), optionally faded and scaled about its centre."""
    if alpha <= 0:
        return
    if scale != 1.0:
        w, h = max(1, round(layer.width * scale)), max(1, round(layer.height * scale))
        cx, cy = xy[0] + layer.width / 2, xy[1] + layer.height / 2
        layer = layer.resize((w, h), Image.BILINEAR)
        xy = (cx - w / 2, cy - h / 2)
    if alpha < 1:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    x, y = int(round(xy[0])), int(round(xy[1]))
    # alpha_composite refuses negative offsets: crop the part that is off the frame
    cx0, cy0 = max(0, -x), max(0, -y)
    if cx0 or cy0:
        if cx0 >= layer.width or cy0 >= layer.height:
            return
        layer = layer.crop((cx0, cy0, layer.width, layer.height))
        x, y = x + cx0, y + cy0
    if x >= base.width or y >= base.height:
        return
    base.alpha_composite(layer, (x, y))


# ---- arena background ---------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def arena() -> np.ndarray:
    """Dark arena: ink to deep green, a cool glow where the ice would be."""
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    x = np.linspace(-1, 1, W, dtype=np.float32)[None, :, None]
    top, bottom = np.array((4, 14, 9), np.float32), np.array((8, 52, 32), np.float32)
    base = top * (1 - y) + bottom * y
    ice = np.exp(-((y - 1.0) / 0.22) ** 2) * np.exp(-(x / 0.9) ** 2) * np.array((40, 90, 70), np.float32)
    return np.clip(base + ice, 0, 255).astype(np.float32)


@lru_cache(maxsize=1)
def haze() -> np.ndarray:
    rng = np.random.default_rng(7)
    small = Image.fromarray((rng.random((27, 48)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(40))
    return (np.asarray(small, np.float32) / 255)[..., None]


def drifting_haze(t: float, amount: float) -> np.ndarray:
    """Smoke that drifts slowly sideways: an additive layer."""
    if amount <= 0:
        return np.zeros((1, 1, 1), np.float32)
    shift = int(t * 40) % W
    hz = np.roll(haze(), shift, axis=1)
    return hz * (amount * 60) * np.array((0.75, 1.0, 0.85), np.float32)


def beams(t: float, intensity: float, n: int = 4, speed: float = 0.35, color=(200, 235, 215)) -> np.ndarray:
    """Sweeping spotlight cones from above, as an additive HxWx3 float layer."""
    sw, sh = W // 4, H // 4
    img = Image.new("L", (sw, sh), 0)
    d = ImageDraw.Draw(img)
    for k in range(n):
        ox = sw * (k + 0.5) / n
        ang = math.sin(t * speed * (1 + 0.23 * k) + k * 1.7) * 0.55
        spread = 0.16
        far = sh * 1.4
        pts = [(ox - 3, -2), (ox + 3, -2),
               (ox + math.sin(ang + spread) * far, math.cos(ang + spread) * far),
               (ox + math.sin(ang - spread) * far, math.cos(ang - spread) * far)]
        d.polygon(pts, fill=int(70 + 40 * (k % 2)))
    img = img.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR)
    a = np.asarray(img, np.float32)[..., None] / 255 * intensity
    return a * (0.55 + 0.45 * haze()) * np.array(color, np.float32)


# ---- lightning ---------------------------------------------------------------------------------------

def _bolt(rng, a, b, depth: int, jitter: float):
    if depth == 0:
        return [a, b]
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1
    off = rng.normal(0, jitter * length)
    m = (mx - dy / length * off, my + dx / length * off)
    return _bolt(rng, a, m, depth - 1, jitter)[:-1] + _bolt(rng, m, b, depth - 1, jitter)


@lru_cache(maxsize=16)
def lightning(seed: int, a, b, width: int = 6, color=(255, 236, 170)) -> Image.Image:
    """A glowing jagged bolt from a to b, with a branch, on a full-frame RGBA layer."""
    rng = np.random.default_rng(seed)
    pts = _bolt(rng, a, b, 6, 0.18)
    core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(core)
    d.line(pts, fill=color + (255,), width=width, joint="curve")
    i = len(pts) // 3
    br = _bolt(rng, pts[i], (pts[i][0] + rng.normal(0, 220), pts[i][1] + rng.normal(160, 90)), 4, 0.22)
    d.line(br, fill=color + (200,), width=max(2, width - 2), joint="curve")
    glow = core.filter(ImageFilter.GaussianBlur(16))
    return Image.alpha_composite(Image.alpha_composite(glow, glow), core)


def strike(img: Image.Image, seed: int, u: float, x: float | None = None) -> None:
    """A bolt that flickers for ~0.3 s after a hit (u = seconds since the hit)."""
    if u < 0 or u > 0.32:
        return
    rng = np.random.default_rng(seed)
    x0 = x if x is not None else float(rng.uniform(0.15, 0.85) * W)
    flick = 1.0 if u < 0.08 else (0.35 if int(u * 30) % 2 else 0.85) * (1 - u / 0.32)
    paste(img, lightning(seed, (x0, -20.0), (x0 + float(rng.normal(0, 240)), H * float(rng.uniform(0.6, 0.95)))), (0, 0), alpha=flick)


# ---- broadcast pieces ----------------------------------------------------------------------------------

def wipe(img: Image.Image, p: float) -> None:
    """Slanted gold-edged green wipe crossing the frame, p from 0 (off right) to 1 (off left)."""
    if p <= 0 or p >= 1:
        return
    x = W + 300 - p * (W + 1100)
    d = ImageDraw.Draw(img)
    run = int(H * SLANT)
    d.polygon([(x + run, 0), (x + 800 + run, 0), (x + 800, H), (x, H)], fill=GREEN_DARK + (255,))
    d.polygon([(x + run - 30, 0), (x + run, 0), (x, H), (x - 30, H)], fill=GOLD + (255,))
    d.polygon([(x + 800 + run, 0), (x + 830 + run, 0), (x + 830, H), (x + 800, H)], fill=GOLD + (255,))


def lower_third(img: Image.Image, right: str = "") -> None:
    d = ImageDraw.Draw(img)
    d.rectangle((0, H - 64, W, H), fill=INK + (255,))
    d.rectangle((0, H - 68, W, H - 64), fill=GOLD + (255,))
    paste(img, text("DELAWARE KNIGHTS HOCKEY", 38, ICE, tracking=6), (48, H - 52))
    if right:
        lab = text(right, 38, GOLD, tracking=6)
        paste(img, lab, (W - 48 - lab.width, H - 52))


def word_panel(img: Image.Image, word: str, since: float, beat_s: float, y0: int = 600, y1: int = 880, pw: int = 980) -> None:
    """Slanted green slam panel with a gold slash, sliding in `since` seconds after its beat."""
    p = ease(since / (beat_s * 0.3))
    run = int((y1 - y0) * SLANT * 2.5)
    dx = -(1 - p) * (pw + run + 40)
    d = ImageDraw.Draw(img)
    d.polygon([(dx, y0), (dx + pw + run + 36, y0), (dx + pw + 36, y1), (dx, y1)], fill=GOLD + (255,))
    d.polygon([(dx, y0), (dx + pw + run, y0), (dx + pw, y1), (dx, y1)], fill=GREEN_DARK + (255,))
    t = fit_text(word, pw - 100, y1 - y0 - 50, fill=ICE, tracking=10)
    paste(img, t, (dx + 60 + (pw - 100 - t.width) / 2, y0 + (y1 - y0 - t.height) / 2), scale=1 + 0.25 * (1 - p))


# ---- camera and frame effects --------------------------------------------------------------------------

def whip(frame: np.ndarray, amount: float, direction: int = 1) -> np.ndarray:
    """Horizontal motion blur of strength `amount` (0..1), for whip pans."""
    if amount <= 0.02:
        return frame
    n = 10
    span = int(amount * 260)
    acc = np.zeros_like(frame, dtype=np.float32)
    for k in range(n):
        acc += np.roll(frame, direction * int(span * k / (n - 1)), axis=1)
    return acc / n


def zoom_blur(frame: np.ndarray, amount: float) -> np.ndarray:
    """Radial blur toward the centre (amount 0..1): the punch of a hit."""
    if amount <= 0.02:
        return frame
    img = Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8))
    acc = frame.astype(np.float32).copy()
    n = 5
    for k in range(1, n):
        s = 1 + amount * 0.12 * k / (n - 1)
        w, h = round(W * s), round(H * s)
        big = img.resize((w, h), Image.BILINEAR)
        x, y = (w - W) // 2, (h - H) // 2
        acc += np.asarray(big.crop((x, y, x + W, y + H)), np.float32)
    return acc / n


def rgb_split(frame: np.ndarray, px: int) -> np.ndarray:
    if px <= 0:
        return frame
    out = frame.copy()
    out[..., 0] = np.roll(frame[..., 0], px, axis=1)
    out[..., 2] = np.roll(frame[..., 2], -px, axis=1)
    return out


def shift(frame: np.ndarray, dx: int, dy: int = 0, fill=INK) -> np.ndarray:
    """Translate the frame, filling the uncovered edge."""
    if dx == 0 and dy == 0:
        return frame
    out = np.empty_like(frame)
    out[...] = np.array(fill, np.float32)
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    out[yd, xd] = frame[ys, xs]
    return out


def shake_offset(magnitude: float, seed: int) -> tuple[int, int]:
    m = int(round(magnitude))
    if m <= 0:
        return 0, 0
    rng = np.random.default_rng(seed)
    dx, dy = (int(v) for v in rng.integers(-m, m + 1, size=2))
    return dx, dy


def grain(frame: np.ndarray, seed: int, strength: float = 0.02) -> np.ndarray:
    rng = np.random.default_rng(seed)
    small = rng.standard_normal(((H + 1) // 2, (W + 1) // 2, 1), dtype=np.float32) * (255 * strength)
    noise = np.repeat(np.repeat(small, 2, axis=0), 2, axis=1)[:H, :W]
    return frame + noise


@lru_cache(maxsize=4)
def _vignette(strength: float) -> np.ndarray:
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xs - W / 2) / (W / 2)) ** 2 + ((ys - H / 2) / (H / 2)) ** 2
    return (1 - strength * np.clip(r2 / 2, 0, 1) ** 1.3)[..., None]


def vignette(frame: np.ndarray, strength: float = 0.5) -> np.ndarray:
    return frame * _vignette(round(strength, 2))


def flash(frame: np.ndarray, amount: float, color=(255, 255, 255)) -> np.ndarray:
    a = float(np.clip(amount, 0, 1))
    if a <= 0:
        return frame
    return frame * (1 - a) + np.array(color, np.float32) * a
