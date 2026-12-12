# postgame_review: the model learns from every game it projected

Research only. `projection_ready` stays false. No production engine, workflow or
default flag is changed by this package.

## What it does (one loop per week)

```
 engine projections (walk-forward sim_v7)      FanDuel lines / closing spreads
              \                                   /
               1. GRADE  every projection vs outcome vs book (8 markets)
                         |
               2. EXPLAIN each result: volume part vs efficiency part,
                         + game facts (script, share, snaps, teammates out,
                           QB change, defense collapse, big play, drops, weather)
                         |  -> structured rows (attributions_graded.csv.gz)
               3. FEATURES for LATER weeks from that history (pre-game only)
                         |
               4. LEARN  a correction per market, refit weekly on earlier weeks
                         |  -> lessons.csv: HELD UP / NOT PROVEN / HURT
               5. DECIDE take the line / step up to an alt rung / pass,
                         thresholds chosen on dev weeks, frozen for eval weeks
```

Markets: receiving yards, receptions, rushing yards, passing yards, combined
(rush + rec) yards, anytime TD, spread, total.

## Combined-yard forecast integrity

SIM V7 forms the per-trial combined market from the same player's rushing and
receiving draws. The archived walk-forward parquet files retain only marginal
quantile grids, so the grader must not reconstruct a combined distribution by
adding those grids independently. `grade.build()` now emits combined-yard rows
only when a paired archive is supplied. The archive path is set with
`POSTGAME_PAIRED_DRAWS`; its long-form schema, identity checks, point-in-time
timestamps, trial completeness, input hash and code SHA are validated by
`postgame_review.combined_yards`. With no paired archive, combined-yard
forecasts are unavailable and therefore are not graded or learned from. Actual
combined outcomes remain available from the box-score join.

This checkout currently has no paired historical draw archive. Existing
combined rows that were reconstructed from the two marginal quantile grids are
not eligible evidence. For a prospective run, add `--archive-paired-draws` to the protected SIM V7 CLI.
The run writes one append-only Parquet artifact per game and puts its SHA-256,
row count and Git revision in the SIM V7 receipt. It includes eligible named
scripts, the residual, and the complete unconditional mixture. The legacy
grader selects MC unconditional draws by default. Exact bookmaker push odds
come from the paired draws when a line is available. The grader leaves missing
box-score participation ungraded. A missing box score alone cannot establish a
sportsbook void.

## Commands

```bash
pip install pyarrow            # pbp parquet
# 2025 play-by-play (not in the repo; same file the RB audit uses)
mkdir -p /tmp/nfldata && curl -L -o /tmp/nfldata/play_by_play_2025.parquet \
  https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_2025.parquet
git fetch origin claude/project-thread-4huwmz   # odds history (read with git show, never checked out)

python -m postgame_review.run --out research/postgame_review_<date>      # ~4 min, full backtest + weekly review
python -m postgame_review.live --week 13 --inactive <gsis ids> \
    [--weather w.json] [--scanner-card bet_card.csv] --out <dir>         # ~45 s, today's learned reads
python -m pytest -q postgame_review/tests
```

## Data used

| piece | source | weeks |
|---|---|---|
| projections | `runs/simv7_wf/bt25.parquet`, `bt26_fresh.parquet` (sim_v7 mc quantile grid, cutoff before the week) | 2025 wk10-18, 2026 wk4-12 |
| outcomes and "why" facts | nflverse pbp 2025 + `pbp_2026_w1_12`, FTN charting, snap counts, weekly rosters | 2025, 2026 wk1-12 |
| starting QB before kickoff | `derived_pit/depth_qb1_snapshots_2025_2026.csv` | both |
| book lines | FanDuel main + alt from `data/odds_history/clean/quotes_props.csv.gz` (PR #214 branch) | 2025 all, 2026 wk3-12 (alt wk6+) |
| spread/total | nflverse closing `spread_line`, `total_line` | all |
| contact / tackling / coverage (review section + opt-in features) | PFR advanced stats via nflverse, `postgame_review.pfr_adv`, `data/historical/nflverse/pfr_advstats/` | 2018-2026 |

## Leakage rules

- Features for week w use results from weeks before w only (`_shrunk_prior` aggregates by week then shifts; tested).
- The learner is refit per week on rows with an earlier week only (tested by corrupting later outcomes).
- Two pre-game facts are proxies: inactive teammates = "no snaps this game" (known at inactives in practice), and
  weather = the game-record weather (a forecast stand-in). Starting QB uses the point-in-time depth snapshot, not
  who actually threw.
- Decision thresholds are picked on dev (2025 wk10-18 + 2026 wk4-7) and frozen for 2026 wk8-12.
