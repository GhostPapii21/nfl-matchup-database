# Week 14 - Phase 3: film analysis (RESEARCH ONLY)

Not validated. Not betting advice. projection_ready=false. Production weights unchanged (0.0 for everything here). No game marked learning-complete.

## Footage status (all 15 games)
| Status | Games |
|---|---|
| Continuous full-game / all-22 | **none** (not available without login or a paywall; none was bypassed) |
| Sampled frames from the official NFL.com highlight reel | all 15 (see `footage_manifest_wk14.csv`: page URL, duration, resolution, sha256 of the scratch copy) |
| Captions | fragmentary or none (the subtitle tracks cover only a few seconds each) |

- MIN_NE is the official highlight reel (~340 s, 720p), not continuous game footage. The other 14 are 432p reels of 197-389 s. The NO_CAR reel is only 197 s.
- Videos were downloaded only to `/tmp` scratch and deleted after extraction. No video is committed. YouTube asked for a bot sign-in, so it was not used (no cookies or login workaround).
- The assistant cannot watch video. All analysis uses sampled still frames.

## Method
1. **Scorebug read**: 1 frame/s, bottom-strip crop, read by a vision model (OpenAI API, key from env) for quarter, clock, down/distance and score.
2. **Play identity**: each scorebug row is matched to an nflverse pbp play_id by quarter + clock within 12 s + exact down/distance. That gives 292 matched clips across 15 games.
3. **Tactical read** (key plays only: 15+ yd gains, TDs, INTs, sacks, lost fumbles, 3rd/4th-down passes): 3 stills (-1 s, +1.5 s, +3 s from the estimated snap) go to a vision model. The prompt forbids filling visual fields from pbp. Post-rule: the shell is forced to `unclear` whenever the deep area is not fully in frame (158 of 198 reads).
4. **QA**: model alignment is checked against pbp `shotgun` (independent source), and 4 human spot-checks are logged in `scripts/human_spotcheck.json`.

## Verification taxonomy (`verification_status`)
- `play_identity_matched_scorebug` (78): clip identity only, no tactical read.
- `play_identity_matched_scorebug; tactical_fields_model_read_unverified` (198): identity matched. Every tactical field is an **unverified model read**.
- `excluded_frames_do_not_show_play` (16): the stills missed the snap or the frames were mis-timed. Excluded.
- `coverage_assignment` = `not_determinable_from_highlight_reel` for **all 292 rows**.

## QA result (why model reads get zero weight)
- Alignment agreed with pbp on 158/198 (79.8%). Always guessing "shotgun" would have scored 141/198 (71%).
- 40 of 57 under-center snaps were called shotgun. The model also defaults to "4 rushers" and self-reports confidence around 0.95, so its confidence is uncalibrated.
- Human spot-checks: 1 agree (BUF_GB 1869), 1 alignment wrong (LA_SF 85), 2 where the shell claim was unsupported (MIN_NE 1727, PIT_JAX 1169).
- Conclusion: highlight-reel stills support **play identity, broad play shape and catch-point context only**. They do not support coverage assignments or route concepts. Celebration and replay footage was not used for tactical inference.

## Files
- `footage_manifest_wk14.csv`: per-game source and status.
- `film_observations_wk14.csv`: game_id, play_id, footage source, video timestamp, visible evidence, inferred mechanism, verification status, limitations.
- `film_qa_wk14.json`: counts and agreement.
- Builds on the PR #307 archive (research/wk14_coverage_assignments/, 336 proxy rows, none visually verified). That archive is left untouched; its coverage rows remain unverified.
- `scripts/`: grab.py (NFL.com HLS via Playwright, 540p cap), ocr_bug.py, match_read.py, aggregate_film.py, digest.py, build_p4.py, sheets.py.

## Blockers for real coverage charting
- No authorized continuous or all-22 source was available on the box (NFL+ Premium / All-22 needs a paid login, which was not used).
- `GEMINI_API_KEY` and `YOUTUBE_API_KEY` are not present.
- tesseract is not installed (no sudo), so the vision-model scorebug read was used instead.
