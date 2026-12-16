# 12-zone matchup engine + weekly learning loop (2026-12-16)

A pre-game matchup engine for every game, plus a Tuesday/Wednesday champion/challenger loop that scores ceiling calls
walk-forward. Research only: it ranks WR / TE / RB ceiling spots and never places a bet.

## Run it

```bash
pip install pyarrow pandas numpy
python -m engines.matchup12.loop walkforward --season 2026 --start 9 --end 14   # replay wk9-14 (~3 s, cached features)
python -m engines.matchup12.report --season 2026 --week 15 \
    --weather runs/blueprint_slate_2026_wk15/weather.json                        # every week-15 game (~5 s)
python -m engines.matchup12.audit --season 2026 --start 4 --end 14              # Phase 2 misses + feature ablation
python -m engines.matchup12.loop weekly --season 2026 --weather <nws json>      # what the scheduled job runs
python -m engines.matchup12.loop tuesday --season 2026 --week 15                # grade one week by hand
python -m engines.matchup12.loop wednesday --season 2026 --week 15              # validate / promote by hand
python -m engines.matchup12.refresh_ngs                                         # new timestamped NGS pull
python -m engines.matchup12.calibrate_weather                                   # re-measure the weather dampener
```

First build of the feature cache (`runs/matchup12/features_<season>.parquet`) takes about 30 s per season.
`.github/workflows/nfl-matchup12-loop.yml` runs `refresh_ngs`, the NWS forecast and `loop weekly` on Tuesday,
Wednesday and Saturday at 10 AM ET, then commits `runs/matchup12/`.

## Modules

| file | what |
|---|---|
| `data.py` | season loaders (pbp log, FTN, newest NGS pull, snaps, weekly roster, Sharp snapshots) |
| `grid.py` | 12 zones (L/M/R x <0, 0-9, 10-19, 20+); defense vulnerability box; rolling QB spray; player target-zone profile; overlap score; weather factor |
| `usage.py` | player-game box lines + PPR, breakout labels, rolling usage (last 7 vs season), defense allowed per game + rank 1-32 overall and to WR/TE/RB |
| `features.py` | one row per skill player per game, as of the week before |
| `model.py` | numpy logistic P(breakout), linear q90 PPR, ridge mean PPR; drift-capped update; Precision@K, pinball, RMSE |
| `taxonomy.py` | FN/FP tags: volume vs efficiency, and injury_role / weather / turnover_luck / scheme_zone / variance |
| `loop.py` | init, pregame freeze, Tuesday grade, Wednesday challengers + promotion, rollback, MODEL_LOG |
| `report.py` | per-game scouting report + SLATE.md (top 20 ceiling calls) |
| `audit.py` | Phase 2 audit and held-out ablation of each zone / interaction feature |

## Definitions

* Zone = charted target point (nflverse `pass_location` x `air_yards`), offense's view, same taxonomy as `engines/spatial/zones.py`.
* Defense box: targets allowed per zone, completion %, YPA, 20+ yard catch rate, EPA/target, each shrunk to the league
  zone value with 25 pseudo-targets. Weakness = 0.5 x (YPA / league) + 0.5 x (20+ rate / league), 1.0 = average.
* QB spray: share of the offense's last-7-game targets per zone (expected starter's throws only when he has 100+), as a
  ratio to league share.
* Player profile: share of his last-7-game targets per zone, shrunk to his position with 8 pseudo-targets.
* Mismatch = sum over zones of player share x QB ratio x defense weakness (x weather factor). 1.0 = neutral.
  `qb_fit` is the first two terms, `def_fit` = mismatch / qb_fit.
* Breakout: WR/TE 110+ rec yds or 22+ PPR; RB 130+ scrimmage yds and a TD, or 22+ PPR. (QB rule is recorded but QBs
  are not modeled yet.)
* Weather: measured on 2021-25 outdoor targets (n 42,892 calm / 5,260 windy / 646 freezing). Wind 15+ mph: 20+ yd zone
  x0.74 (YPA x share), 10-19 x0.955, behind LOS x1.04. Freezing precip: 0-19 yd x0.88, behind LOS x1.25, 20+ x1.01
  (no deep dampening found; small sample).

## What the data cannot do

No free 2026 source has routes run, route participation / YPRR, pre-snap alignment (wide / slot / inline / backfield),
per-play coverage shell or per-play time to throw. So: route tree = target-location profile; alignment = roster
position; shell x route uses Sharp's season man/zone/MOFC table and personnel x box uses Sharp's season 11-personnel
rate. Both Sharp tables are snapshots with no week stamp, so they appear in reports as `ctx_*` context and never in a
walk-forward fit. Blitz and light-box rates come from FTN per play (weeks before the game). Time to throw and RYOE come
from NGS weekly rows (weeks before the game). Backtest weather is the observed game weather from play-by-play.

## Edge layer (`edge_layer.py`, 2026-12-16)
Keeps the mean projections (`base_mean_*`) and adds `breakout_edge_score` from four pre-game components
(market_edge, drive_starve_lift, def_injury_boost, alignment_match), each tested by a point-in-time ablation against
the usage baseline. Flags stay `projection_ready=false`, `production_weight=0.0`. Results and verdicts:
`research/matchup12_edge_layer/README.md`. Run `python -m engines.matchup12.edge_layer` (ablation) or
`--live-week N --out DIR` (card; re-run after inactives so prop lines are posted).
