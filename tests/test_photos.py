import json

import numpy as np
import pytest
from PIL import Image, ImageDraw

from knights_video.photos import cover_crop, grade_photo, load_shortlist


def _circle_img(size):
    img = Image.new("RGB", size, (0, 0, 0))
    r = min(size) // 4
    cx, cy = size[0] // 2, size[1] // 2
    ImageDraw.Draw(img).ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255))
    return img


@pytest.mark.parametrize("size", [(600, 399), (533, 800)])
def test_cover_crop_landscape_and_portrait(size):
    assert cover_crop(_circle_img(size), (1920, 1080)).size == (1920, 1080)


def test_cover_crop_no_distortion():
    out = np.array(cover_crop(_circle_img((600, 399)), (1920, 1080)).convert("L")) > 128
    ys, xs = np.where(out)
    w, h = xs.max() - xs.min(), ys.max() - ys.min()
    assert 0.95 < w / h < 1.05


def test_cover_crop_zoom_is_tighter():
    grad = Image.fromarray(np.tile(np.linspace(0, 255, 600, dtype=np.uint8), (400, 1))).convert("RGB")
    a = np.array(cover_crop(grad, (320, 180), zoom=1.0)).astype(int)
    b = np.array(cover_crop(grad, (320, 180), zoom=2.0)).astype(int)
    assert np.abs(a - b).mean() > 1.0
    # tighter crop spans a narrower slice of the gradient
    assert np.ptp(b[..., 0]) < np.ptp(a[..., 0])


def test_grade_photo_is_desaturated_but_keeps_color():
    rng = np.random.default_rng(0)
    src = Image.fromarray(rng.integers(0, 255, (50, 50, 3), dtype=np.uint8))
    out = grade_photo(src)

    def chroma(im):
        arr = np.asarray(im).astype(int)
        return (arr.max(axis=2) - arr.min(axis=2)).mean()

    assert out.mode == "RGB"
    assert chroma(out) > 10  # some color still shows
    assert chroma(out) < 0.7 * chroma(src)  # but clearly muted


def test_shortlist_missing_photo_raises(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps([{"file": "does-not-exist.jpg", "focus": [0.5, 0.5], "role": "action"}]))
    with pytest.raises(FileNotFoundError, match="does-not-exist.jpg"):
        load_shortlist(str(p))


def test_hd_shortlist_has_stills_bursts_strips_and_a_trophy_burst():
    by_role = {}
    for e in load_shortlist():
        by_role.setdefault(e["role"], []).append(e)
    assert len(by_role["action"]) >= 12  # one still per beat in each of three still bars
    assert len(by_role["burst"]) >= 3 and all(len(e["frames"]) >= 3 for e in by_role["burst"])
    assert len(by_role["strip"]) % 3 == 0 and all(len(e["frames"]) >= 3 for e in by_role["strip"])
    assert len(by_role["trophy"]) == 1 and len(by_role["trophy"][0]["frames"]) >= 6


def test_entry_dir_points_at_pre_graded_burst_frames(tmp_path, monkeypatch):
    """An entry with "dir" reads its frames from assets/<dir>/ (champ_bursts.py output), not photos-hd."""
    from knights_video import photos
    d = tmp_path / "assets" / "bursts" / "x"
    d.mkdir(parents=True)
    for k in range(3):
        Image.new("RGB", (64, 36), (k * 80, 0, 0)).save(d / f"{k:02d}.jpg")
    monkeypatch.setattr(photos, "ROOT", tmp_path)
    entry = {"dir": "bursts/x", "frames": ["00.jpg", "01.jpg", "02.jpg"], "focus": [0.5, 0.5], "role": "burst"}
    p = tmp_path / "s.json"
    p.write_text(json.dumps([entry]))
    assert photos.load_shortlist(str(p)) == [entry]
    frames = photos.load_frames(entry)
    assert [f.getpixel((5, 5))[0] // 80 for f in frames] == [0, 1, 2]
    assert photos.load_photo(entry).size == (64, 36)
    entry2 = dict(entry, frames=["00.jpg", "09.jpg"])
    p.write_text(json.dumps([entry2]))
    with pytest.raises(FileNotFoundError, match="09.jpg"):
        photos.load_shortlist(str(p))


def test_hd_shortlist_uses_the_new_championship_animations():
    dirs = {e.get("dir") for e in load_shortlist()}
    assert {"bursts/crash-the-net", "bursts/the-shot", "bursts/cup-roar", "bursts/cup-yell", "bursts/cup-beard", "bursts/cup-overhead"} <= dirs
