# Knights Hype Video Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render a 30.0 s, 1920x1080, 30 fps MP4 hype video for Delaware Knights Hockey with a synthesized beat, in a TV-broadcast look, from the team's gallery photos and logo.

**Architecture:** A pure function `render_frame(i) -> ndarray` draws each frame with Pillow and numpy from one shared timeline (128 BPM, 16 bars). A numpy synth writes a WAV from the same timeline so cuts land on beats. `encode` pipes raw frames to ffmpeg and muxes the WAV into an MP4.

**Tech Stack:** Python 3, Pillow, numpy, pytest, ffmpeg (`/opt/homebrew/bin/ffmpeg`, no `drawtext` filter, so all text is drawn in Pillow).

**Spec:** `docs/superpowers/specs/2026-11-09-knights-hype-video-design.md`

## Global Constraints

- Output: H.264 video + AAC audio MP4, 1920x1080, 30 fps, 30.0 s (accepted 28 to 32 s), 900 frames.
- Timeline: 128 BPM x 16 bars (4 beats each) = 30.0 s exactly. Sections by bar (0-indexed): open 0-1, build 2-7, peak 8-12, finish 13-15.
- Palette: deep green `#0a3d27`, near-black `#06170f`, bright green `#1fa65a`, gold `#feb81c`, ice white `#f4faf6`.
- Fonts: Barlow Condensed ExtraBold (800), uppercase, wide tracking, for all slam words and graphics. Barlow only for small supporting text.
- Photos: desaturated color (some color shows), high contrast, slightly darkened, cropped tight, with grain and vignette. 600px sources.
- Logo: `knights-hockey/web/public/logo.png` (600x704 RGBA). Never display larger than about 1.5x its size.
- No player names, jersey numbers, scores, schedules, or championship year on screen. No licensed music.
- Final text: "DELAWARE KNIGHTS HOCKEY. LACE UP."
- Keep photos, fonts, and rendered media out of git. Commit source only.
- Python runs inside the project virtualenv `.venv`.

## Review Focus

- Portrait photos (533x800) must fill a 16:9 crop without letterbox bars or distortion.
- A missing photo, font, or logo must fail loudly with a clear error, not render a blank frame.
- A long slam word must shrink to stay inside the safe margins, never clip off-frame.
- Stacked audio layers at the peak must not clip (peak at most 0.98).
- Frame count and audio length must match exactly (900 frames, 30.0 s), so there is no A/V drift.

---

## File Structure

- `requirements.txt`, `.gitignore`: dependencies and ignores (`.venv/`, `assets/photos/`, `assets/fonts/`, `out/`).
- `knights_video/timeline.py`: constants and time helpers. Single source of truth for timing.
- `knights_video/audio.py`: synth track and WAV writer.
- `knights_video/style.py`: palette, font loading, fitted text drawing.
- `knights_video/photos.py`: load shortlist, cover-crop, black-and-white grade.
- `knights_video/fx.py`: grain, vignette, flash, shake.
- `knights_video/scenes.py`: `render_frame` and the four scene painters.
- `knights_video/encode.py`: ffmpeg pipe and mux.
- `scripts/fetch_assets.py`, `scripts/contact_sheet.py`: asset download and photo curation sheet.
- `build.py`: CLI entry point.
- `assets/shortlist.json`: committed list of chosen photo filenames and crop focus points.
- `tests/`: pytest tests, one file per module.

---

### Task 1: Scaffold and timeline

**Files:**
- Create: `requirements.txt`, `.gitignore`, `knights_video/__init__.py`, `knights_video/timeline.py`, `tests/test_timeline.py`

**Interfaces:**
- Produces in `timeline.py`: `W=1920`, `H=1080`, `FPS=30`, `BPM=128`, `BARS=16`, `BEAT_S: float`, `DURATION_S: float`, `N_FRAMES: int`, `SAMPLE_RATE=44100`, `beat_time(n: int) -> float`, `section_at(t: float) -> str` (one of `"open" | "build" | "peak" | "finish"`), `beat_phase(t: float) -> float` (fraction in `[0, 1)` of the current beat).

- [ ] **Step 1: Write the failing tests** in `tests/test_timeline.py`: `test_duration_is_exactly_30s` (`DURATION_S == 30.0`, `N_FRAMES == 900`), `test_beat_time_spacing` (`beat_time(1) - beat_time(0) == pytest.approx(60/128)`), `test_section_boundaries` (`section_at(0.0) == "open"`, `section_at(3.76) == "build"`, `section_at(15.0) == "peak"`, `section_at(24.4) == "finish"`, `section_at(29.99) == "finish"`), `test_beat_phase_range` (value is in `[0, 1)` for 1000 sample times).
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_timeline.py -v`. Expected: FAIL (module missing).
- [ ] **Step 3: Create the virtualenv and scaffold.** `python3 -m venv .venv`, install `pillow numpy pytest` and freeze into `requirements.txt`. Add the `.gitignore` entries from File Structure. Implement `timeline.py` with the signatures above.
- [ ] **Step 4: Run** the same pytest command. Expected: all PASS.
- [ ] **Step 5: Commit** `git add requirements.txt .gitignore knights_video tests && git commit -m "feat: project scaffold and shared timeline"`.

### Task 2: Asset fetching and text style

**Files:**
- Create: `scripts/fetch_assets.py`, `knights_video/style.py`, `tests/test_style.py`

**Interfaces:**
- Consumes: `timeline.W`, `timeline.H`.
- Produces in `style.py`: `PALETTE: dict[str, tuple[int, int, int]]` with keys `green_dark`, `ink`, `green`, `gold`, `ice`; `load_font(size: int) -> ImageFont.FreeTypeFont` (raises `FileNotFoundError` naming `assets/fonts/BarlowCondensed-ExtraBold.ttf` if absent); `draw_text_fit(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int], max_size: int, fill: tuple[int, int, int], tracking: int = 4) -> tuple[int, int, int, int]` (draws uppercase text centered in `box`, shrinking the font until it fits, and returns the drawn bounding box).

- [ ] **Step 1: Write `scripts/fetch_assets.py`.** It downloads `knightschamps-N.jpg` for N in 1 to 137 from `https://www.htosports.com/photos/hockey/DEKNIGHTSHOCKEY/` into `assets/photos/` (skip 404s, skip files already present), copies the logo from `../knights-hockey/web/public/logo.png` to `assets/logo.png`, and downloads `BarlowCondensed-ExtraBold.ttf` from the google/fonts repo (`ofl/barlowcondensed/`, confirm the URL resolves) into `assets/fonts/`. It exits non-zero if the logo, the font, or fewer than 100 photos are present at the end. The photos are already downloaded in the session scratch folder (`.../scratchpad/photos/`). Copy them from there instead of re-downloading when that folder exists.
- [ ] **Step 2: Run** `.venv/bin/python scripts/fetch_assets.py`. Expected: exit 0, 122 photos, logo, and font present.
- [ ] **Step 3: Write the failing tests** in `tests/test_style.py`: `test_load_font_missing_raises` (monkeypatch the font path to a nonexistent file, expect `FileNotFoundError`), `test_text_fit_shrinks_long_word` (draw `"SUPERCALIFRAGILISTIC"` into a 400 px wide box, assert returned bbox right edge is at most the box right edge), `test_text_fit_uppercases` (the function draws without error for lowercase input and returns a non-empty bbox).
- [ ] **Step 4: Run** `.venv/bin/pytest tests/test_style.py -v`. Expected: FAIL.
- [ ] **Step 5: Implement `style.py`** with the signatures above.
- [ ] **Step 6: Run** the same pytest command. Expected: PASS.
- [ ] **Step 7: Commit** `git add scripts/fetch_assets.py knights_video/style.py tests/test_style.py && git commit -m "feat: asset fetch script and broadcast text style"`.

### Task 3: Synthesized audio

**Files:**
- Create: `knights_video/audio.py`, `tests/test_audio.py`

**Interfaces:**
- Consumes: `timeline.SAMPLE_RATE`, `DURATION_S`, `BEAT_S`, `beat_time`, `section_at`.
- Produces: `synth_track() -> np.ndarray` (float32, shape `(N, 2)`, `N == SAMPLE_RATE * 30`), `write_wav(path: str, samples: np.ndarray) -> None` (16-bit PCM stereo).

- [ ] **Step 1: Write the failing tests** in `tests/test_audio.py`: `test_length_is_exactly_30s` (`len(track) == 44100 * 30`), `test_no_clipping_or_nan` (`np.isfinite(track).all()` and `np.abs(track).max() <= 0.98`), `test_kick_lands_on_beats_in_build` (RMS of a 40 ms window starting at each build-section beat time is greater than 2x the RMS of a 40 ms window starting halfway between two beats), `test_peak_louder_than_open` (RMS over the peak section at least 2x RMS over the open section), `test_ends_silent` (RMS of the last 0.2 s is below 0.01), `test_write_wav_roundtrip` (write to `tmp_path`, read with the `wave` module, assert 2 channels, 44100 Hz, correct frame count).
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_audio.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `synth_track`.** Layers: pitch-swept sine kick on every beat from the build section on, noise snare on beats 2 and 4, hi-hats on eighths (sixteenths in the peak), a saw-ish bass following the bar, noise risers into the build start and the peak start, a synthesized detuned-saw horn stab at the peak start, a noise-based crowd swell during the peak, a deep impact hit at the logo slam (start of bar 13), and a fade out in the last second. The open section is sparse (low drone plus a riser). Mix to a gain-staged sum, then apply a soft limiter so the peak is at most 0.98.
- [ ] **Step 4: Run** the same pytest command. Expected: PASS.
- [ ] **Step 5: Listen check.** `python -c` to write `out/beat.wav` and open it with `afplay out/beat.wav`. Confirm quiet open, building energy, loud peak, and a hard stop on the impact. Adjust levels if it sounds flat.
- [ ] **Step 6: Commit** `git add knights_video/audio.py tests/test_audio.py && git commit -m "feat: synthesized beat track"`.

### Task 4: Photo treatment and curation

**Files:**
- Create: `knights_video/photos.py`, `scripts/contact_sheet.py`, `assets/shortlist.json`, `tests/test_photos.py`

**Interfaces:**
- Consumes: `timeline.W`, `timeline.H`.
- Produces in `photos.py`: `cover_crop(img: Image.Image, size: tuple[int, int], focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0) -> Image.Image` (fills `size` exactly with no distortion or bars, cropping around `focus` given as fractions of the source, `zoom >= 1` crops tighter), `grade_bw(img: Image.Image) -> Image.Image` (black and white, high contrast, slightly darkened, mode RGB), `load_shortlist(path: str = "assets/shortlist.json") -> list[dict]` (each `{"file": str, "focus": [float, float], "role": str}`, `role` is `"action"` or `"trophy"`; raises `FileNotFoundError` naming the missing file if any photo is absent), `load_photo(entry: dict) -> Image.Image`.

- [ ] **Step 1: Write the failing tests** in `tests/test_photos.py`: `test_cover_crop_landscape_and_portrait` (a 600x399 and a 533x800 synthetic image each return exactly `(1920, 1080)`), `test_cover_crop_no_distortion` (a synthetic image with a centered circle stays circular: measure width and height of the bright region, aspect ratio within 5% of 1), `test_cover_crop_zoom_is_tighter` (with a gradient image, `zoom=2` output differs from `zoom=1`), `test_grade_bw_is_grayscale_rgb` (output mode `RGB` and all three channels equal), `test_shortlist_missing_photo_raises` (shortlist pointing to a nonexistent file raises `FileNotFoundError` naming it).
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_photos.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `photos.py`** with the signatures above. Use Lanczos resampling.
- [ ] **Step 4: Run** the same pytest command. Expected: PASS.
- [ ] **Step 5: Build the curation sheet.** `scripts/contact_sheet.py` writes labeled numbered contact sheets of all photos in `assets/photos/` to `out/sheets/` using Pillow (ffmpeg has no `drawtext`). Review them by eye and write `assets/shortlist.json` with about 25 to 30 action shots (clear subject, green jerseys, no spectators, referees, or close-ups of opponents) plus one `"trophy"` entry. Set `focus` per photo so the crop is tight on the subject. For the trophy, set `focus` and note in a `"crop"` field that it must exclude the scoreboard so no score or year is readable.
- [ ] **Step 6: CHECKPOINT: show the user the shortlist contact sheet** (`out/sheets/shortlist.png`, generated from the shortlist) and wait for sign-off before the full build.
- [ ] **Step 7: Commit** `git add knights_video/photos.py scripts/contact_sheet.py assets/shortlist.json tests/test_photos.py && git commit -m "feat: photo treatment and curated shortlist"`.

### Task 5: Effects and scenes

**Files:**
- Create: `knights_video/fx.py`, `knights_video/scenes.py`, `tests/test_scenes.py`

**Interfaces:**
- Consumes: everything from Tasks 1, 2, and 4 (`section_at`, `beat_phase`, `beat_time`, `PALETTE`, `draw_text_fit`, `load_shortlist`, `load_photo`, `cover_crop`, `grade_bw`, `W`, `H`, `FPS`).
- Produces in `fx.py`: `grain(frame: np.ndarray, seed: int, strength: float = 0.06) -> np.ndarray`, `vignette(frame: np.ndarray, strength: float = 0.5) -> np.ndarray`, `flash(frame: np.ndarray, amount: float) -> np.ndarray` (blend toward white, `amount` in `[0, 1]`), `shake(img: Image.Image, magnitude: int, seed: int) -> Image.Image`. All return the same shape and `uint8` dtype.
- Produces in `scenes.py`: `render_frame(i: int) -> np.ndarray` (shape `(1080, 1920, 3)`, dtype `uint8`, a pure deterministic function of `i`; caches the loaded shortlist, logo, and fonts at module level on first use).

- [ ] **Step 1: Write the failing tests** in `tests/test_scenes.py`: `test_fx_preserve_shape_and_dtype`, `test_flash_amount_one_is_white` (all pixels 255), `test_flash_amount_zero_is_identity`, `test_render_frame_shape_dtype` (frames 0, 450, 899), `test_render_frame_is_deterministic` (calling twice with the same `i` gives identical arrays), `test_frames_differ_across_a_beat` (frame at the beat time differs from the frame a half-beat later by mean abs difference above 1.0 during the build), `test_first_frame_is_dark_and_last_frame_is_black` (mean of frame 0 below 40, mean of frame 899 below 8), `test_logo_scale_cap` (the logo scale constant used in scenes is at most 1.5).
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_scenes.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `fx.py`** with the signatures above (numpy vectorized).
- [ ] **Step 4: Implement `scenes.py`.** One painter per section, dispatched by `section_at(i / FPS)`. Open: black with a spotlight sweep across the logo and a white flash at the end. Build: one photo per beat with a punch-in zoom decaying within the beat, slam words (HUNGRY, PHYSICAL, RELENTLESS, more as needed) on the beat in a slanted green panel with a gold slash and a lower third bar ("DELAWARE KNIGHTS HOCKEY" in the black bottom bar with the gold rule above). Peak: stacked and split-screen slanted photo panels cutting twice per beat, then the trophy photo on the last two beats. Finish: logo slam with a shockwave ring from the impact at bar 13, then the text "DELAWARE KNIGHTS HOCKEY. LACE UP." and a fade to black over the last second. Apply `grade_bw`, `grain`, and `vignette` to photo layers. Seed per-frame effects from `i`.
- [ ] **Step 5: Run** the same pytest command. Expected: PASS.
- [ ] **Step 6: Eyeball stills.** Save frames at roughly 1 s, 6 s, 12 s, 18 s, 22 s, 26 s, and 29 s to `out/stills/` and read them. Confirm: the broadcast look, readable text inside safe margins, no readable score or year, and no visible seams.
- [ ] **Step 7: Commit** `git add knights_video/fx.py knights_video/scenes.py tests/test_scenes.py && git commit -m "feat: effects and broadcast scenes"`.

### Task 6: Encode, CLI, and verification

**Files:**
- Create: `knights_video/encode.py`, `build.py`, `tests/test_encode.py`

**Interfaces:**
- Consumes: `render_frame`, `synth_track`, `write_wav`, `N_FRAMES`, `FPS`, `W`, `H`.
- Produces: `encode(out_path: str, wav_path: str, render=render_frame, n_frames: int = N_FRAMES, scale: float = 1.0) -> None` (pipes raw `rgb24` frames to ffmpeg, libx264 `yuv420p`, AAC audio; resizes by `scale` for previews; raises `RuntimeError` including ffmpeg's stderr if ffmpeg is missing or fails). `build.py` CLI: `python build.py [--preview] [--out PATH]` where `--preview` renders at `scale=0.5` with a higher CRF and the default output is `out/knights-hype.mp4` (`out/knights-hype-preview.mp4` for preview).

- [ ] **Step 1: Write the failing tests** in `tests/test_encode.py`: `test_encode_stub_render_produces_expected_stream` (use a tiny stub `render` returning solid frames, `n_frames=30`, a 1 s WAV, `scale=0.25`, then `ffprobe` the result: one video stream `h264` and one audio stream `aac`, 30 frames, duration within 0.05 s of 1.0), `test_encode_missing_ffmpeg_raises_runtime_error` (monkeypatch `PATH` to empty, expect `RuntimeError`), `test_full_build_verifies` (marked `slow`, runs the real build: ffprobe reports 1920x1080, 30 fps, 900 frames, duration within 0.1 s of 30.0, codecs `h264` and `aac`).
- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_encode.py -v -m "not slow"`. Expected: FAIL.
- [ ] **Step 3: Implement `encode.py` and `build.py`.** Also add `pytest.ini` registering the `slow` marker.
- [ ] **Step 4: Run** the same pytest command. Expected: PASS.
- [ ] **Step 5: Preview render.** `.venv/bin/python build.py --preview`. Open `out/knights-hype-preview.mp4` and **show the user** for sign-off before the full render. Adjust cuts, effects, and levels from their feedback.
- [ ] **Step 6: Full render and verify.** `.venv/bin/python build.py` then `.venv/bin/pytest tests/test_encode.py -v -m slow`. Expected: PASS, and `ffprobe` shows 1920x1080, 30 fps, about 30 s. Watch the final file once through. Check that the cuts land on the beat and that the logo slam hits with the impact.
- [ ] **Step 7: Commit** `git add knights_video/encode.py build.py tests/test_encode.py && git commit -m "feat: encode pipeline and build CLI"`.
