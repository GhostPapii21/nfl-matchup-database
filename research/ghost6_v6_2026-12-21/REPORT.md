# GHOST6 V6: game script, positional intelligence, learning memory, weeks 1-18 A/B/C/D, breakouts, Render

Run 2026-12-21 (cloud session, PR 358). Every number below comes from exact SIM V7 core replays (n=2000 per game) built
only from games that finished before kickoff, official inactives, and the active-roster rule, scored against final
nflverse play-by-play. Nothing here was fitted on the block it is scored on unless stated. Statuses use the mission's
words; there is no single completion percentage.

| Item | Status |
|---|---|
| Weeks 1-18 A/B/C/D backtest + ablations | TESTING complete. B adopted as champion on integrity (ties A on accuracy). C and D NOT VALIDATED |
| Active-roster rule (replay) | IMPLEMENTED, VALIDATED (0 integrity refusals in 683 games, was 2) |
| Game-script intelligence | RESEARCH ONLY: measured, not improved. Gaps listed below |
| Positional intelligence | Audited. Most positional sources are REPORT ONLY, not in the numbers |
| Learning memory audit | 1 recall gap fixed (IMPLEMENTED, tested), recall test clock bug fixed (main CI was red) |
| Breakouts | TESTING complete: 31-33/60 on 2026 wk9-14 for every config; no config beats another |
| Render | OPERATIONALLY VERIFIED for the daily learning job and prop capture (read-only check). Gaps listed |

## 1. Replays and the roster fix

`python -m engines.sim_v7.bias_repair replay --seasons 2024:4-18 2025:1-18 2026:1-14 --out <dir> --procs 3`, one
directory per configuration (env vars below). 704 games each: 683 OK, 21 refused `QB_IDENTITY_UNRESOLVED`.

The integrity gate found 2 games (2025 wk2 SEA@PIT, wk3 DEN@LAC) where a player's targets exceeded his team's. Cause:
a player who had changed teams was still in the old team's history window and was simulated for it. Before the fix this
also put departed QBs under centre in week 1 (2025 SEA with Geno Smith). Fix in `bias_repair.replay_week`: a player is
excluded from a team unless he is ACTIVE on that team's official gameday roster (nflverse weekly roster), and the
integrity receipt refuses any game that still simulates a non-active player. The 21 refusals are new-team starting QBs
with no history for the new team (e.g. 2025 wk1 PIT, SEA, NYG). That is a coverage gap, not a wrong forecast. The next
fix is to carry a QB's own history from his previous team.

## 2. Weeks 1-18 A/B/C/D

| Config | What it is | Replay dir |
|---|---|---|
| A | frozen baseline: old TD allocation (`SIMV7_TD_CAPACITY=0`) + production legacy Bias (v7.0 map, weight 0.2) | runs/bias_repair_tdoff |
| B | engine 7.3.2 repairs (TD capacity, QB fallback, thin priors, roster rule), Bias at validated weight 0 | runs/bias_repair |
| C | B + shared game environment shock (`SIMV7_ENV_RHO`), rho picked on 2024-25 only | runs/abcd_rho035, runs/abcd_rho070 |
| D | C (rho 0.35) + target fill reserve (`SIMV7_TARGET_FILL=1`) | runs/abcd_D |

Paired CRPS difference, second minus first (negative = second better), game-clustered bootstrap 95% interval, all
player and team markets pooled ("ALL"), plus markets whose own interval excludes zero:

| Block (games) | B vs A | C vs B | D vs B | D vs A |
|---|---|---|---|---|
| 2024 wk4-8 (75) | -0.0047 [-0.014, +0.005] | +0.0002 n.s. | +0.0085 n.s. | +0.0038 n.s. |
| 2024 wk9-18 (146) | +0.0012 n.s. | **+0.0090 [+0.0001, +0.018] worse** | +0.0134 n.s. | +0.0145 n.s. |
| 2025 wk1-8 (111) | +0.0024 n.s. | +0.0086 n.s. | **+0.0423 [+0.004, +0.083] worse** | **+0.0447 worse** |
| 2025 wk9-18 (151) | +0.0051 n.s. | -0.0033 n.s. | -0.0067 n.s. | -0.0016 n.s. |
| 2026 wk1-8 (116) | -0.0035 n.s. | +0.0080 n.s. | +0.0177 n.s. | +0.0142 n.s. |
| 2026 wk9-14 (49) | +0.0009 n.s. | +0.0094 n.s. | -0.0086 n.s. | -0.0077 n.s. |
| 2026 holdout wk1-14 (165) | -0.0022 [-0.009, +0.005] | **+0.0084 [+0.0001, +0.017] worse** | +0.0097 n.s. | +0.0075 n.s. |
| All weeks (648) | +0.0008 [-0.003, +0.005] | **+0.0049 [+0.0008, +0.009] worse** | +0.0121 [-0.002, +0.027] | +0.0129 [-0.002, +0.028] |

Rho choice (2024-25 wk4-18 only, 445 games): rho 0.35 +0.0025, rho 0.70 +0.0031 vs B; neither helps, 0.35 kept as the
smaller harm. Weeks 1-3 of 2024 are not in the replay (no prior-season window was built for them).

Ablations (all weeks, 648 games):

| Feature | Effect | Verdict |
|---|---|---|
| Engine repairs alone (A raw vs B) | -0.0007 [-0.0035, +0.0019]; pass_att, rec_yds better | Keep: same accuracy, and A fails integrity in 683/683 games |
| Legacy Bias on old engine | -0.0016 [-0.0042, +0.0009]; QB passing better, receivers worse | NOT VALIDATED (trade-off, not a gain) |
| Legacy Bias on B | -0.0006 [-0.0031, +0.0019]; same trade-off | NOT VALIDATED |
| Env shock rho 0.35 | +0.0049 [+0.0008, +0.0090] | REJECTED (significantly worse) |
| Env shock rho 0.70 | +0.0037 [-0.0005, +0.0079] | REJECTED |
| Target fill on C | +0.0072 [-0.0060, +0.0213] | REJECTED (no gain; worse in 2025 wk1-8) |

Conclusion: B is the champion. It forecasts as well as A and is the only one that passes the opportunity integrity gate.
C and D are not improvements and are not merged into production defaults (both stay behind env flags, default off).
The legacy Bias map keeps doing what it did before: QB passing a bit better, receivers a bit worse, no net gain.
Re-run: `python research/ghost6_v6_2026-12-21/abcd.py --A runs/bias_repair_tdoff --B runs/bias_repair --C runs/abcd_rho035
runs/abcd_rho070 --D runs/abcd_D --out research/ghost6_v6_2026-12-21/abcd` (~9 min). Per-market tables:
`abcd/deltas_<block>.csv`, summary `abcd/abcd.json`.

## 3. Game script

`gamescript.py`, 683 games, each config. Scripts from `engine.classify` on halftime and final favourite margin.

| | favourite controls | competitive | underdog chases | residual |
|---|---|---|---|---|
| Real frequency | 32.4% | 27.4% | 13.8% | 26.5% |
| Sim frequency (B) | 33.4% | 19.0% | 10.9% | 36.8% |
| Brier, sim (B) | 0.207 | 0.205 | 0.120 | 0.201 |
| Brier, base rate | 0.219 | 0.199 | 0.119 | 0.195 |

- The sim only beats the base rate on "favourite controls". It calls too few close games and too few comebacks, and
  dumps the difference into "residual".
- Ranges are too wide: 80% intervals for half/final margin and total cover 89-91% of games.
- Home/away points correlation: sim +0.014, real -0.021 over these games. The env shock (C) moves this only to +0.017,
  because it rides on the efficiency term, which is small (half the league log yards-per-play SD), so it barely
  moves scoring while adding noise to player yardage. That is why it does not help.
- Workload does respond to script: knowing the real script improves team pass attempt MAE 6.52 -> 6.33 and rush MAE
  6.01 -> 5.57. That is the size of the prize if the script forecast itself improves.
- A, B, C, D are within 0.001 of each other on every script measure.

Status: RESEARCH ONLY. Next work: a margin/volatility model that produces more one-score and comeback games, tested on
2024-25 and checked on 2026.

## 4. Positional intelligence (what actually moves the numbers)

Audited by code path in `engines/sim_v7` (engine, data, opportunity, shared_intelligence, lesson_draw, gr_workload).

- Moves the numbers: defensive profiles (coverage allocation, scramble, completion, yards per completion, attempts,
  opponent points factor; pressure rate in the GR method), opportunity priors, recent-five shares, shared-intelligence
  yard multipliers, the lesson-draw RB shift, GR workload.
- Report only (shown in packets, no effect on any draw): NGS route matchups, QB disruption targets, FTN blitz target
  profiles, the matchup-intelligence report, advanced sources, historical market priors, receiver breakdown, weather
  (no weather term in the engine), sacks (not modelled in MC).
- The engine sends ~4.4 targets a game to unmodelled players vs ~2 in real games, and QB passing yards run +9 to +29 per
  QB-game in every season block. Both are open.

## 5. Learning memory audit

`learning_audit.py` -> `learning_audit.json`.

- Repo native ledger: 54 lessons (51 quarantined, 3 active). Render's durable ledger (branch data/learning-state, last
  saved 12:03Z) has 105 lessons and 9,352 grades; the repo copy is not the live one.
- Quarantined lessons cannot move a draw: `lesson_draw` only applies lessons that the recall receipt marks applied.
- Gap fixed: `week15_saturday_research_20261219.json` used the reconciled schema but was missing from
  `ghost6.intake.RECONCILED_INTAKES`, so recall never saw it. Now 43 notes across 5 reconciled intakes ingest.
- `week14_2026.json` uses the reconciled schema but has no forecast_status/weight, so it is not ingestible. Left as is
  (it is provisional, 9 notes quarantined). `week14_intraday_candidates` is not ingested by design.
- `analytics/week_intel` recall test was a time bomb (queried as of a fixed time while known_by = recorded_at). This is
  what kept ghost6-tests red on main. Fixed to query as of now + 1 minute.

## 6. Breakouts

`breakouts.py`. Universe = every WR/TE/RB with a touch (players the engine did not model count as misses), top 10 per
week, PR 334 breakout definition.

| Config | 2026 wk9-14 hits | 2025 wk9-18 hits | AUC 2026 / 2025 |
|---|---|---|---|
| A | 32/60 | 33/100 | 0.861 / 0.835 |
| B | 31/60 | 32/100 | 0.860 / 0.835 |
| C | 33/60 | 33/100 | 0.859 / 0.835 |
| D | 31/60 | 32/100 | 0.859 / 0.834 |

The 2-hit spread is noise at this size. Of 93 breakouts in 2026 wk9-14, 61-62 were missed by the top 10 (by config), and 42-44
of those were volume misses (the player got 25%+ more touches than the sim expected). Only 3 breakouts came from players
the engine did not model. Getting to the 37/60 goal needs the volume forecast, not the yardage tail.

## 7. Render (read-only check via Render API, 12:50Z)

- `nfl-autonomous-learning-research` (daily 12:00Z, main): 12-21 run succeeded. Restart persistence PASS (restored
  103 lessons / 45 games from the 12-20 save), learning state pushed to data/learning-state at 12:03Z, no GHOST6 health
  or marker failures. It runs main at 839c44e0, so this PR's fixes are not live there until merged.
  Market refresh: FanDuel, Pinnacle OK; DraftKings and Caesars return HTTP 403. `2026_15_NE_KC` status MISSING_SIM
  (projection_ready false).
- `nfl-postinactive-prop-capture` (every 15 min, branch claude/project-thread-fmmlrr, not main): running, NOT_DUE at
  12:46Z.
- 21 other cron jobs from late November are still defined; not checked here.
- Nothing on Render was changed.

## 8. Week 14/15 diagnostics

- Week 15: 15/15 completed games have final stats, pbp, gamebooks, breakdowns, role cards and memory readback. No
  frozen native forecasts exist for week 15 (official 100k gates refused), so projections cannot be graded. DET@MIN
  was not in the grading packets as of 12:40Z. Film PENDING (no YouTube/Gemini key in this environment).
- Week 14 diagnostic block (10 games outside LOCK): TD capacity scored better (-0.0100); too few games to conclude.

## Open items

1. New-team QB history (21 refused games).
2. QB passing yards high, unmodelled targets too high.
3. Script model: too few close and comeback games, intervals too wide.
4. Breakout volume misses.
5. Render: DraftKings/Caesars 403; MNF sim missing; prop capture runs from a feature branch.
