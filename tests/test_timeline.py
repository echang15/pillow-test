import pytest

from knights_video.timeline import (BAR_S, BEAT_S, DROP, DURATION_S, FINISH, FIRST_BEAT, FPS, HUSH, N_FRAMES, PEAK,
                                    SECTIONS, beat_phase, beat_time, section_at)


def test_grid_matches_the_track():
    assert BEAT_S == pytest.approx(60 / 128)
    assert beat_time(0) == FIRST_BEAT
    # the drops measured in the music
    assert DROP == pytest.approx(15.02, abs=0.01)
    assert PEAK == pytest.approx(37.52, abs=0.01)
    assert FINISH == pytest.approx(60.02, abs=0.01)
    assert HUSH == pytest.approx(14.32, abs=0.01)


def test_duration_covers_the_final_hit_and_its_decay():
    assert DURATION_S > FINISH + 2.0
    assert N_FRAMES == round(DURATION_S * FPS)


def test_sections_run_in_order_and_start_on_the_grid():
    starts = [s for _, s in SECTIONS]
    assert starts == sorted(starts)
    for name, start in SECTIONS[1:]:
        assert section_at(start) == name
        assert section_at(start - 0.01) != name
        beats = (start - FIRST_BEAT) / BEAT_S
        assert beats == pytest.approx(round(beats * 2) / 2)  # on a beat (the hush starts on an off-beat)


def test_beat_phase_range():
    for k in range(1000):
        assert 0.0 <= beat_phase(k * 0.03) < 1.0
    assert beat_phase(beat_time(7) + 1e-6) == pytest.approx(0, abs=1e-4)
    assert BAR_S == 4 * BEAT_S
