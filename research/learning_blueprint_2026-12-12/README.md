# Learning blueprint, causal reasoner and Sunday slate engine (2026-12-12)

Rico's spec, Parts 1-4. Research only: nothing here is a pick, nothing writes production weights,
and `projection_ready` is untouched.

## What was built

| Part | Module | What it does |
|---|---|---|
| data | `analytics/pit_data.py` | Every row gets `avail_ts` (pbp/FTN = kickoff + 4.5 h; NGS weekly = last kickoff of the week + 1 day; 2023-25 participation = Feb 15 after that season; Sharp coverage = its pull stamp). `asof_filter` keeps `avail_ts < as_of` only. Raw files are read, never written. |
| 1 | `analytics/learning_blueprint.py` | `Blueprint.build(as_of)` makes the four memory layers: defense front/blitz profiles (situational 5+ rates, 4-man vs 5+ disruption, coverage behind the rush, soft spots when blitzing), QB archetype / 4 vs 5+ splits / checkdown tree / drive index, the QB x receiver x defense zone matrix with `intersection()`, and weather/venue/roster-shock curves. `recall()` lookups take under 0.1 µs (dict recall; the build itself is about 12 s). |
| 2 | `reasoning/matchup_reasoner.py` | Ten causal edge types (clash of styles, breakout and limiter triggers). Each edge carries its sample, out-of-sample reliability, confounders (garbage time, backup QB) and a weight. |
| 2 | `reasoning/edge_backtest.py` | A walk-forward test of every edge type against a control group, which writes `reasoning/edge_reliability.json`. |
| 3 | `sim/pbp_sim.py` | A drive-by-drive, play-by-play Monte Carlo. Each dropback is a chain: rush plan, pressure, sack/scramble/throwaway/INT, zone, target, catch, yards. Field position, penalties, 4th downs and clock all interact. |
| 3 | `sim/sunday_slate_engine.py` | `generate_sunday_breakdown(week, slate_date)` builds the game-by-game report (script/drives, trench/blitz, spatial, player P25/P50/P75 with tags) and stores one thesis per game before kickoff. |
| 4 | `sim/grade_theses.py` | After the game it grades each thesis: whether each mechanism landed inside its predicted band, whether each edge moved the predicted way, and whether each player line landed inside its band. It appends to `data/historical/blueprint_ledger/mechanism_grades.jsonl` and writes the Domain Intelligence Grader (`domain_grades.json`). Live edge grades feed back into the reasoner's reliability, counting only grades made before each new `as_of`. |

## Point-in-time rule

`data_ts < kickoff_ts` is enforced in four places.
- `asof_filter`.
- An assert inside `Blueprint.build`.
- `Blueprint.check_before(kickoff)`, called for every game in the slate.
- `store_theses`, which refuses to store a thesis whose `created_at` or `max_data_ts` is not before kickoff. A retro run is never stored as a pre-game thesis.

The weather file and the roster/status pull must also be stamped before kickoff.

Documented exceptions:
- Backtests use the game-time weather string as the forecast.
- Positions for weeks before the first stored roster pull borrow the earliest pull. Only the position label is used.

## What the data cannot see (stated, never guessed)

- **Simulated pressure.** FTN only counts blitzers when 5+ rush.
- **Quick pressure under 2.5 s and per-play time to throw in 2026.** The participation feed is 404. 2023-25 team priors are shown instead.
- **Per-play coverage in 2026.** We have the 2025 participation prior and the Sharp season-to-date team snapshot, which is not split by rush count.
- **Five lanes.** pbp has left/middle/right only, so the grid is **3 lanes x 4 depths = 12 zones**, not 20.
- **Routes, TPRR and alignment.** Target share of team attempts is the proxy.
- **Shadow/bracket coverage on WR1.** No assignment data exists.
- **OL injury curves.**

## Results

### Causal edges: none hold out of sample yet

Development set: 2025 weeks 5-18 plus 2026 weeks 5-9. Held-out set: 2026 weeks 10-13. "lift" = the edge's hit rate minus the hit rate of all eligible non-fired players in the same games. Yardage is skewed, so a raw hit rate alone misleads.

| Edge | Dev n | Dev lift | Held-out n | Held-out lift | Verdict |
|---|---|---|---|---|---|
| wind_cap (QB pass yds down at 15+ mph) | 42 | +0.18 | 11 | +0.06 | too small (consistent sign) |
| four_man_vs_slow_qb (sacks up) | 24 | +0.08 | 10 | +0.13 | too small (consistent sign) |
| spatial_breakout (zone overlap >= 1.12) | 54 | +0.04 | 10 | -0.11 | too small |
| spatial_fade | 18 | +0.19 | 0 | n/a | too small |
| checkdown_volume | 118 | -0.01 | 26 | -0.15 | **fails** |
| blitz_beater | 33 | -0.15 | 6 | +0.52 | too small (signs flip) |
| blitz_struggler | 33 | -0.08 | 10 | +0.47 | too small (signs flip) |
| script_limited_rb / script_boost_rb | 94 / 112 | 0.00 / +0.05 | 19 / 18 | +0.02 / 0.00 | too small, no effect |
| drive_sustain | 57 | -0.04 | 11 | -0.14 | too small |

Every edge therefore has weight 0. The report shows them tagged "(unproven)" as explanations. They do not move any number. The weather layer itself (7 seasons of team-games) does hold: 15+ mph cuts yards per attempt to x0.93 (90% CI 0.91-0.95). That curve is applied inside the sim.

### Sim: held-out 2026 weeks 10-13 (calibrated on weeks 6-9 only)

The sim draws plays independently and lost the "play to the sticks" sequencing: it had too few short 3rd downs and came out about 5.7 points per team low. One global yards multiplier (1.2) was fit on weeks 6-9 (`sim/calibration_dev.json`). Weeks 10-13 were scored once afterwards (`sim/backtest_heldout_wk10_13.json`):

| Target | n | Sim MAE | Benchmark MAE | Sim bias | P25-P75 coverage |
|---|---|---|---|---|---|
| Team points | 114 | 7.85 | market implied 7.39 | -0.7 | |
| QB pass yds | 112 | 77.5 | trailing mean 72.6 | -4.6 | 43% |
| RB rush yds | 270 | 23.3 | 22.6 | -11.8 | 40% |
| WR rec yds | 369 | 25.1 | 25.4 | -7.7 | 51% |
| TE rec yds | 192 | 15.5 | 17.0 | +0.6 | 54% |

The market beats the sim on team points. The sim ties trailing means for WRs, is better for TEs, and is worse for QBs and RBs. RBs come in low (backups get carries in the backtest because inactives are unknown there). QB and RB bands are too narrow. Treat the sim as an explanation engine, not an edge.

## Commands

```bash
pip install pyarrow pandas
python -m engines.spatial.weather_week --season 2026 --week 14 --out runs/sunday_w14_blueprint/weather_w14.json
python -m sim.sunday_slate_engine --week 14 --date 2026-12-13 --weather runs/sunday_w14_blueprint/weather_w14.json --n 2000 --out runs/sunday_w14_blueprint   # ~30 s
python -m sim.grade_theses --week 14                        # after the games; appends grades, refreshes domain_grades.json
python -m reasoning.edge_backtest --with-2025 --out reasoning/edge_reliability.json   # ~4 min
python -m sim.calibrate --weeks 6-9 --n 60                   # dev-only calibration
python -m sim.backtest --weeks 10-13 --n 300 --out sim/backtest_heldout_wk10_13.json
python -m pytest -q analytics/tests reasoning/tests sim/tests
```

Re-run the slate after official inactives. The roster/status pull must be newer, and the engine uses the newest pull that predates `as_of`.

## Follow-up (2026-12-12 evening): missing data search, charted metrics, book comparison

**Searched for the missing metrics.**
- **Per-play 2026 coverage, time to throw and routes/alignment:** not free anywhere.
  - nflverse `pbp_participation_2026` is still 404. FTN releases participation only after the season.
  - PFF, FTN, SIS, SportsData and FantasyPoints are paid.
  - Sharp's team blitz/pressure tables for the 2026 season are behind the paywall; only excerpts are public.
  - NGS throw coordinates sit behind the NGS site's private API. That was not scraped (terms, and an earlier refusal).
- **Free and usable:**
  - nflverse `pfr_advstats` (PFR charting, CC-BY): per QB per game pressures, hurries, blitzes faced and bad throws; per defender pressures; drops; yards before/after contact.
  - NGS weekly receiving: separation and cushion.
  - Both were already stored. They are now in the blueprint as `layers["charted"]`, with a 48 h availability lag.
  - These replace the sack-or-hit proxy with **measured** pressure (league 24% of dropbacks vs about 15% for the proxy).

**Tested as switchable sim features** (`--features pfr_pressure,accuracy,contact`). Each was recalibrated on wk6-9 (the multiplier stays 1.2) and scored on wk10-13 and wk6-9. Files are in `sim/heldout/`.

| Variant (wk10-13) | RB rush MAE | WR rec MAE | TE rec MAE | QB pass MAE | Team pts MAE |
|---|---|---|---|---|---|
| base (no inactives) | 23.31 | 25.08 | 15.49 | 77.45 | 7.85 |
| + game-day inactives | **21.03** | **24.55** | 15.60 | 77.45 | 7.85 |
| + inactives + PFR pressure | 21.24 | 24.74 | 15.55 | 78.21 | 7.81 |
| + inactives + accuracy (bad throws, drops, separation) | 21.34 | 25.62 | 15.87 | 77.35 | 7.87 |
| + inactives + contact (RB yards after contact) | 21.20 | 24.76 | 15.53 | 77.52 | 7.94 |
| + inactives + all three | 21.19 | 25.53 | 15.54 | 78.01 | 7.90 |

- **Game-day inactives** (public about 90 min before kickoff) are the real gain. The RB bias went from -11.8 to -5.1 yds, and wk6-9 shows the same thing.
- **None of the charted metrics tightens accuracy.** They stay off by default and are kept for re-testing as weeks accumulate.

**How close to the books** (FanDuel main lines, last pre-kickoff quote; base + inactives):

| | wk6-9 line MAE / sim MAE | wk10-13 line MAE / sim MAE | sim side hit rate wk6-9 / wk10-13 |
|---|---|---|---|
| WR rec yds | 24.86 / 25.58 (n=301) | 25.08 / 25.08 (n=254) | 51.2% / 59.1% |
| TE rec yds | 19.16 / 19.85 (n=149) | 16.09 / 16.04 (n=122) | 55.0% / 54.9% |
| RB rush yds | 21.76 / 22.93 (n=205) | 24.33 / 25.48 (n=166) | 47.3% / 50.6% |
| QB pass yds | 55.5 / 62.4 (n=105) | 67.5 / 68.1 (n=24) | 56.2% / 70.8% |

- **The sim alone does not beat the line.** The 59% WR side rate in wk10-13 did not replicate in wk6-9 (51%). Pooled it is about 55% on 555 lines, so it is not proven.
- **The book blend helps slightly.** `0.2 * sim + 0.8 * line` was fit on wk6-9 and scored once on wk10-13: receiving MAE 22.00 vs the line's 22.16, gain +0.17 yd with a 90% game-clustered CI of 0.01 to 0.31. Rushing gain +0.06 is not significant. Passing has n=24.
- This matches the post-game loop's earlier lesson to move about 80% toward the book. The breakdown now shows `FanDuel line -> blend` wherever a line is saved (`sim/blend_weights.json`).

## Learning-loop wiring (on main)

- **Pre-game:** `nfl-pregame-packets.yml` runs `sim.sunday_slate_engine` on every game-day packet run for the games that have not kicked off. That includes Sun 9:30 / 2:30 / 6:30 ET, so the 2:30 run comes after inactives for the late games. It fetches NWS weather, writes `runs/blueprint_slate_2026_wkNN/` (a timestamped copy per run) and stores the theses.
- **Post-game:** `nfl-pbp-log.yml` runs `sim.grade_theses` for the newest thesis week after each play-by-play refresh. It grades only the newest pre-kickoff thesis per game, and grading is idempotent. Mechanisms that need FTN charting wait until nflverse posts it, and the grader retries them on later runs.
- **Feedback:** the reasoner reads live grades from `mechanism_grades.jsonl`, counting only those graded before each new `as_of`. An edge type gets weight once its record beats the control.
