"""Single source of truth for video timing: 128 BPM x 16 bars = 30.0 s."""

W, H = 1920, 1080
FPS = 30
BPM = 128
BARS = 16
BEATS_PER_BAR = 4
SAMPLE_RATE = 44100

BEAT_S = 60.0 / BPM
BAR_S = BEAT_S * BEATS_PER_BAR
DURATION_S = BAR_S * BARS
N_FRAMES = round(DURATION_S * FPS)

# (name, first bar) in order; each section runs until the next starts.
_SECTIONS = (("open", 0), ("build", 2), ("peak", 8), ("finish", 13))


def beat_time(n: int) -> float:
    return n * BEAT_S


def section_at(t: float) -> str:
    bar = t / BAR_S
    name = _SECTIONS[0][0]
    for sec, start in _SECTIONS:
        if bar >= start:
            name = sec
    return name


def beat_phase(t: float) -> float:
    return (t / BEAT_S) % 1.0
