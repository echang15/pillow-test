"""Build the Knights hype video: python build.py [--preview] [--web] [--out PATH]

Writes out/knights-hype.mp4 (1080p, the music plus sound design). --preview renders half size.
--web also writes the site's files: out/knights-hype-web.mp4 (1080p capped at ~4.5 Mbps; the master's
grain makes it huge), out/knights-hype-loop.mp4 (540p, silent: the second drop's montage, the home
hero's background) and out/knights-hype-poster.jpg (the LACE UP end card).
"""
import argparse
import os
import subprocess
from pathlib import Path

from PIL import Image

from knights_video.encode import FFMPEG, encode
from knights_video.scenes import render_frame
from knights_video.sfx import mix, write_wav
from knights_video.timeline import BEAT_S, FINISH, FPS, PEAK, CLIMAX

OUT_DIR = Path(__file__).resolve().parent / "out"
LOOP = (PEAK + 0.35, CLIMAX - BEAT_S / 2)   # strips and the rush, without the drop's white flash


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true", help="half-resolution, smaller file")
    ap.add_argument("--web", action="store_true", help="also write the hero loop and poster")
    ap.add_argument("--out", help="output MP4 path")
    args = ap.parse_args(argv)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else OUT_DIR / ("knights-hype-preview.mp4" if args.preview else "knights-hype.mp4")
    wav = OUT_DIR / "soundtrack.wav"
    write_wav(str(wav), mix())
    encode(str(out), str(wav), scale=0.5 if args.preview else 1.0, workers=os.cpu_count() or 1)
    print(f"wrote {out}")
    if args.web:
        web = OUT_DIR / "knights-hype-web.mp4"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(out), "-vf", "hqdn3d=1.5:1.5:4:4",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-maxrate", "4500k", "-bufsize", "9000k",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(web)], check=True)
        loop = OUT_DIR / "knights-hype-loop.mp4"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{LOOP[0]:.3f}", "-to", f"{LOOP[1]:.3f}", "-i", str(out),
                        "-an", "-vf", "scale=960:540:flags=lanczos,hqdn3d=2:2:4:4", "-c:v", "libx264", "-crf", "27", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(loop)], check=True)
        poster = OUT_DIR / "knights-hype-poster.jpg"
        Image.fromarray(render_frame(round((FINISH + 1.4) * FPS))).save(poster, quality=85)
        print(f"wrote {web}, {loop} and {poster}")


if __name__ == "__main__":
    main()
