import wave

import numpy as np
import pytest

from knights_video.audio import synth_track, write_wav
from knights_video.timeline import BAR_S, BEAT_S, SAMPLE_RATE, beat_time


@pytest.fixture(scope="module")
def track():
    return synth_track()


def rms(track, t, dur):
    a = int(t * SAMPLE_RATE)
    seg = track[a:a + int(dur * SAMPLE_RATE)]
    return float(np.sqrt(np.mean(seg ** 2)))


def test_length_is_exactly_30s(track):
    assert len(track) == SAMPLE_RATE * 30
    assert track.shape[1] == 2


def test_no_clipping_or_nan(track):
    assert np.isfinite(track).all()
    assert np.abs(track).max() <= 0.98


def test_kick_lands_on_beats_in_build(track):
    first_beat = int(3.75 / BEAT_S) + 1
    for n in range(first_beat, first_beat + 16):
        on = rms(track, beat_time(n), 0.04)
        off = rms(track, beat_time(n) + BEAT_S / 2, 0.04)
        assert on > 2 * off, f"beat {n}: on={on:.3f} off={off:.3f}"


def test_peak_louder_than_open(track):
    assert rms(track, 8 * BAR_S, 5 * BAR_S) > 2 * rms(track, 0, 2 * BAR_S)


def test_ends_silent(track):
    assert rms(track, 29.8, 0.2) < 0.01


def test_write_wav_roundtrip(track, tmp_path):
    path = tmp_path / "t.wav"
    write_wav(str(path), track[:SAMPLE_RATE])
    with wave.open(str(path)) as w:
        assert w.getnchannels() == 2
        assert w.getframerate() == 44100
        assert w.getnframes() == SAMPLE_RATE
