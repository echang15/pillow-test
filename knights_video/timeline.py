"""Single source of truth for timing, locked to the music's beat grid.

assets/music/walk-from-the-tunnel.mp3 ("The Walk from the Tunnel") is exactly 128 BPM with its first
beat at 0.0234 s (fitted to the onset envelope). Its shape, in 4-beat bars:
  bars 0-7    intro: big hits on bar 0 and bar 4, then a dead silence from beat 30.5 (14.32 s)
  bars 8-15   first drop (15.02 s)
  bars 16-19  breakdown, building through bar 19
  bars 20-31  second drop (37.52 s)
  bar 32      final hit (60.02 s), decaying to silence by ~61.7 s
"""

W, H = 1920, 1080
FPS = 30
BPM = 128
SAMPLE_RATE = 44100
FIRST_BEAT = 0.0234

BEAT_S = 60.0 / BPM
BAR_S = BEAT_S * 4
DURATION_S = 62.6
N_FRAMES = round(DURATION_S * FPS)


def beat_time(n: float) -> float:
    return FIRST_BEAT + n * BEAT_S


def bar_time(n: float) -> float:
    return FIRST_BEAT + n * BAR_S


RISE = bar_time(4)        # 7.52: second intro hit, photos start
HUSH = beat_time(30.5)    # 14.32: the track drops out before the drop
DROP = bar_time(8)        # 15.02
BREAK = bar_time(16)      # 30.02: the breakdown
BUILD = bar_time(19)      # 35.65: accelerating cuts into the second drop
PEAK = bar_time(20)       # 37.52
RUSH = bar_time(24)       # 45.02: full-frame cuts
CLIMAX = bar_time(28)     # 52.52: the payoff, game-action stop-motion
FINISH = bar_time(32)     # 60.02: crest and LACE UP
FADE_S = 0.8              # fade to black over the last 0.8 s

# (name, start) in order; each section runs until the next starts.
SECTIONS = (("open", 0.0), ("rise", RISE), ("hush", HUSH), ("drop", DROP), ("break", BREAK), ("build", BUILD),
            ("peak", PEAK), ("rush", RUSH), ("climax", CLIMAX), ("finish", FINISH))

# The hits that get lightning, a flash and an impact sound.
HITS = (FIRST_BEAT, RISE, DROP, PEAK, CLIMAX, FINISH)


def section_at(t: float) -> str:
    name = SECTIONS[0][0]
    for sec, start in SECTIONS:
        if t >= start:
            name = sec
    return name


def beat_index(t: float) -> int:
    return int((t - FIRST_BEAT) // BEAT_S)


def beat_phase(t: float) -> float:
    """0 right on a beat, rising to 1 just before the next."""
    return ((t - FIRST_BEAT) / BEAT_S) % 1.0
