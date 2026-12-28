"""Scenes. render_frame(i) is a pure function of the frame index, so frames render in parallel."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from . import cast as C
from . import look as L
from .look import GOLD, GREEN_DARK, ICE, INK
from .photos import ROOT
from .timeline import (BAR_S, BEAT_S, BREAK, BUILD, DROP, DURATION_S, FADE_S, FINISH, FIRST_BEAT, FPS, H, HITS,
                       HUSH, PEAK, RISE, RUSH, CLIMAX, W, beat_phase, section_at)

WHIP_S = 0.11   # each half of a whip pan
POS_TEXT = "DELAWARE KNIGHTS HOCKEY"


# ---- helpers ---------------------------------------------------------------------------------------------

def arr(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("RGB"), np.float32)


def pulse(t: float) -> float:
    """1 on each beat, decaying fast."""
    return math.exp(-beat_phase(t) * 5)


def arena_frame(t: float, beam_level: float, speed: float = 0.35, haze: float = 0.5) -> np.ndarray:
    f = L.arena() * (0.85 + 0.15 * pulse(t))
    f = f + L.beams(t, beam_level * (0.7 + 0.3 * pulse(t)), speed=speed)
    return f + L.drifting_haze(t, haze)


def canvas(frame: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8)).convert("RGBA")


@lru_cache(maxsize=4)
def logo(h: int) -> Image.Image:
    img = Image.open(ROOT / "assets" / "logo.png").convert("RGBA")
    return img.resize((round(img.width * h / img.height), h), Image.LANCZOS)


def still(shot: C.Shot, since: float, punch: float = 0.12, base_zoom: float = 1.0, k: int = 0, pan: float = 0.0) -> Image.Image:
    """A shot that punches in on its beat and settles."""
    ph = min(1.0, since / BEAT_S)
    return C.render_shot(shot, (W, H), base_zoom + punch * (1 - ph) ** 2, k, pan).convert("RGBA")


def burst_k(shot: C.Shot, u: float, dur: float) -> int:
    n = C.frame_count(shot)
    return min(n - 1, int(u / dur * n))


def pingpong(i: int, n: int) -> int:
    if n <= 1:
        return 0
    i %= 2 * n - 2
    return i if i < n else 2 * n - 2 - i


def whip_in_out(frame: np.ndarray, u: float, dur: float, whip_in: bool, whip_out: bool) -> np.ndarray:
    """Slide-and-blur the frame for a whip pan at either end of its slot."""
    if whip_out and u > dur - WHIP_S:
        p = L.ease_in((u - (dur - WHIP_S)) / WHIP_S)
        return L.whip(np.roll(frame, -int(p * W * 0.55), axis=1), p, -1)
    if whip_in and u < WHIP_S:
        p = 1 - L.ease(u / WHIP_S)
        return L.whip(np.roll(frame, int(p * W * 0.55), axis=1), p, -1)
    return frame


def big_word(img: Image.Image, word: str, u: float, y: int, size: int = 300, fill=ICE, max_w: int = 1600) -> None:
    """A centred word that slams in (scales down from big) over 0.15 s."""
    p = L.ease(u / 0.15)
    t = L.fit_text(word, max_w, size, fill=fill, tracking=12, stroke=4, stroke_fill=INK)
    L.paste(img, t, ((W - t.width) / 2, y - t.height / 2), alpha=min(1.0, 0.3 + p), scale=1 + 0.6 * (1 - p))


def hollow_word(img: Image.Image, word: str, u: float, y: int, size: int = 460, alpha: float = 0.5, drift: float = 60) -> None:
    """A giant outlined word drifting slowly sideways."""
    t = L.text(word, size, hollow=True, stroke=10, stroke_fill=GOLD, tracking=20)
    shadow = L.text(word, size, hollow=True, stroke=22, stroke_fill=INK, tracking=20)
    x, yy = (W - t.width) / 2 + 120 - u * drift, y - t.height / 2
    a = alpha * L.ease(u / 0.4)
    L.paste(img, shadow, (x - 6, yy - 6), alpha=a * 0.45)
    L.paste(img, t, (x, yy), alpha=a)


# ---- sections ----------------------------------------------------------------------------------------------

def _open(t: float) -> np.ndarray:
    """Dark arena; beams come up and one sweeps across the crest. The name fades in on bar 2."""
    beam_level = 0.25 + 0.75 * L.ease(t / (2 * BAR_S))
    img = canvas(arena_frame(t, beam_level, speed=0.25, haze=0.8))
    lg = logo(560)
    a = np.asarray(lg, np.float32).copy()
    cx = W * (-0.1 + 1.2 * L.ease(t / 3.4))
    lx, ly = (W - lg.width) // 2, 150
    cols = np.arange(lg.width, dtype=np.float32) + lx
    lit = 0.12 + 0.88 * np.maximum(np.exp(-(((cols - cx) / 300.0) ** 2)), L.ease((t - 3.4) / 1.5))
    a[..., :3] *= lit[None, :, None]
    img.alpha_composite(Image.fromarray(a.astype(np.uint8), "RGBA"), (lx, ly))
    u = t - (FIRST_BEAT + 2 * BAR_S)
    if u > 0:
        name = L.text("DELAWARE KNIGHTS", 120, ICE, tracking=int(40 - 22 * L.ease(u / 2.5)))
        L.paste(img, name, ((W - name.width) / 2, 760), alpha=L.ease(u / 0.8))
    u2 = t - (FIRST_BEAT + 3 * BAR_S)
    if u2 > 0:
        hk = L.text("HOCKEY", 70, GOLD, tracking=30)
        L.paste(img, hk, ((W - hk.width) / 2, 905), alpha=L.ease(u2 / 0.6))
    return arr(img)


RISE_WORDS = ("DELAWARE", "KNIGHTS", "HOCKEY", "READY?")


def _rise(t: float) -> np.ndarray:
    """One dark, slow shot per bar under the beams, with a giant word drifting across it."""
    bar = min(3, int((t - RISE) / BAR_S))
    u = t - RISE - bar * BAR_S
    shot = C.RISE[bar]
    photo = C.render_shot(shot, (W, H), 1.04 + 0.05 * u / BAR_S, pan=0.02 * (u / BAR_S - 0.5) * (1 if bar % 2 else -1))
    f = arr(photo) * 0.55 + L.beams(t, 0.9, speed=0.3) * 0.45 + L.drifting_haze(t, 0.3)
    img = canvas(f)
    if bar < 3:
        hollow_word(img, RISE_WORDS[bar], u, H // 2, alpha=0.85)
    else:
        big_word(img, "READY?", u, H // 2 + 220, 200, GOLD)
    if bar == 0:
        L.strike(img, 41, t - RISE, W * 0.7)
    return arr(img)


def _hush(t: float) -> np.ndarray:
    """The track goes silent: black, a faint crest and a gold line drawing out from the centre."""
    u = (t - HUSH) / (DROP - HUSH)
    img = Image.new("RGBA", (W, H), INK + (255,))
    lg = logo(420).copy()
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * 0.10)))
    img.alpha_composite(lg, ((W - lg.width) // 2, (H - lg.height) // 2 - 30))
    half = int(40 + (W / 2) * L.ease_in(u))
    ImageDraw.Draw(img).rectangle((W // 2 - half, H // 2 - 2, W // 2 + half, H // 2 + 2), fill=GOLD + (255,))
    return arr(img)


def _drop_slots():
    """(start, dur, shot, kind, whip_in, whip_out) for every slot in the drop."""
    out = []
    for b, bar in enumerate(C.DROP):
        t0 = DROP + b * BAR_S
        if len(bar) == 4:
            for k, s in enumerate(bar):
                out.append((t0 + k * BEAT_S, BEAT_S, s, "still", k == 2, k == 1))
        elif len(bar) == 3:
            out.append((t0, 2 * BEAT_S, bar[0], "burst", False, True))
            out += [(t0 + (2 + k) * BEAT_S, BEAT_S, s, "still", k == 0, False) for k, s in enumerate(bar[1:])]
        else:
            out += [(t0 + k * 2 * BEAT_S, 2 * BEAT_S, s, "slow", k == 1, k == 0) for k, s in enumerate(bar)]
    return out


DROP_SLOTS = _drop_slots()


def _slot_at(slots, t: float):
    for s in slots:
        if s[0] <= t < s[0] + s[1]:
            return s
    return slots[-1]


def _montage_slot(slot, t: float) -> np.ndarray:
    t0, dur, shot, kind, wi, wo = slot
    u = t - t0
    if kind == "burst":
        img = C.render_shot(shot, (W, H), 1.0 + 0.06 * u / dur, burst_k(shot, u, dur))
        dx, dy = L.shake_offset(6 * (1 - beat_phase(t)) ** 3, int(t / BEAT_S))
    elif kind == "slow":
        img = C.render_shot(shot, (W, H), 1.02 + 0.1 * u / dur)
        dx, dy = 0, 0
    else:
        img = still(shot, u)
        dx, dy = L.shake_offset(14 * (1 - min(1, u / BEAT_S)) ** 3, int(t0 * 100))
    return whip_in_out(L.shift(arr(img), dx, dy), u, dur, wi, wo)


def _drop(t: float) -> np.ndarray:
    f = _montage_slot(_slot_at(DROP_SLOTS, t), t)
    img = canvas(f)
    bar = int((t - DROP) / BAR_S)
    if bar < 7:
        pair = int((t - DROP) / (2 * BEAT_S))
        L.word_panel(img, C.DROP_WORDS[pair % len(C.DROP_WORDS)], t - DROP - pair * 2 * BEAT_S, BEAT_S, 640, 880)
    L.strike(img, 7, t - DROP, W * 0.25)
    L.strike(img, 8, t - DROP - 0.04, W * 0.78)
    if bar % 2 == 0 and bar:
        L.strike(img, 20 + bar, t - DROP - bar * BAR_S)
    L.lower_third(img)
    return arr(img)


def _break(t: float) -> np.ndarray:
    """The breakdown: a slow push on a dark shot every two beats, beams and haze over it."""
    u = t - BREAK
    k = min(len(C.BREAK) - 1, int(u / (2 * BEAT_S)))
    su = u - k * 2 * BEAT_S
    photo = C.render_shot(C.BREAK[k], (W, H), 1.03 + 0.06 * su / (2 * BEAT_S), pan=0.015 * (1 if k % 2 else -1) * su)
    f = arr(photo) * (0.6 + 0.12 * math.exp(-su * 6)) + L.beams(t, 0.7, speed=0.4) * 0.45 + L.drifting_haze(t, 0.35)
    img = canvas(f)
    L.lower_third(img)
    return arr(img)


def _build(t: float) -> np.ndarray:
    """A cut every half beat, a word slamming in on every beat, light rising into the drop."""
    u = t - BUILD
    k = min(len(C.BUILD) - 1, int(u / (BEAT_S / 2)))
    since = u - k * BEAT_S / 2
    img = C.render_shot(C.BUILD[k], (W, H), 1.05 + 0.14 * (1 - min(1, since / (BEAT_S / 2))) ** 2 + 0.1 * u / BAR_S)
    dx, dy = L.shake_offset(4 + 14 * u / BAR_S, k * 7)
    f = L.shift(arr(img), dx, dy) * (0.75 + 0.25 * u / BAR_S)
    img = canvas(f)
    b = min(3, int(u / BEAT_S))
    big_word(img, C.BUILD_WORDS[b], u - b * BEAT_S, H // 2, 380, GOLD if b == 3 else ICE)
    L.lower_third(img)
    return arr(img)


def _strip(img: Image.Image, shot: C.Shot, x0: int, x1: int, zoom: float, k: int, dy: float) -> None:
    run = int(H * L.SLANT)
    bx0, bx1 = max(0, x0 - 10), min(W, x1 + run + 10)
    photo = C.render_shot(shot, (bx1 - bx0, H), zoom, k).convert("RGBA")
    mask = Image.new("L", (bx1 - bx0, H), 0)
    ImageDraw.Draw(mask).polygon([(x0 + run - bx0, 0), (x1 + run - bx0, 0), (x1 - bx0, H), (x0 - bx0, H)], fill=255)
    edge = Image.new("RGBA", (bx1 - bx0, H), (0, 0, 0, 0))
    ImageDraw.Draw(edge).polygon([(x0 + run - bx0 - 9, 0), (x1 + run - bx0 + 9, 0), (x1 - bx0 + 9, H), (x0 - bx0 - 9, H)], fill=GOLD + (255,))
    photo.putalpha(mask)
    L.paste(img, edge, (bx0, dy))
    L.paste(img, photo, (bx0, dy))


def _peak(t: float) -> np.ndarray:
    """Three slanted strips, a new set every bar, sliding in staggered; bursts play in stop-motion."""
    u = t - PEAK
    bar = min(3, int(u / BAR_S))
    ub = u - bar * BAR_S
    img = canvas(arena_frame(t, 0.7, speed=0.6))
    edges = [-200, 520, 1160, W + 200]
    half_beats = int(ub / (BEAT_S / 2))
    for k, shot in enumerate(C.STRIPS[bar]):
        p = L.ease((ub - k * 0.07) / 0.22)
        dy = (1 - p) * H * (1 if k % 2 else -1)
        n = C.frame_count(shot)
        frame_k = pingpong(half_beats + 2 * k, n) if n > 1 else 0
        punch = 1.0 + 0.08 * (1 - beat_phase(t)) ** 2
        _strip(img, shot, edges[k], edges[k + 1], (1.0 + 0.08 * (k % 2)) * punch, frame_k, dy)
    L.strike(img, 500 + bar, ub, edges[1 + bar % 2] + 60)
    L.lower_third(img)
    return arr(img)


def _rush(t: float) -> np.ndarray:
    """Full-frame cut every beat, whip pans every two beats, a word every two."""
    u = t - RUSH
    k = min(len(C.RUSH) - 1, int(u / BEAT_S))
    su = u - k * BEAT_S
    img = still(C.RUSH[k], su, 0.14)
    dx, dy = L.shake_offset(16 * (1 - min(1, su / BEAT_S)) ** 3, 900 + k)
    f = whip_in_out(L.shift(arr(img), dx, dy), su, BEAT_S, k % 2 == 0 and k > 0, k % 2 == 1)
    img = canvas(f)
    pair = k // 2
    L.word_panel(img, C.RUSH_WORDS[pair % len(C.RUSH_WORDS)], u - pair * 2 * BEAT_S, BEAT_S, 640, 880)
    L.lower_third(img)
    return arr(img)


def _climax(t: float) -> np.ndarray:
    """Knights on the attack and celebrating, a burst per bar with a word, then the team on the last bar."""
    u = t - CLIMAX
    bar = int(u / BAR_S)
    ub = u - bar * BAR_S
    if bar < 3:
        shot = C.CLIMAX_BURSTS[bar]
        img = C.render_shot(shot, (W, H), 1.0 + 0.05 * ub / BAR_S + 0.04 * (1 - beat_phase(t)) ** 2, burst_k(shot, ub, BAR_S))
        dx, dy = L.shake_offset(7 * (1 - beat_phase(t)) ** 3, 700 + int(u / BEAT_S))
        img = canvas(L.shift(arr(img), dx, dy))
        L.word_panel(img, C.CLIMAX_WORDS[bar], ub, BEAT_S, 640, 880)
        L.strike(img, 600 + bar, ub, W * (0.2 + 0.3 * bar))
    else:
        k = min(1, int(ub / (2 * BEAT_S)))
        img = canvas(arr(still(C.CLIMAX_STILLS[k], ub - k * 2 * BEAT_S, 0.1)))
        L.word_panel(img, C.CLIMAX_WORDS[3], ub, BEAT_S, 640, 880, 1100)
    L.lower_third(img)
    return arr(img)


def _finish(t: float) -> np.ndarray:
    f = t - FINISH
    img = canvas(arena_frame(t, 0.6 * (1 - L.ease(f / 2.0)) + 0.2, speed=0.3))
    s = 1 + 0.3 * (1 - L.ease(f / 0.25))
    lg = logo(round(820 * s))
    cx, cy = 520, H // 2 - 20
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for k, delay in enumerate((0.0, 0.12)):
        r = 80 + 1400 * L.ease((f - delay) / 0.9)
        a = int(255 * max(0.0, 1 - (f - delay) / 0.9)) if f >= delay else 0
        ImageDraw.Draw(ring).ellipse((cx - r, cy - r, cx + r, cy + r), outline=GOLD + (a,), width=14 - 6 * k)
    img.alpha_composite(ring)
    L.paste(img, lg, (cx - lg.width / 2, cy - lg.height / 2))
    if f >= BEAT_S * 0.5:
        k = L.ease((f - BEAT_S * 0.5) / 0.25)
        t1 = L.fit_text("DELAWARE KNIGHTS HOCKEY.", 900, 130, fill=ICE, tracking=8)
        L.paste(img, t1, (940 + (900 - t1.width) / 2, 330), alpha=k)
    if f >= BEAT_S * 1.5:
        p = L.ease((f - BEAT_S * 1.5) / 0.2)
        t2 = L.fit_text("LACE UP.", 900, 300, fill=GOLD, tracking=10)
        L.paste(img, t2, (940 + (900 - t2.width) / 2, 520), alpha=min(1, 0.3 + p), scale=1 + 0.35 * (1 - p))
    L.strike(img, 77, f, 420)
    L.strike(img, 78, f - 0.05, 700)
    L.lower_third(img)
    return arr(img)


SCENES = {"open": _open, "rise": _rise, "hush": _hush, "drop": _drop, "break": _break, "build": _build,
          "peak": _peak, "rush": _rush, "climax": _climax, "finish": _finish}
HIT_FLASH = {RISE: 0.55, DROP: 1.0, PEAK: 0.9, CLIMAX: 0.8, FINISH: 1.0}


def hit_amount(t: float) -> tuple[float, float]:
    """(flash, punch) from the nearest hit: punch drives zoom blur and RGB split."""
    fl, pu = 0.0, 0.0
    for h in HITS:
        u = t - h
        if 0 <= u < 0.4:
            fl = max(fl, HIT_FLASH.get(h, 0.0) * max(0.0, 1 - u / 0.3))
            pu = max(pu, max(0.0, 1 - u / 0.35))
    # the build: light rises through the last beat into the second drop
    if PEAK - BEAT_S <= t < PEAK:
        fl = max(fl, 0.7 * L.ease_in((t - (PEAK - BEAT_S)) / BEAT_S))
    return fl, pu


def render_frame(i: int) -> np.ndarray:
    t = i / FPS
    section = section_at(t)
    f = SCENES[section](t)
    fl, pu = hit_amount(t)
    # smaller punches on every beat once the drops are running
    if section in ("drop", "peak", "rush", "build", "climax"):
        pu = max(pu, 0.35 * (1 - beat_phase(t) / 0.25) if beat_phase(t) < 0.25 else 0.0)
    f = L.zoom_blur(f, pu)
    f = L.rgb_split(f, int(round(10 * pu)))
    f = L.vignette(f, 0.3 if section in ("finish", "open", "break") else 0.5)
    f = L.grain(f, i, 0.018)
    f = L.flash(f, fl)
    fade = min(1.0, max(0.0, (DURATION_S - t) / FADE_S))
    f = f * fade
    return np.clip(f, 0, 255).astype(np.uint8)
