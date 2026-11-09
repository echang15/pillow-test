"""Photo loading, cover-cropping and the black-and-white broadcast grade."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PHOTO_DIR = ROOT / "assets" / "photos"
DEFAULT_SHORTLIST = ROOT / "assets" / "shortlist.json"


def cover_crop(img: Image.Image, size: tuple[int, int], focus: tuple[float, float] = (0.5, 0.5),
               zoom: float = 1.0) -> Image.Image:
    """Fill `size` exactly (no bars, no distortion), cropping around `focus`; zoom >= 1 crops tighter."""
    tw, th = size
    sw, sh = img.size
    crop_w, crop_h = tw / (max(tw / sw, th / sh) * zoom), th / (max(tw / sw, th / sh) * zoom)
    cx = min(max(focus[0] * sw, crop_w / 2), sw - crop_w / 2)
    cy = min(max(focus[1] * sh, crop_h / 2), sh - crop_h / 2)
    box = (cx - crop_w / 2, cy - crop_h / 2, cx + crop_w / 2, cy + crop_h / 2)
    return img.convert("RGB").resize(size, Image.LANCZOS, box=box)


def grade_bw(img: Image.Image) -> Image.Image:
    """High-contrast, slightly darkened black and white, returned as RGB."""
    g = np.asarray(img.convert("L"), dtype=np.float32) / 255.0
    g = np.clip((g - 0.5) * 1.45 + 0.5, 0, 1) ** 1.25 * 0.92
    out = (g * 255).astype(np.uint8)
    return Image.fromarray(np.stack([out] * 3, axis=-1))


def load_shortlist(path: str = str(DEFAULT_SHORTLIST)) -> list[dict]:
    entries = json.loads(Path(path).read_text())
    for e in entries:
        if not (PHOTO_DIR / e["file"]).exists():
            raise FileNotFoundError(f"Shortlisted photo missing: {PHOTO_DIR / e['file']}. Run scripts/fetch_assets.py")
    return entries


def load_photo(entry: dict) -> Image.Image:
    return Image.open(PHOTO_DIR / entry["file"]).convert("RGB")
