"""Labeled contact sheets for curating photos.

  python scripts/contact_sheet.py            -> out/sheets/all-N.png (every photo, numbered)
  python scripts/contact_sheet.py --shortlist -> out/sheets/shortlist.png (the chosen photos with crop boxes)
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from knights_video.photos import PHOTO_DIR, ROOT, load_photo, load_shortlist  # noqa: E402
from knights_video.style import load_font  # noqa: E402

OUT = ROOT / "out" / "sheets"
COLS, ROWS, CELL = 6, 5, (300, 225)


def sheet(items: list[tuple[str, Image.Image]], path: Path, cols: int = COLS) -> None:
    rows = -(-len(items) // cols)
    canvas = Image.new("RGB", (cols * CELL[0], rows * CELL[1]), (0, 0, 0))
    d = ImageDraw.Draw(canvas)
    font = load_font(26)
    for i, (label, img) in enumerate(items):
        thumb = img.copy()
        thumb.thumbnail((CELL[0] - 4, CELL[1] - 4))
        x, y = (i % cols) * CELL[0], (i // cols) * CELL[1]
        canvas.paste(thumb, (x + 2, y + 2))
        d.rectangle((x + 2, y + 2, x + 8 + d.textlength(label, font=font), y + 32), fill=(0, 0, 0))
        d.text((x + 5, y + 2), label, font=font, fill=(254, 184, 28))
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)
    print("wrote", path)


def number(p: Path) -> int:
    return int(re.search(r"-(\d+)\.jpg$", p.name).group(1))


def main() -> None:
    if "--shortlist" in sys.argv:
        entries = load_shortlist()
        items = []
        for e in entries:
            img = load_photo(e)
            d = ImageDraw.Draw(img)
            w, h = img.size
            fx, fy = e["focus"]
            zoom = e.get("zoom", 1.0)
            cw, ch = w / zoom, min(h, w / zoom * 9 / 16)
            d.rectangle((fx * w - cw / 2, fy * h - ch / 2, fx * w + cw / 2, fy * h + ch / 2), outline=(254, 184, 28), width=3)
            items.append((f"{number(Path(e['file']))} {e['role']}", img))
        sheet(items, OUT / "shortlist.png", cols=6)
        return
    photos = sorted(PHOTO_DIR.glob("*.jpg"), key=number)
    per = COLS * ROWS
    for k in range(0, len(photos), per):
        sheet([(str(number(p)), Image.open(p).convert("RGB")) for p in photos[k:k + per]], OUT / f"all-{k // per + 1}.png")


if __name__ == "__main__":
    main()
