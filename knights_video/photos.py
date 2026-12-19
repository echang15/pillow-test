"""Photo loading, cover-cropping and the desaturated broadcast grade."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
# Full-resolution frames from the championship night (scripts/import_hd.py). An entry is a still
# ({"file": ...}) or a burst played as stop-motion ({"frames": [...]}); role says where it is used.
PHOTO_DIR = ROOT / "assets" / "photos-hd"
DEFAULT_SHORTLIST = ROOT / "assets" / "shortlist-hd.json"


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


SATURATION = 0.5  # 0 = black and white, 1 = original color


def grade_photo(img: Image.Image) -> Image.Image:
    """High-contrast, slightly darkened, desaturated color (some color still shows), returned as RGB."""
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    lum = (rgb * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=2, keepdims=True)
    muted = lum + (rgb - lum) * SATURATION
    graded = np.clip((muted - 0.5) * 1.45 + 0.5, 0, 1) ** 1.25 * 0.92
    return Image.fromarray((graded * 255).astype(np.uint8))


def _dir(entry: dict) -> Path:
    """Where an entry's files are: photos-hd, or assets/<dir> for pre-graded animation frames
    (scripts/champ_bursts.py writes assets/bursts/<name>/NN.jpg)."""
    return ROOT / "assets" / entry["dir"] if "dir" in entry else PHOTO_DIR


def load_shortlist(path: str = str(DEFAULT_SHORTLIST)) -> list[dict]:
    entries = json.loads(Path(path).read_text())
    for e in entries:
        for name in e.get("frames", [e.get("file")]):
            if not (_dir(e) / name).exists():
                raise FileNotFoundError(f"Shortlisted photo missing: {_dir(e) / name}. Run scripts/import_hd.py or scripts/champ_bursts.py")
    return entries


def load_photo(entry: dict) -> Image.Image:
    return Image.open(_dir(entry) / entry.get("file", entry.get("frames", [None])[0])).convert("RGB")


def load_frames(entry: dict) -> list[Image.Image]:
    """Every frame of a burst (a still is a one-frame burst)."""
    return [Image.open(_dir(entry) / n).convert("RGB") for n in entry.get("frames", [entry.get("file")])]
