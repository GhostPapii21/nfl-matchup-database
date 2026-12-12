# Broken tackles, yards after contact and coverage allowed: stored, in the reviews, tested (2026-12-07)

Research only. `projection_ready` stays false. The production learner and live reads are unchanged: the new
features are opt-in (`features.PFR_GROUPS`) and none of them earned a place.

## What was added

| piece | where |
|---|---|
| Pro Football Reference advanced stats via nflverse, one row per player per game, 2018-2026 (rush, rec, def, pass) | `data/historical/nflverse/pfr_advstats/` (+ `.provenance.json` each, `pfr_gsis_map.csv`) |
| loader: `offense_games`, `defense_games`, `team_defense_games` | `postgame_review/pfr_adv.py` |
| 2026 refresh: new dated file only when the release changed (it updates daily) | `python -m postgame_review.pbp_log refresh` now also runs `pfr_adv.refresh` |
| coverage table (PFR column per 2026 week + per-season table) | `data/historical/pbp_log/COVERAGE.md` |
| "Contact and coverage" section in each game review, filled once PFR posts (1-2 days after the game) + per player-game rows for the loop | `python -m postgame_review.contact_review` -> `research/game_reviews/...md`, `data/historical/postgame_lessons/<s>_wkNN_pfr.csv` |
| workflow | `.github/workflows/nfl-pbp-log.yml`: contact-review step after grading, extra Thursday run for MNF |

Stored: 2018-2020 256 games/season, 2021 272, 2022 271, 2023-2025 272; 2026 weeks 1-12 complete + KC-LA (wk13 Thursday) as of 2026-12-07 10:51 UTC.

What PFR has: yards before / after contact, broken tackles (rush and after the catch), drops, and per defender:
targets, catches, yards, TDs and passer rating allowed in coverage, YAC allowed, missed tackles, pressures.
What it does not have: blown coverages, the covering defender on routes that were not targeted, grades.
PFR's broken-tackle counts run lower than PFF's "forced missed tackles" (different charters).

## Held-out test: do these features improve the learned projections?

`python research/pfr_contact_coverage_2026-12-07/evaluate.py` (~40 s after the base frame is cached).
Same walk-forward learner as `postgame_review.run` (fit on weeks before w only). Features, all from games before kickoff:

- `pfr_contact`: player's yards after contact per carry, broken tackles per 100 touches (last 12 games, shrunk to league)
- `pfr_tackling`: opponent missed-tackle rate, yards after contact allowed per carry (last 6 games)
- `pfr_coverage`: opponent coverage yards per target (team, last 6) and of the defenders who played this game (their own last 16 games). The "who played" part uses the game's own defender list, the same proxy as the loop's inactive-teammate feature.

Eval slice = 2026 weeks 8-12 (70 games). Gain = drop in MAE (yards or catches per prop) vs the current learner; 95% CI by bootstrapping games.

| added | rec yds | receptions | rush yds | pass yds | combined |
|---|---|---|---|---|---|
| contact | +0.00 (-0.01, +0.02) | 0.00 | **+0.04 (-0.01, +0.08)** | 0.00 | -0.01 (-0.04, +0.02) |
| tackling | +0.00 (-0.02, +0.02) | 0.00 | -0.01 (-0.02, +0.00) | 0.00 | +0.01 (-0.01, +0.02) |
| coverage | -0.00 (-0.05, +0.03) | -0.00 | 0.00 | -0.07 (-0.39, +0.23) | 0.00 |
| all three | -0.00 (-0.05, +0.04) | -0.00 | +0.03 (-0.02, +0.07) | -0.07 (-0.40, +0.24) | +0.00 (-0.04, +0.04) |

Verdict: **NOT PROVEN for every group and market.** Gains are hundredths of a yard on MAEs of 8-64 yards. Side-of-the-line
hit rate vs FanDuel moved by at most 1 point either way (rec yds 49.8% -> 48.8% with coverage, combined 50% -> 52% on 46 props).
Full table: `results.csv` (also the 2026 wk4-12 slice).

Why it adds nothing: the learner already carries a defense-bias term (what players did vs this defense) and a
player-bias term (his own past misses). Team coverage yards per target and missed tackles are mostly what those
already measure. Yards after contact is not sticky enough game to game to move a rushing projection.

One raw pattern checked and explained away: low yards-after-contact players beat the learned rushing number by
~7-8 yards (correlation -0.15 to -0.17, stable 2025 and 2026). Split by position it is a QB effect (QBs have low
contact yards and the engine under-projects QB rushing by ~8-18 yards in every quartile); within RBs the
correlation is -0.02 to -0.05. The QB rushing under-projection is worth its own look; it is not a contact signal.

## Where the data does help

The game reviews: a miss can now be read as line vs runner. Example, CAR-TB week 12: Hubbard 25 carries,
2.8 yards before contact and 5.1 after contact per carry (his prior 1.8), so the 198 yards came from him, not the
blocking. TB missed 12 tackles (18%) and Jacob Parrish allowed 5/5 for 113 in coverage.
