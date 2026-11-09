import pytest

from knights_video.timeline import (
    BEAT_S, DURATION_S, N_FRAMES, beat_phase, beat_time, section_at,
)


def test_duration_is_exactly_30s():
    assert DURATION_S == 30.0
    assert N_FRAMES == 900


def test_beat_time_spacing():
    assert beat_time(1) - beat_time(0) == pytest.approx(60 / 128)
    assert BEAT_S == pytest.approx(60 / 128)


def test_section_boundaries():
    assert section_at(0.0) == "open"
    assert section_at(3.76) == "build"
    assert section_at(15.0) == "peak"
    assert section_at(24.4) == "finish"
    assert section_at(29.99) == "finish"


def test_beat_phase_range():
    for k in range(1000):
        assert 0.0 <= beat_phase(k * 0.03) < 1.0
