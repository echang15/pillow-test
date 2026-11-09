import json

import numpy as np
import pytest
from PIL import Image, ImageDraw

from knights_video.photos import cover_crop, grade_bw, load_shortlist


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


def test_grade_bw_is_grayscale_rgb():
    img = Image.fromarray(np.random.default_rng(0).integers(0, 255, (50, 50, 3), dtype=np.uint8))
    out = grade_bw(img)
    arr = np.array(out)
    assert out.mode == "RGB"
    assert (arr[..., 0] == arr[..., 1]).all() and (arr[..., 1] == arr[..., 2]).all()


def test_shortlist_missing_photo_raises(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps([{"file": "does-not-exist.jpg", "focus": [0.5, 0.5], "role": "action"}]))
    with pytest.raises(FileNotFoundError, match="does-not-exist.jpg"):
        load_shortlist(str(p))


def test_shortlist_has_no_opponent_closeups_and_centers_its_players():
    entries = {e["file"]: e for e in load_shortlist()}
    for n in (14, 16, 32, 33):  # frames centered on the opposing goalie / opponent jersey backs
        assert f"knightschamps-{n}.jpg" not in entries
    assert entries["knightschamps-6.jpg"]["focus"][0] <= 0.45  # player stands left of center
