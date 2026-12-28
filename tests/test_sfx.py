import numpy as np
import pytest

from knights_video import sfx
from knights_video.timeline import DROP, DURATION_S, HITS, PEAK, CLIMAX


def test_cues_are_inside_the_video_and_cover_the_hits():
    cues = sfx.cues()
    assert all(0 <= t < DURATION_S for t, _, _ in cues)
    impacts = [t for t, n, _ in cues if n == "impact"]
    assert impacts == sorted(HITS)
    assert any(n == "horn" and t == CLIMAX for t, n, _ in cues)
    assert any(n == "riser" and abs(t + o["dur"] - PEAK) < 1e-6 for t, n, o in cues)


def test_sfx_stem_has_energy_on_the_drop():
    buf = sfx.render_sfx()
    assert buf.shape == (int(DURATION_S * sfx.SR), 2)
    a = int(DROP * sfx.SR)
    loud = np.sqrt(np.mean(buf[a:a + sfx.SR // 4] ** 2))
    quiet = np.sqrt(np.mean(buf[int(5 * sfx.SR):int(5.25 * sfx.SR)] ** 2))
    assert loud > 10 * quiet


def test_mix_is_limited_and_ends_silent():
    out = sfx.mix()
    assert np.abs(out).max() <= 1.0
    assert np.abs(out[-100:]).max() < 0.01


@pytest.mark.parametrize("make", [lambda: sfx.impact(1), lambda: sfx.crackle(2), lambda: sfx.whoosh(3), sfx.slam,
                                  lambda: sfx.riser(1.0), sfx.goal_horn, lambda: sfx.crowd(1.0)])
def test_each_sound_is_finite_and_not_silent(make):
    s = make()
    assert np.isfinite(s).all() and np.abs(s).max() > 0.01
