"""Turn the 2016-04-06 championship bursts into stop-motion animations.

    python scripts/champ_bursts.py <picks.json> <decoded-frames-dir> <web-out-dir>

picks.json: [{"name", "kind", "first", "last", "focus": [x, y], "zoom"}], frame numbers of _EHC####.
decoded-frames-dir: full-size JPEGs named _EHC####.jpg (decoded from the NEFs with `sips`).

For each burst:
  1. steady: the camera's pan between frames is measured (phase correlation on the rink) and the crop
     follows it, so the rink holds still and the players move;
  2. grade: one correction per burst, fitted on its middle frame (ice set to white, levels, contrast,
     a touch of saturation), applied to every frame after evening out exposure flicker; so a loop
     never flickers and all bursts share one look;
  3. writes 1920x1080 frames to assets/bursts/<name>/NN.jpg (for the hype video) and a silent 1280x720
     looping MP4 + poster to <web-out-dir> (for the site).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FRAMES_OUT = ROOT / "assets" / "bursts"
W, H = 1920, 1080
FPS = 8


def gray_small(img: Image.Image, width: int = 640) -> np.ndarray:
    g = img.convert("L").resize((width, round(img.height * width / img.width)), Image.BILINEAR)
    return np.asarray(g, np.float32)


def shift_between(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Translation (dx, dy) that moves b onto a, and how sharp the match is (peak / mean)."""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    fa, fb = np.fft.fft2((a - a.mean()) * win), np.fft.fft2((b - b.mean()) * win)
    r = fa * np.conj(fb)
    corr = np.abs(np.fft.ifft2(r / (np.abs(r) + 1e-6)))
    y, x = np.unravel_index(np.argmax(corr), corr.shape)
    if y > a.shape[0] // 2: y -= a.shape[0]
    if x > a.shape[1] // 2: x -= a.shape[1]
    return float(x), float(y), float(corr.max() / (corr.mean() + 1e-9))


def offsets(frames: list[Image.Image]) -> list[tuple[float, float]]:
    """Each frame's camera offset from the middle frame, in full-size pixels (0 where the match is weak)."""
    small = [gray_small(f) for f in frames]
    k = frames[0].width / small[0].shape[1]
    mid = len(frames) // 2
    out = []
    for i, s in enumerate(small):
        if i == mid:
            out.append((0.0, 0.0)); continue
        dx, dy, sharp = shift_between(small[mid], s)
        ok = sharp > 12 and abs(dx) < 0.12 * s.shape[1] and abs(dy) < 0.12 * s.shape[0]
        out.append((-dx * k, -dy * k) if ok else (0.0, 0.0))
    return out


def crop(img: Image.Image, focus, zoom: float, off) -> Image.Image:
    """16:9 window of 1/zoom of the frame's width around focus, moved with the camera."""
    cw = img.width / zoom
    ch = cw * H / W
    if ch > img.height:
        ch = img.height; cw = ch * W / H
    cx = focus[0] * img.width + off[0]
    cy = focus[1] * img.height + off[1]
    x0 = min(max(cx - cw / 2, 0), img.width - cw)
    y0 = min(max(cy - ch / 2, 0), img.height - ch)
    return img.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


def fit_grade(ref: np.ndarray) -> dict:
    """One burst's correction, from its middle frame (float RGB 0..1)."""
    lum = ref @ np.array([0.299, 0.587, 0.114], np.float32)
    sat = ref.max(-1) - ref.min(-1)
    ice = (lum > np.percentile(lum, 85)) & (sat < 0.12)
    white = ref[ice].mean(0) if ice.sum() > 500 else np.percentile(ref.reshape(-1, 3), 97, axis=0)
    target = np.array([0.95, 0.96, 0.97], np.float32)  # ice: bright and a hair cool
    gain = target / np.maximum(white, 1e-3)
    bal = np.clip(ref * gain, 0, 1)
    lb = bal @ np.array([0.299, 0.587, 0.114], np.float32)
    black = float(np.percentile(lb, 0.8))
    return {"gain": gain, "black": black}


def apply_grade(rgb: np.ndarray, g: dict) -> np.ndarray:
    x = np.clip(rgb * g["gain"], 0, 1)
    x = np.clip((x - g["black"]) / (1 - g["black"]), 0, 1)
    x = x + 0.22 * x * (1 - x) * (2 * x - 1)  # gentle S-curve: darker darks, brighter lights, ends fixed
    x = np.clip(x, 0, 1)
    lum = (x @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
    return np.clip(lum + (x - lum) * 1.15, 0, 1)  # +15% saturation: greens and gold pop


def even_flicker(frames: list[np.ndarray]) -> list[np.ndarray]:
    """Scale each frame's channels so their medians match the middle frame (arena light flicker)."""
    mid = frames[len(frames) // 2]
    ref = np.median(mid.reshape(-1, 3), 0)
    out = []
    for f in frames:
        m = np.median(f.reshape(-1, 3), 0)
        out.append(np.clip(f * np.clip(ref / np.maximum(m, 1e-3), 0.85, 1.18), 0, 1))
    return out


def loop_order(n: int) -> list[int]:
    """Forward, hold on the peak frame, then back: a seamless stop-motion loop."""
    fwd = list(range(n))
    return fwd + [n - 1] * 3 + fwd[-2:0:-1] + [0]


def main(picks_path: str, src_dir: str, web_dir: str) -> None:
    picks = json.loads(Path(picks_path).read_text())
    web = Path(web_dir); web.mkdir(parents=True, exist_ok=True)
    for p in picks:
        names = [f"_EHC{n}" for n in range(p["first"], p["last"] + 1) if (Path(src_dir) / f"_EHC{n}.jpg").exists()]
        imgs = [Image.open(Path(src_dir) / f"{n}.jpg").convert("RGB") for n in names]
        offs = offsets(imgs)
        crops = [np.asarray(crop(im, p["focus"], p["zoom"], o), np.float32) / 255 for im, o in zip(imgs, offs)]
        crops = even_flicker(crops)
        g = fit_grade(crops[len(crops) // 2])
        graded = [(apply_grade(c, g) * 255 + 0.5).astype(np.uint8) for c in crops]
        out = FRAMES_OUT / p["name"]; out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.jpg"): old.unlink()
        for i, a in enumerate(graded):
            Image.fromarray(a).save(out / f"{i:02d}.jpg", quality=92)
        (out / "source.json").write_text(json.dumps({"frames": names, "focus": p["focus"], "zoom": p["zoom"], "kind": p["kind"]}))
        # web loop: 1280x720, forward-hold-back, silent, starts fast
        order = loop_order(len(graded))
        with tempfile.TemporaryDirectory() as t:
            for i, k in enumerate(order):
                Image.fromarray(graded[k]).resize((1280, 720), Image.LANCZOS).save(f"{t}/{i:03d}.jpg", quality=95)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{t}/%03d.jpg",
                            "-c:v", "libx264", "-crf", "23", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                            "-an", str(web / f"{p['name']}.mp4")], check=True)
        Image.fromarray(graded[-1]).resize((1280, 720), Image.LANCZOS).save(web / f"{p['name']}.jpg", quality=84)
        shift = max(abs(v) for o in offs for v in o)
        print(f"{p['name']:18s} {len(names)} frames, loop {len(order) / FPS:.1f}s, max camera shift {shift:.0f}px, "
              f"{(web / (p['name'] + '.mp4')).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(*sys.argv[1:4])
