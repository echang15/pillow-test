import numpy as np
import pytest
from PIL import Image

from knights_video import fx, scenes
from knights_video.timeline import BEAT_S, FPS, H, N_FRAMES, W, beat_time


def _frame(value=100):
    return np.full((H, W, 3), value, dtype=np.uint8)


def test_fx_preserve_shape_and_dtype():
    f = _frame()
    for out in (fx.grain(f, 1), fx.vignette(f), fx.flash(f, 0.5),
                np.asarray(fx.shake(Image.fromarray(f), 8, 1))):
        assert out.shape == f.shape and out.dtype == np.uint8


def test_flash_amount_one_is_white():
    assert (fx.flash(_frame(), 1.0) == 255).all()


def test_flash_amount_zero_is_identity():
    f = _frame()
    assert (fx.flash(f, 0.0) == f).all()


@pytest.mark.parametrize("i", [0, 450, 899])
def test_render_frame_shape_dtype(i):
    out = scenes.render_frame(i)
    assert out.shape == (H, W, 3) and out.dtype == np.uint8


def test_render_frame_is_deterministic():
    assert (scenes.render_frame(300) == scenes.render_frame(300)).all()


def test_frames_differ_across_a_beat():
    i = round(beat_time(12) * FPS)
    a = scenes.render_frame(i).astype(int)
    b = scenes.render_frame(i + round(BEAT_S / 2 * FPS)).astype(int)
    assert np.abs(a - b).mean() > 1.0


def test_first_frame_is_dark_and_last_frame_is_black():
    assert scenes.render_frame(0).mean() < 40
    assert scenes.render_frame(N_FRAMES - 1).mean() < 8


def test_logo_scale_cap():
    assert scenes.LOGO_MAX_SCALE <= 1.5


def test_slam_words_are_never_repeated():
    pairs_in_build = round((scenes.PEAK_START - scenes.BUILD_START) / (2 * BEAT_S))
    trophy_beats = round((scenes.FINISH_START - scenes.TROPHY_START) / BEAT_S)
    assert len(scenes.WORDS) >= pairs_in_build
    assert len(scenes.TROPHY_WORDS) >= trophy_beats
    shown = list(scenes.WORDS[:pairs_in_build]) + list(scenes.TROPHY_WORDS[:trophy_beats])
    assert len(set(shown)) == len(shown)
    assert "LACE UP" not in shown  # reserved for the end card


def test_grain_is_coarse_so_video_stays_compressible():
    out = fx.grain(_frame(), 3)
    assert (out[0::2, 0::2] == out[1::2, 1::2]).all()  # noise is shared across 2x2 blocks
    assert out.std() > 1.0  # but it is still visible


def test_peak_strips_are_cropped_to_their_own_width(monkeypatch):
    sizes = []
    real = scenes._shot
    monkeypatch.setattr(scenes, "_shot", lambda pair, size, *a: (sizes.append(size), real(pair, size, *a))[1])
    scenes.render_frame(round((scenes.PEAK_START + 1.0) * FPS))
    assert sizes and all(w < W for w, _ in sizes)


def test_pingpong_runs_a_burst_forward_then_back():
    assert [scenes._pingpong(i, 4) for i in range(8)] == [0, 1, 2, 3, 2, 1, 0, 1]
    assert scenes._pingpong(5, 1) == 0


def test_build_bursts_play_as_stop_motion():
    """In a burst bar the picture changes within the bar (new frames), not only on the beat."""
    t0 = scenes.BUILD_START + scenes.BAR_S  # first burst bar
    a = scenes.render_frame(round((t0 + 0.05) * FPS)).astype(int)
    b = scenes.render_frame(round((t0 + scenes.BAR_S * 0.6) * FPS)).astype(int)
    assert np.abs(a - b).mean() > 1.0
