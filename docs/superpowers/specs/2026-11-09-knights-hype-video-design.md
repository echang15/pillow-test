# Knights Hockey Hype Video: Design

## Intent
A short hype video for Delaware Knights Hockey (an adult men's league team, UDAHL Tier 2). The viewer should come away hyped, energized, and ready to play hockey. The tone is NHL-style intensity, pure team spirit. It is not beer-league humor.

## Deliverable
One MP4 file (H.264 video, AAC audio, 1920x1080, 30 fps, about 30 seconds), written to this project. Putting it on the knights-hockey site is out of scope for now.

## Goals
- Feels like a pro game-night intro package: TV-broadcast look, hard cuts on the beat, big slam type, a logo reveal finish.
- Uses only real team assets: the logo, the team's colors and fonts, and gallery photos.
- Fully reproducible: one command regenerates the MP4 from source and the downloaded assets.

## Non-goals
- No real player names, jersey numbers, scores, schedules, or standings. (The repo's data is placeholder anyway.)
- No site integration, no autoplay embed, no captions or alternate aspect ratios.
- No licensed music.

## Anti-goals (failure even if it technically renders)
- Visibly blurry or pixelated photos. The sources are only 600px wide.
- Cuts that drift off the beat, or a flat audio mix.
- Generic stock-template feel. It should look like it belongs to this team (green, gold, helmet logo).
- Naming a championship year. The photos are from the 2015-16 title but the video stays year-neutral.

## Look (decided: "TV broadcast")
- Palette from the site: deep green `#0a3d27`, near-black `#06170f`, bright green `#1fa65a`, gold `#feb81c`, ice white `#f4faf6`.
- Type: Barlow Condensed (800), uppercase, wide tracking. Source it from Google Fonts into a local `assets/` folder.
- Slanted green panels, gold slash accents, scoreboard-style lower thirds, a gold rule above a black bottom bar.
- Photos in desaturated color (about half saturation, so some color still shows), high contrast, slightly darkened, cropped tight on the action, with grain and a vignette to hide softness.
- Hero asset: `knights-hockey/web/public/logo.png` (600x704 RGBA, green helmet with gold outline).

## Structure (draft, builder may tune timing)
1. **0:00 Dark open.** Black, a spotlight sweep across the logo, white flash.
2. **0:04 Build.** Fast photo cuts, one per beat, with punch-in zooms and slam words (e.g. HUNGRY, PHYSICAL, RELENTLESS).
3. **0:16 Peak.** Stacked and split-screen photo panels as the beat doubles. The trophy photo lands as the payoff.
4. **0:24 Finish.** Logo slams in with a shockwave. Text "DELAWARE KNIGHTS HOCKEY. LACE UP." then fade to black.

## How it is made
Decided by the user: Python with Pillow and numpy, plus a synthesized beat. The rest are my calls:
- Pillow and numpy render every frame, with effects such as grading, grain, vignette, shake and wipes done in numpy.
- Frames are streamed to ffmpeg (already installed at `/opt/homebrew/bin/ffmpeg`) for encoding and muxing. Prefer piping raw frames over writing thousands of PNGs.
- Audio is synthesized in numpy (kick, snare, bass, risers, impact hits) and written as a WAV. The beat grid, tempo and the cut times come from one shared timeline so cuts land on beats.
- A project virtualenv holds Pillow and numpy.

## Inputs and assets
- Photos: 122 JPEGs (600px wide, mixed landscape/portrait) from the team's gallery, "2015-2016 Fall / Winter Championship". Already downloaded to the session scratch folder `.../scratchpad/photos/knightschamps-N.jpg`, N in 1-137, with gaps. Source URL pattern: `https://www.htosports.com/photos/hockey/DEKNIGHTSHOCKEY/knightschamps-N.jpg`. The user authorized downloading them. A fetch script in the project should recreate them.
- The trophy/scoreboard photo and a photo of a spectator on a phone are in the set. Most of the set is action shots of players in green jerseys, plus referees and a few spectators.
- Curate a shortlist of about 25 to 30 best action shots (clear subject, green jerseys, no spectators). The builder picks them by eye using a contact sheet. The trophy shot is the payoff.

## Constraints
- Ffmpeg here has no `drawtext` filter, so all text must be rendered in Pillow.
- Only 600px source photos, so keep any upscale modest, crop to subject, and lean on grade, grain and motion.
- Keep generated media and downloads out of git. Commit source only.

## Calls made while writing (author's calls, not user decisions)
- **Audio scope:** one synthesized track, no voiceover. Beat (kick, snare, hats, bass), risers, impact hits, plus a synthesized arena horn and a noise-based crowd swell at the peak. No licensed samples. "Not flat" means clear dynamics: a quiet open, a build, a loud peak, and a hard stop on the logo slam.
- **Fonts:** the site's real fonts are Barlow Condensed (headings) and Barlow (body), per `knights-hockey/web/index.html`. Use Barlow Condensed for all slam words and graphics. Barlow only for small supporting text. Both are Google Fonts, free to use.
- **Length:** target 30.0 s, accepted range 28 to 32 s. Lock tempo and bar count so the timeline is exact (for example 128 BPM x 16 bars = 30.0 s). The finish (logo slam, text, fade) takes the last 6 s.
- **Review checkpoint:** before the full render, produce a contact sheet of the photo shortlist and a low-res preview render, and show them to the user for sign-off.
- **Logo resolution:** the only logo source is the 600x704 PNG. Never display it larger than about 1.5x its size (Lanczos), and hide the softness with glow and motion.
- **Trophy photo:** the scoreboard in it shows a score. Crop tightly to the people and trophy, or darken the scoreboard, so no score or year reads on screen.
- **People in photos:** the photos are from the team's own public gallery and the user directed their use. Exclude referees, opponents' close-ups, and spectators from the shortlist.

## Left to the builder
- Exact tempo (around 128 to 140 BPM is a guess), cut timings, slam-word list, easing curves, and effect details.
- Project layout, module split, and how to test it (for example a low-res preview render, and checking duration, resolution, and that cut times align to the beat grid).
- Which photos make the shortlist.
