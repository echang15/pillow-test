"""Every shot in the video, in order, and how to load it.

A source is one of:
  hl:<id>      a photo from the site's "highlights" gallery album (assets/highlights/<id>.jpg, 1600 px:
               scripts/fetch_highlights.py downloads them). Three shoots: the 2011 Wells Fargo Center
               game, the 2015 game vs Blades of Steel, and the 2016 championship.
  hd:<n>       entry n of assets/shortlist-hd.json (full-res championship frames; a burst if it has frames)
  hdf:<a>+<b>  frames from assets/photos-hd by name (no .jpg), played in order: a still if just one
  burst:<name> a stop-motion burst from assets/bursts/<name>/ (scripts/champ_bursts.py)
"""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image

from .photos import DEFAULT_SHORTLIST, ROOT, cover_crop, grade_photo, load_frames

HIGHLIGHTS = ROOT / "assets" / "highlights"
BURSTS = ROOT / "assets" / "bursts"
WORK_W = 2560          # graded frames are kept at most this wide: room to crop, bounded memory
MAX_ZOOM = 2.0


@dataclass(frozen=True)
class Shot:
    src: str
    focus: tuple[float, float] = (0.5, 0.45)
    zoom: float = 1.0


def S(src: str, fx: float = 0.5, fy: float = 0.45, zoom: float = 1.0) -> Shot:
    return Shot(src, (fx, fy), zoom)


# ---- the cast, section by section (comments: what is in the frame) ------------------------------------

# rise (bars 4-7): one slow, dark shot per bar
RISE = (
    S("hl:7a5ec07aa4a7", 0.45, 0.55),   # Wells Fargo Center: the arena, face-off
    S("hl:d288a570c5fe", 0.5, 0.55),    # the team on the Wells Fargo ice
    S("hl:627dcccd6651", 0.42, 0.4),    # cage close-up, glove at the lens
    S("hl:ba1716ea6ce8", 0.4, 0.4),     # the bench, sticks up
)

# drop (bars 8-15): a still per beat; a burst plays across the first two beats of bars 9 and 11
DROP = (
    (S("hl:84bdcedcfecf", 0.5, 0.4), S("hl:58980dd18ffe", 0.45, 0.5), S("hl:927e0e764813", 0.5, 0.45), S("hd:0")),
    (S("hdf:_EHC7274+_EHC7275+_EHC7276+_EHC7277", 0.45, 0.55, 1.5), S("hl:ecb045600cf1", 0.55, 0.4), S("hl:93c8eb48f86b", 0.55, 0.45)),
    (S("hl:602bd56bd73c", 0.5, 0.4), S("hl:d2e6f5d8f6e1", 0.5, 0.4), S("hl:7f83c34f1f24", 0.5, 0.45), S("hl:f8966fc8f215", 0.4, 0.45)),
    (S("burst:the-shot"), S("hl:2c5ddbf8a9df", 0.6, 0.5), S("hl:0e5dd92c2bfc", 0.6, 0.45)),
    (S("hd:1"), S("hd:2"), S("hl:b4c222a8aaa7", 0.4, 0.4), S("hl:9b4ac5ce8503", 0.5, 0.4)),
    (S("hd:3"), S("hd:4"), S("hl:c334e2176f60", 0.5, 0.4), S("hl:a0b7be55a292", 0.4, 0.45)),
    (S("hl:18cab2a26f9d", 0.4, 0.4), S("hl:c449b20c1c18", 0.6, 0.45), S("hl:03497746fabf", 0.5, 0.45), S("hl:f4422ea1ac87", 0.5, 0.5)),
    (S("hl:e7af2b7bcc84", 0.5, 0.45), S("hl:8e046b844040", 0.5, 0.55)),   # bar 15: two beats each, the track filters down
)
DROP_WORDS = ("HUNGRY", "PHYSICAL", "RELENTLESS", "FEARLESS", "FIERCE", "DRIVEN", "FOCUSED",
              "TOUGH", "UNSTOPPABLE", "LOYAL", "UNITED", "BRAVE", "GRITTY", "ALL HEART")

# break (bars 16-18): the track breaks down; a slow, dark full-frame shot every two beats under the beams
BREAK = (S("hl:8557004ff47d", 0.4, 0.4), S("hl:5063791c3d7b", 0.5, 0.35), S("hl:dc27366aa6a1", 0.65, 0.4),
         S("hl:cf868eb0f38e", 0.45, 0.35), S("hl:27881eb722ad", 0.5, 0.35), S("hl:554c322ff24a", 0.55, 0.35))

# build (bar 19): a cut every half beat, a word every beat
BUILD = (S("hl:fc148f9c2118", 0.4, 0.45), S("hl:206a49e4201e", 0.5, 0.5), S("hl:77e8861a65af", 0.45, 0.45),
         S("hl:00846009760a", 0.5, 0.45), S("hl:dd264d10498e", 0.5, 0.5), S("hl:d98c27a9af6d", 0.4, 0.45),
         S("hl:288dc1b32321", 0.6, 0.45), S("hl:626d2efaccf9", 0.6, 0.5))
BUILD_WORDS = ("THIS", "IS", "OUR", "ICE")

# peak (bars 20-23): three slanted strips, a new set every bar
STRIPS = (
    (S("hd:15"), S("hdf:_EHC6972+_EHC6973+_EHC6974+_EHC6975+_EHC6976+_EHC6977+_EHC6978", 0.6, 0.45, 1.5), S("hd:17")),
    (S("hl:bd31daf9aa8c", 0.55, 0.45), S("hl:fba1250c6b42", 0.45, 0.45), S("hl:cddab09329b1", 0.5, 0.4)),
    (S("hl:a3d7556b9766", 0.3, 0.45), S("hl:50aee5f68247", 0.5, 0.45), S("hl:77789d844d6a", 0.6, 0.45)),
    (S("hl:b85cf86fbbb0", 0.5, 0.45), S("hl:e121b51b58ad", 0.5, 0.45), S("hl:cdd98e35d35b", 0.5, 0.4)),
)

# rush (bars 24-27): full-frame cut every beat, a word every two
RUSH = (S("hl:17670d5ae15c", 0.4, 0.45), S("hl:d52969b4845e", 0.6, 0.5), S("hl:7d179413a232", 0.5, 0.45), S("hd:5"),
        S("hd:6"), S("hd:7"), S("hd:8"), S("hd:9"),
        S("hd:10"), S("hd:11"), S("hl:612b3cac61a3", 0.45, 0.45), S("hdf:_EHC7264", 0.4, 0.5, 1.5),
        S("hdf:_EHC6892", 0.5, 0.45, 1.6), S("hdf:_EHC6941", 0.6, 0.5, 1.6), S("hdf:_EHC7029", 0.6, 0.5, 1.5), S("hdf:_EHC7202", 0.55, 0.45, 1.6))
RUSH_WORDS = ("ONE TEAM", "ALL IN", "EARN IT", "BRING IT", "NO DAYS OFF", "TOGETHER", "FOR EACH OTHER", "FOR THE CREST")

# climax (bars 28-31): Knights on the attack and celebrating, a burst per bar, then a held shot of the team.
# Never a burst of our own goalie getting scored on (the 2016 scramble _EHC7237-7243 is one).
CLIMAX_BURSTS = (S("burst:crash-the-net"),                                            # #12 crashing their net
                 S("hd:16"),                                                          # goal celebration, the hugs
                 S("hdf:_EHC7298+_EHC7299+_EHC7300+_EHC7301", 0.45, 0.55, 1.6))     # the team piling in at the net
CLIMAX_STILLS = (S("hdf:_EHC7304", 0.6, 0.45, 1.2), S("hdf:_EHC7306", 0.55, 0.45, 1.2))   # two beats each
CLIMAX_WORDS = ("EVERY SHIFT", "EVERY GAME", "EVERY NIGHT", "LET'S GO KNIGHTS")


def all_shots() -> list[Shot]:
    shots = list(RISE) + [s for bar in DROP for s in bar] + list(BREAK) + list(BUILD)
    shots += [s for bar in STRIPS for s in bar] + list(RUSH) + list(CLIMAX_BURSTS) + list(CLIMAX_STILLS)
    return shots


# ---- loading --------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _shortlist() -> list[dict]:
    return json.loads(Path(DEFAULT_SHORTLIST).read_text())


def source_paths(src: str) -> list[Path]:
    kind, _, key = src.partition(":")
    if kind == "hl":
        return [HIGHLIGHTS / f"{key}.jpg"]
    if kind == "hdf":
        return [ROOT / "assets" / "photos-hd" / f"{n}.jpg" for n in key.split("+")]
    if kind == "burst":
        return sorted((BURSTS / key).glob("*.jpg"))
    if kind == "hd":
        e = _shortlist()[int(key)]
        d = ROOT / "assets" / e["dir"] if "dir" in e else ROOT / "assets" / "photos-hd"
        return [d / n for n in e.get("frames", [e.get("file")])]
    raise ValueError(f"unknown source {src!r}")


def _default_framing(src: str) -> tuple[tuple[float, float], float] | None:
    """hd: entries carry their own focus and zoom in shortlist-hd.json."""
    if src.startswith("hd:"):
        e = _shortlist()[int(src[3:])]
        return tuple(e["focus"]), float(e.get("zoom", 1.0))
    return None


def _prep(img: Image.Image) -> Image.Image:
    if img.width > WORK_W:
        img = img.resize((WORK_W, round(img.height * WORK_W / img.width)), Image.LANCZOS)
    return grade_photo(img)


@lru_cache(maxsize=10)
def frames(src: str) -> tuple[Image.Image, ...]:
    """The graded frames of a source (a still is one frame). Cached: workers render contiguous frames."""
    paths = source_paths(src)
    if not paths or not all(p.exists() for p in paths):
        raise FileNotFoundError(f"{src}: missing {[str(p) for p in paths if not p.exists()] or 'frames'}. "
                                "Run scripts/fetch_highlights.py, scripts/import_hd.py or scripts/champ_bursts.py")
    return tuple(_prep(Image.open(p).convert("RGB")) for p in paths)


def frame_count(shot: Shot) -> int:
    return len(source_paths(shot.src))


def render_shot(shot: Shot, size: tuple[int, int], zoom_mul: float = 1.0, k: int = 0, pan: float = 0.0) -> Image.Image:
    """Cover-crop frame k of a shot to `size`. pan shifts the focus sideways (fraction of the source width)."""
    fr = frames(shot.src)
    focus, zoom = shot.focus, shot.zoom
    d = _default_framing(shot.src)
    if d and shot.focus == (0.5, 0.45) and shot.zoom == 1.0:
        focus, zoom = d
    return cover_crop(fr[k % len(fr)], size, (focus[0] + pan, focus[1]), min(zoom, MAX_ZOOM) * zoom_mul)
