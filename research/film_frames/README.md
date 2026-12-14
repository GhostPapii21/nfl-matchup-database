# Ghost6 sampled-frame film notes (Week 14, 2026)

**What this is:** Ghost6 (Claude, in the postgame learning thread) looked at still frames from the
official NFL.com highlight video of each Week 14 game. This is real visual input, but it is
**sampled stills, not continuous full-motion film**, and only covers the plays the highlight shows.

**Why NFL.com and not YouTube:** YouTube refuses this cloud machine on every route (sign-in / bot
check). The official NFL.com game pages play in a normal headless browser with no sign-in, so the
frames come from there. No access control was bypassed. Frames are not committed (NFL copyright);
only the derived play index (`plays.json`) and Ghost6's notes (`notes.json`) are.

## Pipeline
1. `node tools/film_frames/capture_nflcom.js <nfl_com url from research/film_learning/video_manifest_2026_wk14.json> <dir> 1.5`
2. `python -m engines.film_frames ocr --dir <dir>` (reads the broadcast scorebug with rapidocr_onnxruntime)
3. `python -m engines.film_frames match --dir <dir> --game <game_id>` (frame -> play by quarter + clock, down & distance breaks ties)
4. `python -m engines.film_frames sheets --dir <dir>` (contact sheets, two frames per play, + `plays.json`)
5. Ghost6 looks at the sheets and writes `notes.json` (`n` = play number on the sheet, `visible` = what is on screen,
   `inferred` = what Ghost6 concluded, `conf`, optional `nameplate`, `role: "defender"`).
6. `python -m engines.film_frames convert --dir <dir> --game <game_id> --notes notes.json`
   -> `research/film_intake/2026_wk14/<game_id>.ghost6_frames.json`, then `engines.film_intake` verifies it vs play-by-play.

## Week 14 result (all 13 games, 2026-12-14)
- 149 notes; 137 line up with the play-by-play under the film-intake check (quarter + clock within 30 s, named player on the play).
- Scoring calls: 51 of 54 "touchdown" notes and 30 of 30 "field goal good" notes match a real score in the play-by-play.
- Named players: about 2 in 3 are right (31 of 46 on a strict name check). Most misses come from the
  jersey-number lookup on the nflverse weekly roster or from naming the player celebrating instead of the scorer.
- Every game stays **EXTERNAL_ANALYST_UNVERIFIED**: highlights do not show every target, so the
  comprehension exam (most-targeted receiver, longest play) is left blank rather than guessed.
- Nothing here changes a model weight. Notes are recall material for the learning loop only.
