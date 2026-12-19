"""Convert the shortlisted full-resolution raw photos (Nikon NEF) to JPEGs in assets/photos-hd.

    python scripts/import_hd.py "/path/to/2016-04-06 - Championship vs Stars" ~/Desktop

Each shortlisted name is looked up in the folders in order, as a Nikon raw (.NEF) or an exported .png/.jpg
(e.g. hand-cropped picks saved to the Desktop).

Uses macOS `sips` for raw decoding. Output is 3200px on the long edge: enough to crop tight
(zoom up to ~1.7) without upscaling a 1920x1080 frame.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "photos-hd"
SHORTLIST = ROOT / "assets" / "shortlist-hd.json"


def names() -> list[str]:
    out = []
    for e in json.loads(SHORTLIST.read_text()):
        out += e.get("frames", [e.get("file")])
    return sorted(set(out))


def convert(src_dirs: list[Path], name: str) -> str:
    dst = OUT / name
    if dst.exists():
        return f"have {name}"
    stem = Path(name).stem
    found = [d / (stem + ext) for d in src_dirs for ext in (".NEF", ".png", ".PNG", ".jpg", ".jpeg")]
    src = next((f for f in found if f.exists()), None)
    if src is None:
        raise FileNotFoundError(f"{stem}.NEF/.png/.jpg not in {[str(d) for d in src_dirs]}")
    subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "92", "-Z", "3200", str(src), "--out", str(dst)],
                   check=True, capture_output=True)
    return f"made {name}"


def main(*src: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    dirs = [Path(d).expanduser() for d in src]
    with ThreadPoolExecutor(8) as ex:
        for line in ex.map(lambda n: convert(dirs, n), names()):
            print(line)


if __name__ == "__main__":
    main(*sys.argv[1:])
