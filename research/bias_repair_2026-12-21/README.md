# GHOST6 V6, P0: SIM V7 Bias engine repair and acceptance (2026-12-21)

**Bottom line.** The live Bias method (a joint whole-row reweight anchored on each starting QB's passing-yard PIT)
was refit against the exact current engine and tested chronologically. On the pre-registered validation block the
best setting is *no reweight at all*, so the repaired Bias equals raw MC and its status is **NOT VALIDATED**.
The threshold-probability (market) component is **BLOCKED WITH EVIDENCE**: verified pregame lines exist for 2026
weeks 3-9 only, which is the validation block, not the test block. The replay found and fixed three engine defects
that produced impossible or non-finite simulated games. Engine is now `sim_v7.3.2-joint-td-capacity`.

Research only. No production flag, release gate or calibration artifact used by the protected route was changed:
`engines/sim_v7/calibration_v7.json` is untouched and the protected route still refuses Bias.

## 1. What was wrong with the old calibration

| Check | Finding |
|---|---|
| Engine binding | Bundled map is for `sim_v7.0.0`; live engine was `sim_v7.3.1-rush-fill-reserve` |
| Mechanism tested | Old fit remapped each market's marginal; production runs a joint QB pass-yards whole-row reweight, never scored |
| Lines | Old Brier used a historical-median *proxy* line, not a price |
| History cutoff | `earlier_games` admitted any game that had *kicked off* before the forecast (a 1 pm game for a 4:25 pm forecast); replay now requires kickoff + 4.5 h |
| Inactives | Old backtest simulated inactive players and only skipped them at scoring; replay removes official gameday inactives (nflverse weekly roster status != ACT) before simulating |

## 2. Engine defects found by the new integrity gate (fixed)

`bias_repair.opportunity_integrity` checks every joint draw: rec<=tgt, cmp<=att, rectd<=rec, passtd<=cmp,
rushtd<=car, non-negative whole counts, finite values, combined yards finite, player targets <= team targets,
skill carries <= team designed rushes, quarters sum to points, no empty or ragged arrays, no inactive player simulated.

| Defect | Evidence | Fix |
|---|---|---|
| TD before catch | 2026 wk9: 15/15 games refused; 1-10% of draws credited a receiving TD to a player with 0 receptions in the same draw (also passtd>cmp, rushtd>car). Old allocation: 175/175 games 2026 wk3-14 refused | `engine._capacity_alloc`: TDs allocated only up to that draw's catches/carries; pass TDs with no catch anywhere become rush TDs, so team TDs and points are unchanged (`TD_CAPACITY`, env `SIMV7_TD_CAPACITY=0` turns it off) |
| Inactive starter becomes "QB" | 2026_09_ARI_SEA (Darnold INA) and 2026_09_BUF_MIN: fallback `idxmax` picked TE Eric Saubert / RB Aaron Jones as QB and modelled them twice | `data.team_context` fallback restricted to quarterbacks; raises `QB_IDENTITY_UNRESOLVED` (4 of 624 games) rather than guess |
| NaN yards | 2024_13_LV_KC etc.: LB Divine Deablo's single fake-punt catch made a position prior with cr=1.0 and NaN variance; 291-799 of 2000 draws NaN | `data.league_params`: position priors need >=50 targets / >=30 catches, else league-wide prior |

TD fix scored against the unconstrained allocation on identical games (`td_capacity_vs_unconstrained/`):
CRPS all markets -0.0034 (validation), -0.0024 (test), -0.0100 (wk14 diagnostic), no market significantly worse,
team points identical. **Accepted** (removes impossible draws, numerically neutral to slightly better).

## 3. Replay design (fixed before any repaired outcome was scored)

`python -m engines.sim_v7.bias_repair replay --seasons 2024:4-18 2025:4-18 2026:3-14 --out runs/bias_repair --procs 3` (~4 min, n=2000 joint draws per game, seeds in `replay_manifest.csv`).

| Block | Weeks | Games scored |
|---|---|---:|
| Fit | 2024 wk4-18, 2025 wk4-18 | 445 |
| Validation (choose K and weight) | 2026 wk3-8 | 89 |
| Untouched test | 2026 wk9-13 | 40 |
| Diagnostic only (already used in model work) | 2026 wk14 | 10 |

**Re-run 12-21 ~14:00Z after the active-roster rule** (a modelled player must be ACTIVE on that team's official gameday
roster; before, players who had changed teams stayed in their old team's history window, e.g. 2025 wk1 SEA was simulated
with Geno Smith): 704 games replayed (2024 wk4-18, 2025 wk1-18, 2026 wk1-14), 683 OK, 0 integrity refusals, 21 refused
QB_IDENTITY_UNRESOLVED (new-team starting QB with no history for his new team; coverage gap, not a wrong forecast). All
numbers in calibration_v732.json and the csv files are from this re-run; verdicts unchanged (validation picks weight 0;
legacy map on test pass_yds -0.35 [-0.60,-0.10], ALL -0.0056 n.s.; late-season map K=400 w=1.0 pass_yds -1.69 but
rec_yds +0.115 sig worse). Earlier pass (below) for history: 624 games replayed: 620 OK, 4 refused (QB unresolved). 36
frozen LOCK games are excluded from every block, which is why the test block is 40 games (39 after the re-run). Every map for week W uses only PITs from games that finished before week W began.

## 4. Bias acceptance (test block, 2026 wk9-13, CRPS deltas vs raw MC, game-clustered 95% CI)

| Variant | pass_yds | pass_att | rec_yds | team_points | all markets | Status |
|---|---|---|---|---|---|---|
| Repaired, pre-registered (validation chose weight 0) | 0 | 0 | 0 | 0 | 0 | NOT VALIDATED (identity) |
| Legacy map as non-protected runs use it today (v7.0 map, weight 0.20) | -0.35 [-0.60,-0.10] | -0.03 [-0.06,-0.01] | +0.013 [-0.007,+0.033] | -0.003 | -0.0065 [-0.017,+0.003] | not certifiable (wrong engine) |
| Late-season challenger (weeks>=9 PITs, K=100 w=0.75 chosen on 2025 wk9-18) | -1.70 [-3.35,-0.003] | -0.20 [-0.32,-0.08] | **+0.105 [+0.011,+0.199]** | **+0.035 [+0.003,+0.069]** | -0.018 [-0.083,+0.044] | NOT VALIDATED |
| Target-fill engine challenger (unmodelled target bucket kept at 6%) | | | | | +0.009 val / +0.015 test | REJECTED (`target_fill_challenger/`) |

Late-season disclosure: that hypothesis was formed after seeing anchor PIT means that included the test block. The
pattern is also in both fit seasons (PIT mean 0.40-0.43 in weeks 9-18 vs 0.46-0.49 earlier).

Raw MC on the test block (`summary.csv`, `by_position.csv`, `by_environment.csv`, `reliability.json`):

| Market | n | CRPS | MAE | mean error | 80% coverage |
|---|---:|---:|---:|---:|---:|
| pass_yds | 74 | 51.4 | 72.4 | **+31.2** | 0.78 |
| pass_att | 74 | 5.87 | 7.79 | +4.96 | 0.73 |
| rec_yds | 567 | 13.4 | 19.2 | -2.0 | 0.86 |
| rush_yds | 310 | 10.2 | 14.0 | +3.9 | 0.84 |
| receptions | 567 | 0.94 | 1.30 | +0.03 | 0.93 |
| team_points | 80 | 5.30 | 7.48 | -0.26 | 0.93 |

**Why a Bias reweight cannot fix this.** QB passing yards run high in every block (mean +9 to +29 yds per QB-game,
2024-2026) while the named receivers run slightly low. The engine sends ~4.4 targets per game to unmodelled
receivers versus ~2 in reality. Reweighting whole rows toward low passing-yard rows also lowers the receivers, who are
already low, which is exactly the rec_yds and team-points damage above. The fix belongs in the engine's passing
efficiency and volume, not in a post-hoc map. The first engine-side attempt (target fill) did not pass.

## 5. Threshold-probability component (verified lines only)

Canonical Ghost6 archive, `verified_capture_before_start` main lines, consensus of each book's latest pre-start
line: 2,342 player-lines in 89 validation games; raw MC Brier 0.2782, legacy 0.2787, repaired 0.2785. Test block:
1 game (34 lines). No historical prices were invented and no current lines were substituted. Recovery path for the
test block: `lines_hist.py` (PR 334 branch) rebuilds FanDuel lines from git history of `pregame/direct_lines` for
2026 wk11-14 (13-16 games/week, 0.15-3.5 h pre-kickoff), not yet joined here.

## 6. BAL@PIT regression (2026_15, final 13-13)

`python -m engines.sim_v7.cli smoke --game 2026_15_BAL_PIT`: the smoke check always reported
`deterministic: false` because `input_hash` includes the wall-clock as_of; pinned it, now `true` (1,683 records).
100k native run (`runs/sim_v7_bal_pit_100k_v732/`, as-of 2026-12-20T17:00Z, 74 s): MC and GR 100,000 accepted per
cell, Bias `REFUSED_INELIGIBLE_CALIBRATION_ARTIFACT` (correct). MC total median 38 vs close 39.5 vs actual 26;
Rudolph pass yds median 226 (actual 209), Brissett 200 (actual 181). This is a regression replay on the current
board, not a frozen pregame forecast.

## 7. Tests

- `engines/sim_v7/tests/test_bias_repair.py`: 18 new tests (integrity rules, capacity allocation, exact CRPS,
  monotone maps, finished-games cutoff, distribution gate, real-game replay of the inactive-QB case).
- `engines/sim_v7/tests`: 252 passed. One older fixture lacked `mc_raw.n`, which the repair branch's stricter paired
  check now requires; fixture updated.
- `ghost6/tests tests`: 5 failed + 2 collection errors, the **identical set** with and without this change (missing
  `graphql`, learning-state fixtures).

## 8. Reproduce

```sh
pip install -r requirements-test.txt pyarrow
python -m engines.sim_v7.bias_repair replay --seasons 2024:4-18 2025:4-18 2026:3-14 --out runs/bias_repair --procs 3
python -m engines.sim_v7.bias_repair evaluate --dir runs/bias_repair --out research/bias_repair_2026-12-21
SIMV7_TARGET_FILL=1 python -m engines.sim_v7.bias_repair replay ... --out runs/bias_repair_tfill
python -m engines.sim_v7.bias_repair compare --champion runs/bias_repair --challenger runs/bias_repair_tfill --out .../target_fill_challenger
```
