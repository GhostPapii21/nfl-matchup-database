# Receiver layers 1-3 — walk-forward build and re-grade (research only)

Rico t1237u (three layers), t1239u (Sharp ablation), t1240u (NGS ablation), t1241u (NGS weekly cache). Branch
`research/receiver-layers-20261205`, branched from the PR #215 branch (`research/receiver-breakdown-20261205` @ a7425bf1)
to reuse its 2023-25 route/coverage history table and dated Sharp snapshot file. Nothing here changes live betting logic,
model weights, flags, `projection_ready`, protocol files, REQUIRED_BOOKS, workflows, secrets or `pregame/*.py`.

* `PREREGISTRATION.md` — every rule, threshold and adjustment size, committed (d7983ea4, Dec 5 2026 7:11 PM ET) **before**
  the grading commit. Reconciled with Blitz's signal audit in `/workspace/rcv-layer/upgrades/` (single pre-registration).
* `features.py` — walk-forward loaders (games, pbp pace, snaps keyed by gsis id via `roster_weekly_2026` pfr_id->gsis_id,
  2023-25 coverage splits, 2025 participation opponent mix, dated Sharp snapshots, NGS weekly rows, pull-timed game lines).
* `run.py` — builds all three layers and grades them on the 817 Week 6-12 rows (`python -m analysis.receiver_layers.run`, ~13 s).
* `ngs_pull.py` — weekly NGS receiving pull/cache (`data/ngs_snapshots/`, dated, pull time in ET, manifest + sha256) and the
  walk-forward loader `load_walk_forward(season, game_week, cutoff_et)` (weeks 1..game_week-1, never week 0).
* `results/grades.csv`, `results/layer_rows.csv` (every input, factor, flag and projection per row), `results/meta.json`.

Inputs: box backtest `/workspace/nfl-sim/backtest/props_wk6_12_2026/` (tiered_rows.csv = the 817 graded rows with the frozen
tiered median; nflverse cache pulled 2026-12-05 5:02 AM ET) plus repo files listed in `features.py`. No paid calls.

## Walk-forward rule (all layers)
A row in week W uses only 2026 REG games with week < W (dates before the game), completed 2023-25 seasons, Sharp snapshots
whose page "Updated" date is before the game date, NGS weekly rows with 1 <= week < W, and spread/total pulled before kickoff.
Missing = unknown (row keeps the unadjusted projection and is reported as not covered), never zero.

## Results (817 rows; MAE diff = this projection minus the comparison on the same rows, paired bootstrap 95% CI;
higher-alt = projection >= line+10, hit = actual >= line+10, Wilson 95% CI; ROI per unit at fixed +140/+160/+180)

| label                                                    |   n |   mae |   med_ae |   line_mae_same_rows |   mae_diff_vs_ref |   mae_diff_ci_lo |   mae_diff_ci_hi |   hi_alt_n |   hi_alt_hits |   hi_alt_rate |   hi_alt_ci_lo |   hi_alt_ci_hi |   base_rate_same_rows |   roi_hi_alt_+140 |   roi_hi_alt_+160 |   roi_hi_alt_+180 |
|:---------------------------------------------------------|----:|------:|---------:|---------------------:|------------------:|-----------------:|-----------------:|-----------:|--------------:|--------------:|---------------:|---------------:|----------------------:|------------------:|------------------:|------------------:|
| FanDuel line (all)                                       | 817 | 21.62 |    16.5  |                21.62 |            nan    |           nan    |           nan    |          0 |             0 |         nan   |          nan   |          nan   |                  35.1 |             nan   |             nan   |             nan   |
| Tiered (frozen) (all)                                    | 817 | 23.41 |    17.94 |                21.62 |              1.79 |             1.03 |             2.61 |        184 |            70 |          38   |           31.3 |           45.2 |                  35.1 |              -8.7 |              -1.1 |               6.5 |
| L1 rows covered (noSharp): tiered                        | 632 | 24.32 |    18.5  |                22.4  |              1.92 |             1    |             2.82 |        155 |            59 |          38.1 |           30.8 |           45.9 |                  35   |              -8.6 |              -1   |               6.6 |
| L1 noSharp (2025 opp mix)                                | 632 | 24.31 |    18.62 |                22.4  |             -0.01 |            -0.07 |             0.04 |        153 |            58 |          37.9 |           30.6 |           45.8 |                  35   |              -9   |              -1.4 |               6.1 |
| Sharp ablation W9-12: tiered                             | 322 | 22.72 |    16.62 |                21.82 |              0.89 |            -0.26 |             2.04 |         75 |            32 |          42.7 |           32.1 |           53.9 |                  34.2 |               2.4 |              10.9 |              19.5 |
| Sharp ablation W9-12: L1 without Sharp                   | 322 | 22.68 |    16.38 |                21.82 |             -0.04 |            -0.12 |             0.04 |         73 |            31 |          42.5 |           31.8 |           53.9 |                  34.2 |               1.9 |              10.4 |              18.9 |
| Sharp ablation W9-12: L1 with Sharp                      | 322 | 22.59 |    16.13 |                21.82 |             -0.08 |            -0.21 |             0.04 |         75 |            32 |          42.7 |           32.1 |           53.9 |                  34.2 |               2.4 |              10.9 |              19.5 |
| Sharp ablation W8-12: tiered                             | 421 | 23.51 |    17.27 |                22.49 |              1.03 |            -0.03 |             2.09 |         93 |            39 |          41.9 |           32.4 |           52.1 |                  34.7 |               0.6 |               9   |              17.4 |
| Sharp ablation W8-12: L1 without Sharp                   | 421 | 23.49 |    17.02 |                22.49 |             -0.02 |            -0.09 |             0.05 |         91 |            38 |          41.8 |           32.2 |           52   |                  34.7 |               0.2 |               8.6 |              16.9 |
| Sharp ablation W8-12: L1 with Sharp                      | 421 | 23.4  |    16.51 |                22.49 |             -0.09 |            -0.19 |             0.01 |         92 |            39 |          42.4 |           32.8 |           52.6 |                  34.7 |               1.7 |              10.2 |              18.7 |
| EXPLORATORY depth proxy rows: tiered                     | 734 | 24.28 |    18.56 |                22.39 |              1.9  |             1.07 |             2.75 |        173 |            66 |          38.2 |           31.2 |           45.6 |                  35.3 |              -8.4 |              -0.8 |               6.8 |
| EXPLORATORY tiered x depth-proxy fit                     | 734 | 24.27 |    18.68 |                22.39 |             -0.02 |            -0.14 |             0.1  |        175 |            68 |          38.9 |           31.9 |           46.2 |                  35.3 |              -6.7 |               1   |               8.8 |
| EXPLORATORY L1 noSharp + depth proxy                     | 591 | 24.99 |    19.25 |                23.01 |             -0.01 |            -0.15 |             0.13 |        154 |            59 |          38.3 |           31   |           46.2 |                  35.4 |              -8.1 |              -0.4 |               7.3 |
| NGS ablation: tiered (rows with NGS)                     | 569 | 26.22 |    19.89 |                24.22 |              2    |             0.95 |             3.02 |        153 |            57 |          37.3 |           30   |           45.1 |                  35   |             -10.6 |              -3.1 |               4.3 |
| NGS ablation: tiered + NGS separation                    | 569 | 26.24 |    19.99 |                24.22 |              0.02 |            -0.03 |             0.06 |        157 |            58 |          36.9 |           29.8 |           44.7 |                  35   |             -11.3 |              -3.9 |               3.4 |
| NGS ablation: L1 noSharp without NGS                     | 489 | 26.44 |    20.48 |                24.25 |             -0.01 |            -0.08 |             0.06 |        142 |            52 |          36.6 |           29.1 |           44.8 |                  34.8 |             -12.1 |              -4.8 |               2.5 |
| NGS ablation: L1 noSharp with NGS                        | 489 | 26.49 |    20.67 |                24.25 |              0.05 |            -0.02 |             0.12 |        146 |            53 |          36.3 |           28.9 |           44.4 |                  34.8 |             -12.9 |              -5.6 |               1.6 |
| L2 [strict FanDuel lines w/ pull time]: tiered           | 666 | 23.25 |    17.48 |                21.51 |              1.74 |             0.85 |             2.64 |        148 |            57 |          38.5 |           31.1 |           46.5 |                  35   |              -7.6 |               0.1 |               7.8 |
| L2 supp [strict FanDuel lines w/ pull time]              | 666 | 23.71 |    18.45 |                21.51 |              0.46 |             0.14 |             0.78 |        181 |            72 |          39.8 |           32.9 |           47.1 |                  35   |              -4.5 |               3.4 |              11.4 |
| L2 vol [strict FanDuel lines w/ pull time]               | 666 | 23.09 |    18.84 |                21.51 |             -0.16 |            -0.96 |             0.62 |        204 |            68 |          33.3 |           27.2 |           40.1 |                  35   |             -20   |             -13.3 |              -6.7 |
| L2 [SENSITIVITY nflverse closing (no pull time)]: tiered | 817 | 23.41 |    17.94 |                21.62 |              1.79 |             1.04 |             2.58 |        184 |            70 |          38   |           31.3 |           45.2 |                  35.1 |              -8.7 |              -1.1 |               6.5 |
| L2 supp [SENSITIVITY nflverse closing (no pull time)]    | 817 | 23.77 |    18.1  |                21.62 |              0.36 |             0.08 |             0.65 |        215 |            85 |          39.5 |           33.2 |           46.2 |                  35.1 |              -5.1 |               2.8 |              10.7 |
| L2 vol [SENSITIVITY nflverse closing (no pull time)]     | 817 | 23.24 |    19.11 |                21.62 |             -0.17 |            -0.85 |             0.52 |        257 |            90 |          35   |           29.4 |           41   |                  35.1 |             -16   |              -8.9 |              -1.9 |
| L3 line blend (all)                                      | 817 | 21.65 |    16.5  |                21.62 |              0.04 |            -0.08 |             0.16 |        169 |            62 |          36.7 |           29.8 |           44.2 |                  35.1 |             -12   |              -4.6 |               2.7 |
| L3 line blend (fired rows)                               | 211 | 21.26 |    17.5  |                21.12 |              0.14 |            -0.33 |             0.63 |        169 |            62 |          36.7 |           29.8 |           44.2 |                  36   |             -12   |              -4.6 |               2.7 |
| L3 SENSITIVITY observed weather (leaky)                  | 817 | 21.62 |    16.5  |                21.62 |              0.01 |            -0.12 |             0.14 |        165 |            63 |          38.2 |           31.1 |           45.8 |                  35.1 |              -8.4 |              -0.7 |               6.9 |
| L3 rows with S1                                          |  66 | 20.42 |    17    |                20.27 |              0.15 |            -0.77 |             1.12 |         66 |            23 |          34.8 |           24.5 |           46.9 |                  34.8 |             -16.4 |              -9.4 |              -2.4 |
| L3 rows with S2                                          |  32 | 18.94 |    16    |                18.5  |              0.44 |            -0.5  |             1.28 |          1 |             0 |           0   |            0   |           79.3 |                  40.6 |            -100   |            -100   |            -100   |
| L3 rows with S3                                          | 104 | 22.92 |    19    |                22.63 |              0.29 |            -0.37 |             0.94 |         99 |            38 |          38.4 |           29.4 |           48.2 |                  37.5 |              -7.9 |              -0.2 |               7.5 |
| L3 rows with S4                                          |  21 | 19.64 |    17.5  |                18.36 |              1.29 |            -0.76 |             3.29 |         19 |             4 |          21.1 |            8.5 |           43.3 |                  19   |             -49.5 |             -45.3 |             -41.1 |
| L3 rows with S5                                          |  14 | 16.86 |    13    |                17.79 |             -0.93 |            -2.5  |             0.79 |          0 |             0 |         nan   |          nan   |          nan   |                  14.3 |             nan   |             nan   |             nan   |

Comparison column: tiered rows vs FanDuel line; L1 vs tiered; L1-with-Sharp vs L1-without-Sharp; NGS variants vs the same
projection without NGS; L2 vs tiered; L3 vs the line. Break-even hit rates: +140 41.7%, +160 38.5%, +180 35.7%.

## Verdict per layer

**Layer 1 (coverage fit).** No edge. Coverage: 632/817 rows (77.4%) have >= 30 charted 2023-25 targets; Sharp-dated opponent
mix exists for 421 rows (W8 99, W9 77, W10 64, W11 79, W12 102); W6-7 unknown (no earlier snapshot). The fitted factor is tiny
(mean 0.999, sd 0.015, range 0.93-1.06) because the shrunk man/zone and shell splits barely differ for most receivers.
L1 vs tiered MAE -0.01 (CI -0.07..+0.04). 2026 play-level coverage and 2026 route trees are not public, so receiver splits
are 2023-25 only; NGS has no by-coverage or by-route separation.

**Exploratory depth/location route-tree proxy (not pre-registered; added after the t1241u route-source search).**
No free 2026 route trees or by-route/by-coverage separation exist (`/workspace/rcv-layer/route_sources/FINDINGS.md`), so a
2026 target-depth proxy was tried, labelled as a proxy: the receiver's prior target mix by air-yards bucket (<0, 0-14, 15+;
nflverse pbp, last <= 6 prior games, >= 10 targets) x the opponent's prior yards/target allowed per bucket. Coverage 734/817
(89.8%). Tiered x proxy: MAE -0.02 (CI -0.14..+0.10), higher-alt 68/175 = 38.9% (CI 31.9-46.2) vs 66/173 = 38.2% without.
On top of L1: -0.01 (CI -0.15..+0.13). No edge; kept as a descriptive column (`depth_*`). Because it was added after the
pre-registered results were seen, it would need a fresh out-of-sample window (Week 13+) before anyone relies on it.

**Sharp ablation (t1239u).** W9-12, 322 rows: L1 with Sharp MAE 22.59 vs without 22.68 (diff -0.08, CI -0.21..+0.04);
higher-alt 32/75 = 42.7% (CI 32.1-53.9) with vs 31/73 = 42.5% (CI 31.8-53.9) without. W8-12, 421 rows: -0.09 (CI
-0.19..+0.01). Direction favors Sharp but the CI includes zero and both lose to the FanDuel line (21.82 on W9-12).
Note: an Oct 27 Sharp snapshot (page "Updated: October 27", markdown copy in
`/workspace/nfl-database/runs/2026-11-02_SEA_CHI_ghost6/src/sharp_cov.md`, page modified Oct 29 3:53 PM ET, before W8 TNF)
predates Week 8, so W8 is legal; reported both W9-12 (as asked) and W8-12. Snapshots used: Oct 27, Nov 3, Nov 10, Nov 17,
Nov 24 (Dec 1 used by no graded game). Nov 24 YPT-allowed-to-position applied only to W12 rows; alignment (slot/outside) YPT
not usable because no receiver slot rate exists without 2026 alignment data.

**NGS ablation (t1240u).** Coverage 569/817 rows (69.6%) have >= 10 prior NGS targets (weekly rows only, week 0 dropped).
Tiered + separation: MAE +0.02 (CI -0.03..+0.06), higher-alt 58/157 = 36.9% vs 57/153 = 37.3% without. L1 + separation:
MAE +0.05 (CI -0.02..+0.12). NGS separation did not improve the projection or the coverage match, so per t1241u it is wired
as **descriptive columns only** (`ngs_sep`, `ngs_cushion`, league refs, air yards, YAC over expected in layer_rows.csv).

**Layer 2 (game script and pace).** Strict pull-timed FanDuel spread/total for 666/817 rows (W6-10 complete; W11 78 rows;
W12 12 rows — the rest unknown). Expected team targets barely move with the spread (fitted spread coefficient -0.07 to -0.23
targets per point by week): mean expected team targets 33.5 for 7+ point dogs vs 32.0 for 7+ point favorites; mean absolute
change vs trailing player targets 0.40 targets, vs tiered yards 3.0 (supplement) and 8.9 (volume model).
L2-supplement is significantly worse than tiered (MAE +0.46, CI +0.14..+0.78); higher-alt 72/181 = 39.8% (CI 32.9-47.1).
L2-volume MAE -0.16 vs tiered (CI -0.96..+0.62), worse median AE, higher-alt 68/204 = 33.3% (below base). No edge.

**Layer 3 (line-anchored blend).** No edge. 211 rows fired (S1 66, S2 32, S3 104, S4 21, S5 14). MAE 21.65 vs line 21.62
(diff +0.04, CI -0.08..+0.16). Higher-alt (net >= +3) 62/169 = 36.7% (CI 29.8-44.2) vs base 36.0% on fired rows; ROI -12.0%
(+140), -4.6% (+160), +2.7% (+180, CI spans break-even). Lower-alt (net <= -3) 7/29 = 24.1%. Weather (S2) can only be judged
on W10-12 games with a pre-kick NWS packet (97 rows known); the observed-weather sensitivity (postgame fact, leaky) is reported
separately and not used. Injury report timestamps are not in the nflverse file (flagged): the final report posts 1-2 days
before kickoff, before most line pulls, so the line has likely already priced S1/S4/S5.

## Deviations from the pre-registration (logged honestly)
1. L2 training: the strict odds cache has no Weeks 1-5 spreads, so a strict-only OLS training set was empty for W6.
   Training now uses past games' nflverse closing spread/total (past games only; legal), with a minimum of 60 training
   team-games; the graded game's own spread is still the pull-timed FanDuel number (or unknown). Found in the first run's
   diagnostics (W6 expected team targets = 0, a code defect), after that run's tables had printed; its L2 numbers were
   discarded. No other rule, threshold or size was changed after seeing results.
2. Week 8 Sharp coverage uses the Oct 27 snapshot (exists on the box; earlier note said none predated W6-8).

## Data map
| Item | Status |
|---|---|
| 2023-25 targeted-route tree + man/zone/one-high/two-high splits | repo (participation 2023-25 + pbp) |
| 2026 route trees, route-level separation, play-level coverage | not public (nflverse stopped participation after 2025; FTN 2026 has no coverage) |
| Sharp team man/zone/MOFC/MOFO | box/repo, dated: Oct 27, Nov 3, Nov 10, Nov 17, Nov 24, Dec 1 |
| Sharp game-level man counts W1-10 | repo `data_packages/sharp_advanced_2026_w1_10` (package generated Nov 24; not used, point-in-time unverified) |
| NGS separation/cushion weekly | free nflverse; cached `data/ngs_snapshots/` |
| Spread/total with pull time | Odds API cache W6-9, repo line_history W10, direct_lines W11-12 (partial) |
| Weather forecast with pull time | repo packets W10-12 (pre-kick only for some games) |
| nflverse release timing | nflverse overwrites release files in place, so first-publish times are not preserved; the cache stores our own pull time, which is the only provable as-of time |
| Paid pulls needed | spreads/totals for missing W11-12 games and opening/closing player lines (Odds API key deactivated) |
| Route sources worker (`/workspace/rcv-layer/route_sources/`) | landed 7:17 PM ET: same 2023-25 history and NGS weekly tables plus a 2026 pbp target-depth/location table; no free 2026 route trees or by-coverage separation. The depth proxy above was rebuilt from the same nflverse pbp |

## Out-of-sample re-grade (Rico t1249u) — `regrade_oos.py`
Same locked rules (PREREGISTRATION.md d7983ea4) and the same frozen layer code (`run.py` was only refactored so the grading
list is callable and the layer-2 week range is a parameter; re-running Weeks 6-12 reproduces `results/` byte for byte).
Only games with a posted score and published stats are graded. FanDuel receiving-yards lines must have been captured before
kickoff: the latest version of `pregame/direct_lines/<game>.json` in git history of `origin/main` with `retrieved_utc` < kickoff;
otherwise the game is reported MISSING (nothing substituted). The frozen tier math is re-implemented from
`run_tiered_backtest.py` and matches 815/817 backtest rows exactly (`--selftest`; the 2 misses are the old name-join of snap counts,
this script joins snaps by gsis id).

Re-run after MNF Week 13 and each week after (cumulative: re-grades every final game in the range; a new dated folder each time):

    git fetch origin && python -m analysis.receiver_layers.regrade_oos --weeks 13 99

Outputs: `oos/<YYYY-MM-DD_HHMM>ET_weeks<lo>-<hi>/` with `SUMMARY.md`, `grades.csv`, `rows.csv`, `games.csv`, `lines_used.csv`,
`dropped_lines.csv`, `meta.json`. nflverse files are re-downloaded each run (free, sha256 in meta.json); the NGS weekly snapshot is
refreshed through `ngs_pull`. Caveats: the Sharp snapshot list in `features.py` ends Dec 1, so Week 14+ games use the newest
legal snapshot and the Sharp column goes stale until a newer snapshot is added; injury-report and weather timing flags from the
pre-registration still apply.

Weekly NGS auto-pull: workflow file `.github/workflows/ngs-receiving-weekly.yml` (Tuesday 13:30 UTC, Wednesday backstop; commits only
`data/ngs_snapshots/`, skips when the release file is unchanged). NOT on this branch: the box's GitHub token has no `workflow`
scope, so GitHub rejected the push; the exact file is `analysis/receiver_layers/ngs-receiving-weekly.yml.proposed` and needs to be
copied to `.github/workflows/` by someone with workflow scope.
