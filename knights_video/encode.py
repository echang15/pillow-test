"""Pipe rendered frames to ffmpeg and mux the synthesized audio into an MP4."""
import os
import shutil
import subprocess
import sys

from .scenes import render_frame
from .timeline import FPS, H, N_FRAMES, W

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def encode(out_path: str, wav_path: str, render=render_frame, n_frames: int = N_FRAMES, scale: float = 1.0) -> None:
    out_w, out_h = (round(W * scale / 2) * 2, round(H * scale / 2) * 2)
    tmp_path = f"{out_path}.part.mp4"  # an existing good file is only replaced when the encode succeeds
    cmd = [FFMPEG, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav_path,
           "-vf", f"scale={out_w}:{out_h}:flags=lanczos",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24" if scale >= 1 else "28", "-preset", "medium",
           "-c:a", "aac", "-b:a", "192k", "-t", f"{n_frames / FPS:.6f}", tmp_path]
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError as e:
        raise RuntimeError(f"ffmpeg not found ({FFMPEG}); install it and put it on PATH") from e
    try:
        for i in range(n_frames):
            proc.stdin.write(render(i).tobytes())
            if i % 100 == 0:
                print(f"frame {i}/{n_frames}", file=sys.stderr, flush=True)
        proc.stdin.close()
    except BrokenPipeError:
        pass
    except BaseException:
        proc.kill()
        proc.wait()
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise
    err = proc.stderr.read().decode(errors="replace")
    if proc.wait() != 0:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise RuntimeError(f"ffmpeg failed:\n{err}")
    os.replace(tmp_path, out_path)
