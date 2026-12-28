"""Download the site's "highlights" gallery album into assets/highlights/ (<id>.jpg plus index.json).

The album is public: the API returns short-lived signed image URLs, so no login is needed.
Run: .venv/bin/python scripts/fetch_highlights.py
"""
import json
import urllib.request
from pathlib import Path

SITE = "https://deknightshockey.com"
OUT = Path(__file__).resolve().parent.parent / "assets" / "highlights"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"{SITE}/api/gallery/albums/highlights") as r:
        album = json.load(r)
    index = []
    for m in album["media"]:
        url = next(v for k, v in m.items() if k.lower().endswith("url") and "thumb" not in k.lower())
        path = OUT / f"{m['id']}.jpg"
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        index.append({"id": m["id"], "caption": m.get("caption", ""), "tags": m.get("tags", []), "file": path.name})
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print(f"{len(index)} photos in {OUT}")


if __name__ == "__main__":
    main()
