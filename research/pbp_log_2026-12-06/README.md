# Play-by-play log + same-night game reviews (2026-12-06)

Rico asked (12-06): log every play-by-play so the AI can learn why players were suppressed or broke out, and for
every finished game grade the pre-game projections and reads, say which reads were good or bad and why, and feed
that into the learning loop. Research only. `projection_ready` stays false.

## What is logged now

| data | where | coverage |
|---|---|---|
| nflverse play-by-play, full seasons | `data/historical/nflverse/pbp_<season>.parquet` (2024: `play_by_play_2024.parquet`) | 2018-2025, every game. **New: 2019, 2021, 2023, 2025** (2025 used to be a /tmp download) |
| 2026 play-by-play | `data/historical/pbp_log/2026/wkNN/` (one file per complete week, one per game while a week is in progress) | weeks 1-12 all 180 games; week 13 as games finish |
| same-night play log | `data/historical/pbp_log/2026/wkNN/<game>.espn.json.gz` (raw) + `.espn.parquet` (parsed to nflverse columns) | every finished game nflverse has not posted yet; dropped by the loader once nflverse has the game |
| FTN charting 2026 | `data/historical/nflverse/ftn_charting_2026_pulled_*.parquet` | weeks 1-12 complete (the old file had week 12 = 5 of 16 games) |
| snap counts, weekly rosters 2026 | `..._2026_pulled_*.parquet` | weeks 1-13 so far |
| participation (coverage/route/pressure per play) | `data/historical/nflverse/charting/participation_<season>` | 2023-2025 only |
| schedule, scores, closing lines, weather | `games.csv` + `games_2026_pulled_*.csv` | all |

Not reachable: nflverse `pbp_participation_2026` returns 404 (not published), so 2026 has no per-play coverage,
route or measured pressure. ESPN's play log has no EPA, air yards or FTN charting; those fill in when nflverse posts.

Coverage table: `data/historical/pbp_log/COVERAGE.md` (rewritten by every refresh).

## How close is the same-night ESPN log to nflverse?

`python research/pbp_log_2026-12-06/espn_parse_check.py --weeks 11 12` re-parses ESPN for 29 games nflverse
already has (367 player-games with 3+ targets or carries):

| | exact match | mean abs diff |
|---|---|---|
| targets | 98.2% (99.8% within 1) | |
| receiving yards | 95.4% | 0.5 yd |
| carries | 92.9% | |
| rushing yards | 94.1% | 0.3 yd |

Remaining carry differences are aborted snaps and laterals. Graded stats come from ESPN's official box score anyway;
the play log is used for the "why" (share, game state, big plays).

## What the learning loop now reads

`postgame_review.data.pbp()` reads every logged play through `pbp_log.load_season`; snaps, FTN and the schedule come
from the newest pulls, so week 13+ flows in with no code change. New tags from the play-by-play, on top of the
existing ones (final margin vs spread, target/carry share vs prior 3 games, snaps, teammates out, defense allowed vs
its norm, one big play, drops, weather, week-to-week QB change):

- `trailed_by_9plus_most_of_game` / `led_by_9plus_most_of_game` (share of the team's snaps with that score)
- `garbage_time_volume` (35%+ of the player's targets/carries came at win prob under 10% or over 90% after halftime)
- `blowout_rested_or_clock_killed` (team ran 35%+ of plays in garbage time and the player came in under)
- `qb_left_game` (the QB who took the first dropback was not the main passer, or a second QB had 8+ dropbacks)

## Same-night game reviews

```bash
python -m postgame_review.game_review                 # every newly finished game of the latest week
python -m postgame_review.game_review --week 13 --redo
```

Per game: logs the plays, runs the packet grader (`grading.grade --actuals espn --write`), grades the learning loop's
live reads and the Sunday card flags against ESPN's box score, explains each with the tags above, and writes
`research/game_reviews/<season>_wkNN/<game>.md` (grade, good reads, bad reads, breakouts, suppressed, every bet read,
what the misses had in common, game flow). Every graded read with its reasons is appended to
`data/historical/postgame_lessons/<season>_wkNN_graded.csv`.

Grade = share of player props where our pre-game number was on the right side of the book line (A 65%+, B 57%+,
C 50%+, D 43%+, F below). One game is about 40 props, so a game grade describes that game; it proves nothing about edge.

Pre-game reads are snapshotted into `data/historical/pregame_reads/<season>_wkNN/` (the live reads command now saves a
copy there itself), so the grade always uses the reads as they stood before kickoff.

## Schedule

`.github/workflows/nfl-pbp-log.yml`: Sunday ~4:30 PM and ~7:45 PM ET, after SNF, after MNF, after TNF, and Tuesday/
Wednesday morning when nflverse posts the full week. Each run logs, grades new games and commits.

## Known limits

- The learner's walk-forward refit (`python -m postgame_review.run`) still needs sim_v7 walk-forward rows for the
  week (runs/simv7_wf covers 2026 weeks 4-12). Week 13 reviews are saved as graded lessons; they enter the refit when
  week 13 engine rows are generated.
- Live reads for week 13 were made before inactives (`live_w13_pre_inactives`), so players ruled out still appear as reads.
- SF-NYG had no live reads in that file (packet grade only).
