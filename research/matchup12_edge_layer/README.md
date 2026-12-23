# Mean projections + pre-game breakout edge layer (2026-12-16)

Code: `engines/matchup12/edge_layer.py`. Re-run: `python -m engines.matchup12.edge_layer` (~4 min, writes
`edge_ablation.json` and `edge_backtest_<season>.csv` here); week card:
`python -m engines.matchup12.edge_layer --live-week 15 --out runs/matchup12/edge_2026_wk15`.

Every row carries `projection_ready=false` and `production_weight=0.0`. Research only.

The folder Rico named (`outputs/workflow_runs/research_breakout_static_replay_20261216/`) is not in the repository on
any branch, so it must be on his Mac only. This build uses the repo's own usage baseline (`features.BASE`, the same
one the weekly loop freezes as its static baseline).

## Output per player
- `base_mean_rec_yds`, `base_mean_rush_yds`, `base_mean_receptions`, `base_mean_carries`, `base_mean_ppr`: ridge on
  usage + opportunity-model features, fit each week on earlier weeks only. Walk-forward RMSE wk9-end:
  PPR 5.61 (2025) / 5.58 (2026), rec yds 22.2 / 23.0, rush yds 15.0 / 14.4.
- `breakout_edge_score` = logit(P breakout | usage + kept components) - logit(P breakout | usage). Also
  `edge_<component>` for each component alone, so you can see what each would have said.

## Point-in-time rules
- Prop lines: FanDuel main rec / rush yards, last quote with `snapshot_utc < kickoff_utc` (tested). 2025 captures are
  ~12 min before kickoff (after inactives); 2026 are 6-37 h before. Live card uses `pregame/direct_lines` only if the
  file was retrieved before that game's kickoff. 2026 wk10 (1 game) and wk14 (2 games) have almost no saved props.
- Drive starve, lane allowance, run-direction allowance: weeks before the game only.
- Defensive injuries: that week's official injury report (Out / Doubtful) against defensive regulars (>= 50% snaps
  last 3 games). Not snap counts from the game itself.
- Pre-snap alignment (slot / wide / inline) is in no free 2026 source. `alignment_match` uses the player's throw lane
  (left / middle / right) and RB run direction instead. Anytime-TD lines exist only for 2026, so they are not used.

## Ablation (plain walk-forward, top-10 hits per week; milestone 27/60 = 45%, target 38/60 = 62%)

| step | 2025 wk9-18 | 2026 wk9-14 | WR / RB breakouts outside top 20 (25 ; 26) | PPR RMSE (25 ; 26) |
|---|---|---|---|---|
| usage baseline | 28/100 | 22/60 | 52/34 ; 30/18 | 5.661 ; 5.637 |
| + market_edge | **41/100** (+13, CI +6..+21) | **29/60 = 48.3%** (+7, CI 0..+14) | 45/29 ; 28/17 | 5.447 ; 5.496 |
| + drive_starve_lift | 29 (+1) | 22 (0) | 50/35 ; 31/19 | 5.671 ; 5.638 |
| + def_injury_boost | 29 (+1) | 23 (+1) | 48/37 ; 32/17 | 5.667 ; 5.642 |
| + alignment_match | 27 (-1) | 25 (+3, CI +1..+5) | 49/34 ; 29/17 | 5.657 ; 5.628 |
| + all four | 42 (+14) | 29 (+7) | 44/30 ; 30/16 | 5.460 ; 5.501 |
| market: lines only (team total, win prob) | 31 | 27 | | 5.640 ; 5.601 |
| market: prop lines only | 42 | 25 | | 5.456 ; 5.513 |
| loop champion (usage + volume + efficiency) | 29 | 28 | 50/30 ; 28/15 | 5.617 ; 5.572 |
| champion + market_edge | 40 | 28 | 43/30 ; 27/18 | 5.467 ; 5.507 |
| champion + def_injury_boost | 29 | 31 | | 5.619 ; 5.576 |

## Verdicts (vs usage baseline, gate in `edge_ablation.json`)
- `market_edge`: **keep**. More hits and lower RMSE in both seasons, 2025 CI clear of zero. Most of it is the prop
  line itself (the book's own projection, posted after inactives in 2025). In 2026 the team total + win prob carry it.
- `drive_starve_lift`: **reject**. +1 / 0 hits, RMSE worse in both seasons.
- `def_injury_boost`: **reject**. +1 / +1 hits, RMSE worse in both. 2026 on top of the champion it gives +3 hits, but
  2025 gives 0; one season is not enough.
- `alignment_match`: **insufficient_evidence**. +3 in 2026 (CI +1..+5) but -1 in 2025; RMSE slightly better in both.
- On top of the current champion, market_edge adds +11 hits in 2025 and 0 in 2026, so it is
  insufficient_evidence there. The champion is not changed.

Milestone: 45% is reached in 2026 (29/60 = 48.3%) with market_edge; 62% (38/60) is not reached by anything.
Samples are 60 and 100 top-10 calls, so a few hits either way is noise.

## What this means for game day
The gain comes from lines posted close to kickoff. The week card should be re-run after inactives (about 90 minutes
before kickoff) once FanDuel props are up; on Wednesday only 7 of 16 week-15 games have props saved.
