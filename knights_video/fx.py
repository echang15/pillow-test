"""Per-frame effects. numpy functions take and return HxWx3 uint8 arrays."""
from functools import lru_cache

import numpy as np
from PIL import Image


def grain(frame: np.ndarray, seed: int, strength: float = 0.06) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = frame.shape[:2]
    # Half-res noise shared across 2x2 blocks: reads as film grain and stays compressible.
    small = rng.standard_normal(((h + 1) // 2, (w + 1) // 2, 1), dtype=np.float32) * (255 * strength)
    noise = np.repeat(np.repeat(small, 2, axis=0), 2, axis=1)[:h, :w]
    return np.clip(frame.astype(np.float32) + noise, 0, 255).astype(np.uint8)


@lru_cache(maxsize=4)
def _vignette_mask(h: int, w: int, strength: float) -> np.ndarray:
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = ((xs - w / 2) / (w / 2)) ** 2 + ((ys - h / 2) / (h / 2)) ** 2
    return (1 - strength * np.clip(r2 / 2, 0, 1) ** 1.2)[..., None]


def vignette(frame: np.ndarray, strength: float = 0.5) -> np.ndarray:
    return (frame.astype(np.float32) * _vignette_mask(*frame.shape[:2], strength)).astype(np.uint8)


def flash(frame: np.ndarray, amount: float) -> np.ndarray:
    """Blend toward white; amount in [0, 1]."""
    a = float(np.clip(amount, 0.0, 1.0))
    return np.round(frame.astype(np.float32) * (1 - a) + 255 * a).astype(np.uint8)


def shake(img: Image.Image, magnitude: int, seed: int) -> Image.Image:
    if magnitude <= 0:
        return img
    rng = np.random.default_rng(seed)
    dx, dy = (int(v) for v in rng.integers(-magnitude, magnitude + 1, size=2))
    return img.transform(img.size, Image.AFFINE, (1, 0, dx, 0, 1, dy))
