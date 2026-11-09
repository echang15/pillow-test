"""Palette, font loading and fitted text drawing for the broadcast look."""
from functools import lru_cache
from pathlib import Path

from PIL import ImageDraw, ImageFont

FONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "BarlowCondensed-ExtraBold.ttf"

PALETTE = {
    "green_dark": (10, 61, 39),
    "ink": (6, 23, 15),
    "green": (31, 166, 90),
    "gold": (254, 184, 28),
    "ice": (244, 250, 246),
}


@lru_cache(maxsize=None)
def load_font(size: int) -> ImageFont.FreeTypeFont:
    if not Path(FONT_PATH).exists():
        raise FileNotFoundError(f"Font missing: {FONT_PATH}. Run scripts/fetch_assets.py")
    return ImageFont.truetype(str(FONT_PATH), size)


def _measure(draw: ImageDraw.ImageDraw, text: str, font, tracking: int) -> tuple[int, int, int, int]:
    """Bounding box of tracked text drawn at origin (0, 0)."""
    width = 0
    top, bottom = 10**6, -(10**6)
    for ch in text:
        l, t, r, b = draw.textbbox((0, 0), ch, font=font)
        width += draw.textlength(ch, font=font) + tracking
        top, bottom = min(top, t), max(bottom, b)
    return 0, top, int(width - tracking), bottom


def draw_text_fit(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int],
                  max_size: int, fill: tuple[int, int, int], tracking: int = 4) -> tuple[int, int, int, int]:
    """Draw uppercase text centered in box, shrinking the font until it fits."""
    text = text.upper()
    x0, y0, x1, y1 = box
    size = max_size
    while True:
        font = load_font(size)
        l, t, r, b = _measure(draw, text, font, tracking)
        if (r - l <= x1 - x0 and b - t <= y1 - y0) or size <= 8:
            break
        size -= 2
    ox = x0 + (x1 - x0 - (r - l)) // 2
    oy = y0 + (y1 - y0 - (b - t)) // 2 - t
    x = ox
    for ch in text:
        draw.text((x, oy), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + tracking
    return ox, oy + t, ox + (r - l), oy + b
