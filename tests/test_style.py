import pytest
from PIL import Image, ImageDraw

from knights_video import style


def test_load_font_missing_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(style, "FONT_PATH", tmp_path / "nope.ttf")
    style.load_font.cache_clear()
    with pytest.raises(FileNotFoundError, match="nope.ttf"):
        style.load_font(40)
    style.load_font.cache_clear()


def test_text_fit_shrinks_long_word():
    img = Image.new("RGB", (800, 200))
    box = (100, 20, 500, 180)
    bbox = style.draw_text_fit(ImageDraw.Draw(img), "SUPERCALIFRAGILISTIC", box, 160, (255, 255, 255))
    assert bbox[0] >= box[0] and bbox[2] <= box[2]


def test_text_fit_uppercases():
    img = Image.new("RGB", (800, 200))
    bbox = style.draw_text_fit(ImageDraw.Draw(img), "lace up", (0, 0, 800, 200), 100, (255, 255, 255))
    assert bbox[2] > bbox[0] and bbox[3] > bbox[1]
    assert img.getbbox() is not None
