import numpy as np
import pytest

from knights_video import cast, look, scenes
from knights_video.timeline import BEAT_S, BREAK, DROP, FPS, H, HUSH, N_FRAMES, PEAK, RUSH, SECTIONS, W


def frame_at(t):
    return scenes.render_frame(round(t * FPS))


@pytest.mark.parametrize("name,start", SECTIONS)
def test_every_section_renders(name, start):
    out = frame_at(start + 0.2)
    assert out.shape == (H, W, 3) and out.dtype == np.uint8


def test_render_frame_is_deterministic():
    i = round((DROP + 1.3) * FPS)
    assert (scenes.render_frame(i) == scenes.render_frame(i)).all()


def test_the_hush_is_dark_and_the_last_frame_is_black():
    assert frame_at(HUSH + 0.2).mean() < 30
    assert scenes.render_frame(N_FRAMES - 1).mean() < 8


def test_drops_open_on_a_flash():
    assert frame_at(DROP + 0.01).mean() > 200
    assert frame_at(PEAK + 0.01).mean() > 180


def test_cuts_land_on_beats_in_the_drop():
    """A new shot every beat: the picture changes across a beat line far more than within a beat."""
    t = DROP + 4 * BEAT_S * 2 + BEAT_S * 2  # bar 10, beat 2 -> 3, both stills, no whip
    within = np.abs(frame_at(t + 0.15).astype(int) - frame_at(t + 0.3).astype(int)).mean()
    across = np.abs(frame_at(t + 0.3).astype(int) - frame_at(t + BEAT_S + 0.15).astype(int)).mean()
    assert across > 2 * within


def test_slot_tables_tile_the_drop():
    slots = scenes.DROP_SLOTS
    assert slots[0][0] == pytest.approx(DROP)
    for a, b in zip(slots, slots[1:]):
        assert a[0] + a[1] == pytest.approx(b[0])
    assert slots[-1][0] + slots[-1][1] == pytest.approx(BREAK)


def test_cast_fills_every_slot_and_words_never_repeat():
    assert len(cast.RUSH) == round((scenes.CLIMAX - RUSH) / BEAT_S)
    assert len(cast.BREAK) == round((scenes.BUILD - BREAK) / (2 * BEAT_S))
    assert len(cast.BUILD) == 8 and len(cast.STRIPS) == 4
    words = list(cast.DROP_WORDS) + list(cast.BUILD_WORDS) + list(cast.RUSH_WORDS) + list(cast.CLIMAX_WORDS)
    assert len(set(words)) == len(words)
    assert "LACE UP" not in words  # reserved for the end card


def test_no_photo_is_used_twice():
    files = [p.resolve() for s in cast.all_shots() for p in cast.source_paths(s.src)]
    assert len(files) == len(set(files))


def test_no_championship_brag():
    """No trophy shots and no championship titles: that win was a decade ago."""
    words = " ".join(cast.DROP_WORDS + cast.BUILD_WORDS + cast.RUSH_WORDS + cast.CLIMAX_WORDS)
    assert "CHAMPION" not in words
    assert not any("cup-" in s.src for s in cast.all_shots())


def test_never_our_goalie_getting_scored_on():
    files = {p.stem for s in cast.all_shots() for p in cast.source_paths(s.src)}
    assert not files & {f"_EHC{n}" for n in range(7237, 7244)}


def test_every_shot_has_its_files():
    for s in cast.all_shots():
        assert all(p.exists() for p in cast.source_paths(s.src)), s.src


def test_pingpong_runs_a_burst_forward_then_back():
    assert [scenes.pingpong(i, 4) for i in range(8)] == [0, 1, 2, 3, 2, 1, 0, 1]
    assert scenes.pingpong(5, 1) == 0


def test_effects_keep_shape():
    f = np.full((H, W, 3), 100, np.float32)
    for out in (look.whip(f, 0.5), look.zoom_blur(f, 0.5), look.rgb_split(f, 4), look.shift(f, 30, -10),
                look.vignette(f), look.flash(f, 0.5), look.grain(f, 1)):
        assert out.shape == f.shape
    assert (look.flash(f, 1.0) == 255).all()
    assert (look.flash(f, 0.0) == f).all()


def test_grain_is_coarse_so_video_stays_compressible():
    out = look.grain(np.full((H, W, 3), 100, np.float32), 3)
    assert (out[0::2, 0::2] == out[1::2, 1::2]).all()
    assert out.std() > 1.0
