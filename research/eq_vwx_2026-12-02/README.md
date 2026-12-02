# Equations V / W / X, QDRE-N+DOOE blend freeze, method archive, Sunday dashboard (refs NFL-75)

Research only. Every new equation is opt-in (`NFL_EQ_V/W/X=1`), and everything defaults to off. There is no change to
production weights, frozen data, the rejected pressure/blitz/coverage tilts (still off), `pregame/*.py`, or this week's
production run. `projection_ready` stays false. Builds on #188 (spatial/route/coverage/QDRE unchanged) and #189 (league
heavy per-carry tail + game shift, no player breakaway add-ons). Full tables are in `SUMMARY.md`; raw output is in `results_*.json`.

Blocks: fit = 2025 wk10-18 · exploratory = 2026 wk4-12 (already seen; never decisive) · **independent = 2024 wk10-18**
(a new sim_v7 walk-forward, `inputs/bt24.parquet`, scored once after the 7:16 AM ET freeze) · prospective = 2026 wk13-16.
Lines: no stored book lines exist for 2024/2025, so the proxy line = point-in-time engine median + 0.5 (**PROXY**). Real
stored lines (2026 wk10-12 main lines, wk8-9 FanDuel alt ladders) are used as a separate check.

## Line-relative results first (independent 2024; Δ vs sim_v7 mc, 90% paired game-bootstrap CI)

**W, receiving yards (WR/TE/RB, 1,372 rows / 134 games, PROXY line)**

| | log loss line+0 | line+10 | line+20 | line+30 | CRPS |
|---|---|---|---|---|---|
| mc (absolute) | 0.6841 | 0.6298 | 0.5242 | 0.4089 | 15.703 |
| **W_vol** (frozen primary) | −0.0091 [−0.0179, −0.0006] | −0.0065 [−0.0151, +0.0019] | −0.0073 [−0.0143, −0.0004] | −0.0062 [−0.0121, −0.0001] | −0.346 [−0.544, −0.153] |
| W_vol_noenv | −0.0115 [−0.0196, −0.0035] | −0.0075 [−0.0152, −0.0000] | −0.0071 [−0.0136, −0.0008] | −0.0051 [−0.0109, +0.0004] | −0.371 [−0.542, −0.201] |
| W_mixF (ordinary/explosive mixture) | −0.0011 (ns) | −0.0009 (ns) | −0.0013 (ns) | −0.0048 [−0.0092, −0.0005] | −0.071 [−0.157, +0.012] |
| W_wholeplay (whole-play resample) | +0.0012 (ns) | −0.0008 (ns) | −0.0016 (ns) | −0.0027 (ns) | −0.031 (ns) |
| gr | +0.0390 (worse) | +0.0360 (worse) | +0.0474 (worse) | +0.0502 (worse) | +0.625 (worse) |

Receptions: W_vol CRPS −0.032 [−0.048, −0.017]; line+1 −0.0117 [−0.0219, −0.0018]; line+2 −0.0103 [−0.0189, −0.0025];
line+0 −0.0085 [−0.0179, +0.0011] (ns). Line+20 calibration slope: mc 0.76 → W_vol 0.88. Share of actuals above P90/P95:
mc 0.112/0.053 → W_vol 0.098/0.046.

**Verdict W:** W_vol **beats the baseline on the independent block** under the frozen rule (line+0 and line+20 CIs below 0,
CRPS better). The gain comes from the volume/target-share law: projected targets from team pass volume shrunk to the
total/spread, last-8 target share, and catch rate. The environment terms (total/spread/defence-vs-position) add nothing
(noenv ≈ same). **The ordinary/explosive mixture is a null**, as #189 expected: deep-target rate, aDOT, archetype and
explosive history do not beat whole-play resampling or the engine. Explosives are drawn only through the indicator, so
nothing is double counted (tested).
Real-line check (2026 wk10-12, 268 main lines, Brier at line+0): book no-vig 0.2502, mc 0.2566, W_vol 0.2512, W_vol_noenv 0.2481.
Alt ladders (2,912 rungs): book breakeven 0.1605, mc 0.1707, W_vol 0.1634 (Δ log loss −0.0163 [−0.0264, −0.0068]).
The engine's gap to the book roughly halves, but the book is still at least as good.

**X, rushing yards (RB, 499 rows / 134 games, PROXY line)**

| | log loss line+0 | line+10 | line+20 | line+30 | CRPS |
|---|---|---|---|---|---|
| mc (absolute) | 0.6967 | 0.6282 | 0.5528 | 0.4553 | 17.225 |
| X_script (pooled lead slope) | −0.0359 [−0.0575, −0.0141] | −0.0210 [−0.0415, +0.0008] | −0.0055 [−0.0258, +0.0152] | +0.0014 (ns) | −0.584 [−1.067, −0.122] |
| X_script_hier (frozen primary) | −0.0344 [−0.0562, −0.0126] | −0.0216 (ns) | −0.0058 [−0.0262, +0.0147] | −0.0005 (ns) | −0.578 [−1.067, −0.110] |
| X_tail (#189 tail on engine carries) | +0.0036 (ns) | +0.0042 (ns) | +0.0050 (ns) | +0.0039 (ns) | +0.054 (ns) |

Carries: X_script CRPS −0.218 [−0.304, −0.130]; line+0 −0.0696 and line+3 −0.0514 (both significant).

**Verdict X:** better at the line and in CRPS, but it **fails the frozen rule** because line+20 is not significant. It does not
beat the baseline in the tails. The 2026 exploratory block is weaker (CRPS −0.224, ns), and on real 2026 alt ladders X is
not better (X_tail significantly worse, +0.0106 [+0.0024, +0.0183]). The hierarchical team lead slopes ≈ pooled.
Script effect in the sim: 12.0 carries when the team leads ≥75% of the game vs 9.5 when it leads ≤25%.

**V, returning-player workload (142 returns, independent)**: the evidence-conditioned ratio beats the point baseline on every
usage (snap CRPS 0.1657 → 0.1125, −0.0531 [−0.0640, −0.0424]; carry/target/3rd-down/goal-line likewise). Much of that is
structural, because a distribution always beats a point on CRPS. The injury-report evidence cells add **nothing over the
pooled return-ratio distribution** (snap V−B1 −0.0012 [−0.0034, +0.0012]). Medical availability, kept separate, does help:
log loss 0.3459 → 0.3379 (−0.0080 [−0.0109, −0.0052]); Questionable only −0.0137 [−0.0190, −0.0081]. Routes: UNAVAILABLE
(no participation data; fail closed).

## #160 audit (verified)
The NFL-43 possession engine (`core/possession_engine_v0/empirical.py`, StateKey = posteam, down, distance bucket, yard-line
bucket) has no score or clock in play selection, so the claim is correct. sim_v7 `mc` conditions team pass/rush *volume* on the
simulated **final** margin only (league slopes, engine.py:194-197). Player shares are margin-independent and per-carry yards
are iid. `gr` resamples drives by score bucket. X conditions on the simulation's own lead share across 8 segments, remaining
time and expected possessions (pace × total). It never reads the realized final margin (tested). No #160 file was edited.

## QDRE-N + DOOE 50/50 blend freeze
`engines/prospective/blend_qdre_dooe.py` and `research/prospective_blend/` (`PREREGISTRATION.md`, `2026_wk13/manifest.json`).
frozen_utc 2026-12-02T11:46:40Z = **6:46 AM ET Dec 2**, git head a38fc3e3. blend_qdre_dooe.py sha256 e47b91a8…,
qdre.py f103d33f…, dooe_dbout.pkl 01bb1044…, qdre_tables.pkl eb870a14… (hashes enforced by a test). Covers all 14 Week 13
games; none excluded. Rule: over the pooled Weeks 13-16, DOOE is kept over the blend only if the 90% CI of (DOOE − blend)
log loss is entirely above 0. No retuning.

## Archive
`python -m engines.equations.archive week --season S --week W --feeds <feed dirs, first listed wins>` writes
`research/method_archive/<S>_wk<W>/method_quantiles.parquet` (p05…p95, mean, sd, thresholds JSON for mc, gr, bias, sp, dooe).
It also writes a manifest with file hashes, gaps (fail closed) and a check against the board's `dashboard/engine_feed/*.json` `built_from`.
* 2026 wk13: 904,670 bytes, 54,716 rows, 10 games, sha256 4323d5b6…. No engine output for BUF_NE, DAL_SEA, PHI_ARI or SF_NYG.
  KC_LA mc/gr come from the regenerated current-code feed. The KC_LA sp/dooe files the board used
  (`runs/board_feed_2026-12-03_v2/`) are **not in the repo**, so sp/dooe come from the older committed `runs/board_feed_2026-12-03`.
* Walk-forward mc/gr q101 for 2024-2026: `research/method_archive/walkforward/simv7_mc_gr_q101.parquet` (2.5 MB, 59,286 rows).

## Sunday dashboard
`engines/spatial/slate_dashboard.py` reuses the #188 heatmap bundle and template. Each game page carries a provenance file
labelling VERIFIED_CHARTING (0 items: none exists), HISTORICAL_CHARTING (prior-season charted targets),
INFERRED_ENCOUNTER (with the unknown share) and UNAVAILABLE. Output: `dashboard/` (pages gzip'd; `gunzip -k *.gz` to view;
`index.html`, `slate_index.json`). 9 of 12 Sunday games BUILT. SF_NYG, PHI_ARI and BUF_NE are UNAVAILABLE (no committed
engine feed: QB configs blocked and owned by other work).

## Reproduce
```
PYTHONPATH=. python research/eq_vwx_2026-12-02/simv7_bt24.py      # regenerates inputs/bt24 (copy runs/eq_vwx/bt24.parquet there)
PYTHONPATH=. python research/eq_vwx_2026-12-02/run_wx.py fit
for b in fit explore indep; do PYTHONPATH=. python research/eq_vwx_2026-12-02/run_wx.py build --block $b; PYTHONPATH=. python research/eq_vwx_2026-12-02/run_wx.py score --block $b; done
PYTHONPATH=. python research/eq_vwx_2026-12-02/run_v.py
PYTHONPATH=. python research/eq_vwx_2026-12-02/summarize.py
PYTHONPATH=. python -m engines.sim_v7.cli run --game 2026_13_KC_LA --n 100000 --out runs/eq_vwx/kc_la_v2/sim_v7 --cutoff 2026-12-03
PYTHONPATH=. python research/eq_vwx_2026-12-02/prospective_wx.py freeze --week 13 --feeds research/eq_vwx_2026-12-02/feeds/kc_la_v2_2026-12-02 runs/board_feed_2026-12-06
PYTHONPATH=. python -m engines.equations.archive week --season 2026 --week 13 --feeds research/eq_vwx_2026-12-02/feeds/kc_la_v2_2026-12-02 runs/board_feed_2026-12-03 runs/board_feed_2026-12-06 --out research/method_archive/2026_wk13
PYTHONPATH=. python -m engines.spatial.slate_dashboard --profiles runs/eq_vwx/profiles_2026-12-06 --cases runs/eq_vwx/case --season 2026 --week 13 --day sunday --out research/eq_vwx_2026-12-02/dashboard
python -m pytest -q engines/equations/tests engines/spatial/tests engines/dooe/tests engines/sim_v7/tests pipeline/tests dashboard/tests
```
Sources and sha256: `SOURCES.json`. Test logs: `test_logs/`. Results: 13/13 new tests pass; the suites give 449 passed, 1 skipped.
`evaluation/tests/test_readiness.py::test_evidence_boundary_derived_live_from_repo` fails (19 ≠ 14). It fails identically on
clean origin/main a38fc3e3, so it predates this work and belongs to other work. Not edited.

## Limitations
* W_vol does not hand vacated targets to teammates when a player is out. Proxy lines on the independent block.
* V prospective scoring is blocked until a Week 13+ injury pull is committed.
* Weather is a flag only. No Odds API, paid agents, Codex or PFF content were used.
