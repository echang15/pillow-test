"""Download gallery photos, copy the logo, and fetch Barlow Condensed into assets/."""
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "assets" / "photos"
FONTS = ROOT / "assets" / "fonts"
PHOTO_URL = "https://www.htosports.com/photos/hockey/DEKNIGHTSHOCKEY/knightschamps-{n}.jpg"
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/barlowcondensed/BarlowCondensed-ExtraBold.ttf"
LOGO_SRC = ROOT.parent / "knights-hockey" / "web" / "public" / "logo.png"
SCRATCH = list(Path("/private/tmp/claude-501").glob("*/*/scratchpad/photos"))
MIN_PHOTOS = 100


def download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            dest.write_bytes(r.read())
        return True
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise


def main() -> int:
    PHOTOS.mkdir(parents=True, exist_ok=True)
    FONTS.mkdir(parents=True, exist_ok=True)

    for n in range(1, 138):
        dest = PHOTOS / f"knightschamps-{n}.jpg"
        if dest.exists():
            continue
        cached = SCRATCH[0] / dest.name if SCRATCH else None
        if cached and cached.exists():
            shutil.copy(cached, dest)
        else:
            download(PHOTO_URL.format(n=n), dest)

    font = FONTS / "BarlowCondensed-ExtraBold.ttf"
    if not font.exists():
        download(FONT_URL, font)

    logo = ROOT / "assets" / "logo.png"
    if LOGO_SRC.exists():
        shutil.copy(LOGO_SRC, logo)

    n_photos = len(list(PHOTOS.glob("*.jpg")))
    problems = []
    if n_photos < MIN_PHOTOS:
        problems.append(f"only {n_photos} photos (need {MIN_PHOTOS})")
    if not logo.exists():
        problems.append(f"logo missing (expected source {LOGO_SRC})")
    if not font.exists():
        problems.append("font missing")
    if problems:
        print("fetch_assets failed: " + "; ".join(problems), file=sys.stderr)
        return 1
    print(f"ok: {n_photos} photos, logo, font")
    return 0


if __name__ == "__main__":
    sys.exit(main())
