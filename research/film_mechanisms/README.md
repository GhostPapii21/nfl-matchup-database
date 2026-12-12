# film_mechanisms — NFL 2026 wk1-12 mechanism extraction (shadow only) — refs NFL-98 / NFL-99 / NFL-100
Built Dec 10, 2026 (ET) for Rico. Nothing here changes sim_v7, weights, formulas, calibration, projection_ready, protected flags or protocol files. Every lesson is `shadow_quarantined`, `applies_to_sims=false`.

## Run
    python3 tools/extract_data_mechanisms.py   # data layer, all 179 games / 32 teams -> data_layer/
    python3 tools/build_games.py               # per-game files, coverage, film lessons, rollups
    python3 tools/governance_check.py          # exit 7 if a required topic/team is missing (FILM_LEARNING_GOVERNANCE.json)
    python3 tools/film_wide.py <game_id> <tag> <asset> wide 16   # fetch ONE film, sample wide shots, delete the temp copy
On the box these run inside closed_loop/weekly_loop.py (rc=7 on governance failure). Set NFL_REPO to a checkout of nfl-matchup-database.

## Contents
| path | what |
|---|---|
| FILM_LEARNING_GOVERNANCE.md / .json | the 10 required topics, lesson schema, fail rules |
| coverage/ | film coverage by game and team (wk1-12), film game list |
| games/<game_id>.json | 179 per-game files: film status + reviewed frame timestamps + observations, AI video-text tactical lines, pbp/FTN mechanisms per team |
| data_layer/ | team, RB, QB, receiver, TE-susceptibility, WR-100, breakout, 3rd-down tables + lessons_data_wk1_12.json |
| film_obs.json / film_lessons_wk1_12.json | frame-level film observations (game, timestamp) and the lessons built from them |
| rollups/team_<TEAM>.md, rollups/topic_<topic>.md | per-team and per-topic rollups |
| film_processing_log.jsonl | every film fetch: asset, duration, frames sampled, time (ET) |
| inputs/ | film manifest copy + AI video-text evidence file used by build_games.py |

Contact-sheet frames are kept only on the box (copyrighted footage), not in git.

## Honest limits
- Film review = sampled wide broadcast frames (8-20 per game) from highlight cuts, 5 full games and player clips. It is not snap-by-snap charting; coverage shells are usually not fully visible.
- 2026 coverage-shell labels do not exist in the data (nflverse participation 2026 unpublished, FTN has no shell). Topic g uses blitz/no-blitz as a proxy.
- Film covers weeks 1-9 only; weeks 10-12 have no archived film.
