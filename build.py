"""Build the Knights hype video: python build.py [--preview] [--out PATH]"""
import argparse
from pathlib import Path

from knights_video.audio import synth_track, write_wav
from knights_video.encode import encode

OUT_DIR = Path(__file__).resolve().parent / "out"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true", help="half-resolution, smaller file")
    ap.add_argument("--out", help="output MP4 path")
    args = ap.parse_args(argv)
    out = Path(args.out) if args.out else OUT_DIR / ("knights-hype-preview.mp4" if args.preview else "knights-hype.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = OUT_DIR / "beat.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    write_wav(str(wav), synth_track())
    encode(str(out), str(wav), scale=0.5 if args.preview else 1.0)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
