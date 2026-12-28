import json
import subprocess

import numpy as np
import pytest

from knights_video.sfx import SR, write_wav
from knights_video.encode import encode
from knights_video.timeline import DURATION_S, N_FRAMES


def _probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _stub(i):
    return np.full((1080, 1920, 3), i * 8 % 256, dtype=np.uint8)


def test_encode_stub_render_produces_expected_stream(tmp_path):
    wav, mp4 = tmp_path / "a.wav", tmp_path / "v.mp4"
    write_wav(str(wav), np.zeros((SR, 2), dtype=np.float32))
    encode(str(mp4), str(wav), render=_stub, n_frames=30, scale=0.25)
    info = _probe(mp4)
    streams = {s["codec_type"]: s for s in info["streams"]}
    assert streams["video"]["codec_name"] == "h264" and streams["audio"]["codec_name"] == "aac"
    assert int(streams["video"]["nb_read_frames"]) == 30
    assert (streams["video"]["width"], streams["video"]["height"]) == (480, 270)
    assert float(info["format"]["duration"]) == pytest.approx(1.0, abs=0.05)


def test_encode_missing_ffmpeg_raises_runtime_error(tmp_path, monkeypatch):
    wav = tmp_path / "a.wav"
    write_wav(str(wav), np.zeros((SR, 2), dtype=np.float32))
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr("knights_video.encode.FFMPEG", "ffmpeg")
    with pytest.raises(RuntimeError, match="ffmpeg"):
        encode(str(tmp_path / "v.mp4"), str(wav), render=_stub, n_frames=3, scale=0.25)


@pytest.mark.slow
def test_full_build_verifies(tmp_path):
    from build import main
    out = tmp_path / "full.mp4"
    main(["--out", str(out)])
    info = _probe(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert (v["width"], v["height"]) == (1920, 1080)
    assert v["r_frame_rate"] == "30/1" and int(v["nb_read_frames"]) == N_FRAMES
    assert float(info["format"]["duration"]) == pytest.approx(DURATION_S, abs=0.1)
    assert v["codec_name"] == "h264" and a["codec_name"] == "aac"


def _raising_render(i):
    if i == 5:
        raise ValueError("render blew up")
    return _stub(i)


def test_failed_render_leaves_no_truncated_output(tmp_path):
    wav, mp4 = tmp_path / "a.wav", tmp_path / "v.mp4"
    write_wav(str(wav), np.zeros((SR, 2), dtype=np.float32))
    with pytest.raises(ValueError, match="blew up"):
        encode(str(mp4), str(wav), render=_raising_render, n_frames=30, scale=0.25)
    assert not mp4.exists()
    assert list(tmp_path.glob("*.mp4")) == []


def test_parallel_render_keeps_frame_order(tmp_path):
    wav, mp4 = tmp_path / "a.wav", tmp_path / "v.mp4"
    write_wav(str(wav), np.zeros((SR, 2), dtype=np.float32))
    encode(str(mp4), str(wav), render=_stub, n_frames=30, scale=0.25, workers=3)
    assert int(next(s for s in _probe(mp4)["streams"] if s["codec_type"] == "video")["nb_read_frames"]) == 30


def test_failed_render_keeps_previous_good_output(tmp_path):
    wav, mp4 = tmp_path / "a.wav", tmp_path / "v.mp4"
    write_wav(str(wav), np.zeros((SR, 2), dtype=np.float32))
    mp4.write_bytes(b"previous good render")
    with pytest.raises(ValueError):
        encode(str(mp4), str(wav), render=_raising_render, n_frames=30, scale=0.25)
    assert mp4.read_bytes() == b"previous good render"
