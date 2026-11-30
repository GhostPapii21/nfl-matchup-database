# Spatial engine: executed results (2026-11-30)

Every table below was produced by the command above it, run locally in a cloud container (no GitHub Actions).
Research only: `projection_ready` is false everywhere. Week 12 Sunday games (2026-11-29) were discussed during
development and are **case studies, not an independent holdout**.

## Milestone status

| # | Milestone | Status |
|---|---|---|
| 1 | Locate canonical SIM V7 entrypoint | EXECUTED AND VERIFIED: `python -m engines.sim_v7.cli` on branch `claude/sim-v7-three-method-engine-20261128` (`tools/sim_v7.py` never existed) |
| 2 | Status of the three sim_v7 methods | EXECUTED AND VERIFIED: `mc` and `gr` pass output-based evidence on all 10 frozen games; `bias` is a monotone recalibration of `mc` draws, so it is DERIVED_FROM_MC, not a third method |
| 3 | Execute/review `tools/spatial_opportunity.py` (5,000-game test) | EXECUTED AND VERIFIED: self-test runs and passes (0.3 s). Defects fixed (per-zone role shocks, no shared QB effect) |
| 4 | Execute/review `tools/spatial_ceiling.py` | EXECUTED AND VERIFIED: fixed `>=` threshold (pushes counted as overs), added P05/SD |
| 5 | Connect spatial modules to real data | EXECUTED AND VERIFIED: `engines/spatial` on nflverse 2024–26 |
| 6 | Recover NGS route / target information | PARTIALLY IMPLEMENTED: target location recovered for every target (pbp); NGS route charts verified to be images with no numeric route data; route participation BLOCKED (no free 2026 source) |
| 7 | Opponent-adjusted defensive spatial profiles | EXECUTED AND VERIFIED (fitted); predictive gain not significant |
| 8 | Fit QB directional + completion parameters | EXECUTED AND VERIFIED |
| 9 | Fit player allocation parameters | EXECUTED AND VERIFIED (role concentration a=55.4; snap-role exponent tested and rejected) |
| 10 | Fit randomness parameters | EXECUTED AND VERIFIED (phi=317 league; per-QB phi rejected; QB-game sigma=0.175) |
| 11 | Rushing and goal-line models | PARTIALLY IMPLEMENTED: carries/yards/TD by whole-play resampling, validated; no drive engine, so TDs are not possession-constrained |
| 12 | Full offensive personnel census | EXECUTED AND VERIFIED on the 10-game slate (444 rows, every rostered skill player has a reason code) |
| 13 | Scenario-dependent ceiling distributions | EXECUTED AND VERIFIED (3 disjoint margin scripts + unconditional, neutral / opportunity-only / matchup with CRN) |
| 14 | Three-method ensemble | PARTIALLY IMPLEMENTED: three independent methods now execute (mc, gr, sp); stacking weights NOT fitted (no mc/gr walk-forward outputs on the same games yet) |
| 15 | Missing data via public sources | EXECUTED AND VERIFIED for nflverse/FTN/NGS; PFF, coverage assignment, true pressure BLOCKED (licensed) |
| 16 | Historical validation without Actions | EXECUTED AND VERIFIED: 266 games walk-forward |
| 17 | Execution checker proves analysis ran | EXECUTED AND VERIFIED: `pipeline/execution_evidence.py` + Phase 14 hook |
| 18 | Production readiness | NOT MET (by design): no merge, `projection_ready` stays false; see blockers |

## Tests

```
$ python3 -m pytest -q engines/spatial/tests
17 passed in 14.4s          # includes 100,000-trial synthetic invariant suite
$ python3 -m pytest -q pipeline/tests
215 passed in 2.5s          # incl. 4 new execution-evidence tests
$ python3 tools/spatial_opportunity.py
PASS: census, shrinkage, conservation, simulated target and catch means (5000 synthetic games)
$ (cd tools && python3 spatial_ceiling.py)
PASS: empirical quantile and threshold checks
```
Covered: probability normalisation, target and carry conservation, receptions ≤ targets, TD ≤ receptions, inactive players never
targeted, OTHER bucket only holds active-unmodeled mass, neutral identity (no double counting), deterministic seeds, CRN variance
reduction, zero-opportunity game, extreme logits (±60), TD/explosive/yardage consistency, game-script volume direction, disjoint
scripts, shared-QB correlation, Dirichlet-multinomial and role-concentration estimators recover known truth, margin mirroring.
Not covered (not modeled): overtime, weather.

## Parameter fitting (chronological; train 2025, test 2026 weeks 1–11)

`python -m engines.spatial.calibrate` → `engines/spatial/params_spatial.json` (194 s)

* Eq A direction: best λ=0 per game, κ=400, league prior, prior-season weight 0.5. Test log loss 2.2860 vs league-only 2.2924 vs proposed
  κ=20 2.2931 vs raw 2.3090. Gain over league 0.0064 nats/target (90% CI 0.0044–0.0083).
* Eq B defensive tilt: β=0.7, 800-day decay, m=40. Test gain 0.00035 nats/target (90% CI −0.0006 to +0.0013): **not significant**.
* Eq D completion (out of sample, 10,547 targets): Brier zone-only 0.20242 → full 0.20176; QB term adds nothing.
* Eq E: league φ=317; DM beats multinomial by 17.1 log-lik on test; per-QB φ worse than league φ by 1.0.
* Eq F: out-of-sample game completion dispersion ratio 1.198 → σ_game=0.175.
* Role concentration (player-game Dirichlet) a=55.4 from 2,158 player-games (2025 wk 8–14).

## Walk-forward validation and ablations

```
python -m engines.spatial.validate run --weeks 2025:10-18 2026:4-12 --n 4000 --out runs/spatial_wf/rows.parquet
python -m engines.spatial.validate report --rows runs/spatial_wf/rows.parquet --out runs/spatial_wf/report.json
```
266 games, 5,719 receiver player-games, 4,000 trials per game per variant, all inputs as of the week's first kickoff.
Same active set and volume model in every variant (paired).

| variant | targets CRPS | targets MAE | rec CRPS | rec yds CRPS | rec yds MAE | rec yds 80% cov |
|---|---|---|---|---|---|---|
| V0 baseline, no zones | 1.0397 | 1.470 | 0.7805 | 10.116 | 14.09 | 0.853 |
| V1 zones, neutral | 1.0361 | 1.464 | 0.7787 | 10.115 | 14.09 | 0.857 |
| V2 + defensive tilt | 1.0358 | 1.467 | 0.7786 | 10.111 | 14.09 | 0.858 |
| **V3 + defensive completion** | **1.0358** | 1.467 | **0.7777** | **10.096** | **14.06** | 0.857 |
| V4 + snap-share role (η=0.5) | 1.0363 | 1.459 | 0.7787 | 10.121 | 14.09 | 0.852 |
| V3 without correlation shocks | 1.0420 | 1.468 | 0.7804 | 10.119 | 14.09 | 0.840 |

Paired game-bootstrap CRPS difference vs V0 (negative = better), 90% CI:
targets V1 −0.0036 [−0.0051, −0.0022], V3 −0.0040 [−0.0055, −0.0024] (significant, small);
rec yds V3 −0.020 [−0.046, +0.006] (not significant); V4 rec yds +0.005 [−0.044, +0.057] (rejected).
Removing the correlation shocks worsens targets CRPS (+0.006 vs V3) and interval coverage, so the overdispersion terms are kept.

Threshold calibration (V3, all receivers): P(rec yds > 49.5) predicted 0.137 / observed 0.140; > 69.5: 0.075 / 0.074; > 89.5: 0.040 / 0.039.
By projected mean: 75+ yard projections averaged 89.7 vs 85.7 actual (slightly high), 50–75: 60.1 vs 60.1. The spatial method does
**not** reproduce the usage board's "stars over-shrunk" bias.

Rushing (V3, 2,056 player-games), before and after fixing the carry-share bug found in the Week 12 forensics
(`python -m engines.spatial.validate run ... --variants V3_plus_def_completion --out runs/spatial_wf/rows_rushfix.parquet`):

| | carries CRPS | carries bias | P(>14.5 carries) pred/obs | rush yds CRPS | rush yds bias | rush yds 80% cov |
|---|---|---|---|---|---|---|
| before | 2.422 | −1.41 | 0.057 / 0.146 | 11.65 | −5.43 | 0.781 |
| **after** | **1.888** | **+0.05** | **0.132 / 0.146** | **10.14** | **+0.66** | **0.800** |

Cause: (1) carries of injured/departed backs stayed in the OTHER bucket instead of flowing to active backs; (2) a back's share was
measured only over games in which he had a carry, inflating fringe backs. **The same OTHER-bucket behaviour exists in sim_v7 `mc`**
(`engines/sim_v7/opportunity.py::allocate_means` only rescales shares *down*; any shortfall goes to `_other`), which is a concrete,
testable candidate for the documented "RBs projected ~14 yards low" bias. Not yet changed in sim_v7.

Interval coverage above 0.80 for counts is partly an artifact of integer ties at P10/P90 (a randomized PIT would be cleaner).

## Three-method execution (Week 12 slate, 10 games)

```
python -m engines.spatial.slate --frozen <inactives sim_v7_slate> --late <late sim_v7_slate> --n 100000 --out runs/spatial_slate_2026-11-29
python -m pipeline.execution_evidence --game <game> --sim-dir <frozen dir> --sp-dir runs/spatial_slate_2026-11-29
```
All 10 games: `mc` VERIFIED, `gr` VERIFIED, `bias` DERIVED_FROM_MC, `sp` VERIFIED → `three_distinct_methods: true`.
sp: 100,000 trials × 3 CRN modes per game, 29.7–33.7 s per game; receipts carry input sha256, seed, invariants
(targets and carries conserved, receptions ≤ targets, same volumes across modes, no excluded player modeled, script frequencies).
Heatmaps: `runs/spatial_slate_2026-11-29/heatmaps.html` (defense allowance, QB direction, player zone exposure, matchup delta,
ceiling impact with opportunity vs completion split, opportunity vs conversion). Matchup effects on medians are mostly ±1–3 yards,
which matches the validation: defense terms are real but small.

## Week 12 forensics (official pbp, 9 final games; LV_CLE was in progress at pull time)

`python -m engines.spatial.forensics --sp runs/spatial_slate_2026-11-29 --out runs/spatial_forensics_w12`

Projection columns are frozen sim_v7 `mc` median / new `sp` median. Decomposition is exact on the log scale:
receiving `volume / allocation / conversion` (team targets, target share, yards per target); rushing `volume / allocation`.

| player | team | tgt proj | tgt actual | rec yds proj | actual | carries proj | actual | recv log vol / alloc / conv | rush log vol / alloc |
|---|---|---|---|---|---|---|---|---|---|
| Ja'Marr Chase | CIN | 11/12 | 5 (28% of 18) | 104/107 | 15 | – | – | −0.65 / −0.21 / −1.16 | – |
| Mike Gesicki | CIN | 3/4 | 2 | 23/30 | 11 | – | – | −0.65 / +0.13 / −0.43 | – |
| Chase Brown | CIN | 6/6 | 2 | 30/29 | 3 | 8/11 | 12-27 | −0.65 / −0.46 / −1.34 | +0.40 / −0.08 |
| Trey McBride | ARI | 8/8 | 9 | 58/53 | 67 | – | – | −0.16 / +0.20 / +0.01 | – |
| Josh Johnson (QB) | ARI | – | – | – | – | 2 | 2-2 | – | – |
| Stefon Diggs | WAS | 5/5 | 7 | 35/40 | 66 | – | – | +0.01 / +0.24 / +0.21 | – |
| Jacory Croskey-Merritt | WAS | 1/1 | 4 | 3/2 | 3 | 7/9 | 12-14, 2 TD | +0.01 / +0.92 / −2.16 | +0.06 / +0.40 |
| Rhamondre Stevenson | NE | 2/3 | 5 | 11/14 | 31 | 10/12 | 18-109, 3 TD | −0.26 / +0.89 / −0.03 | +0.34 / +0.24 |
| Omarion Hampton | LAC | 1/1 | 2 | 2/5 | 19 | 13/15 | 22-100 | +0.22 / +0.10 / +0.61 | +0.27 / +0.20 |
| Jaxon Smith-Njigba | SEA | 9/9 | 8 | 88/80 | 138 | – | – | −0.15 / −0.04 / +0.55 | – |
| Carnell Tate | TEN | 4/5 | 9 | 31/43 | 141 | – | – | +0.20 / +0.43 / +0.62 | – |
| Ollie Gordon II | MIA | 2/1 | 7 | 4/2 | 48 | 14/14 | 16-65 | +0.47 / +0.80 / +0.28 | −0.09 / +0.16 |
| Derrick Henry | BAL | 2/1 | 3 | 7/5 | 3 | 14/13 | 20-83 | −0.28 / +0.55 / −1.58 | +0.33 / −0.01 |
| Justice Hill | BAL | 3/3 | 3 | 12/13 | 24 | 4/3 | 8-41 | −0.28 / +0.04 / +0.56 | +0.33 / +0.21 |
| Nico Collins | HOU | 6/6 | 8 | 48/50 | 102 | – | – | +0.31 / −0.07 / +0.35 | – |
| Malik Nabers | NYG | 8/9 | 6 | 67/65 | 77 | – | – | −0.33 / −0.04 / +0.41 | – |
| Malachi Fields | NYG | 4/4 | 8 (36% of 22) | 28/28 | 140 | – | – | −0.33 / +1.00 / +0.72 | – |
| Isaiah Likely | NYG | 6/7 | 2 | 43/43 | 30 | – | – | −0.33 / −0.86 / +0.65 | – |
| Deebo Samuel Sr. | SF | 2/3 | 8 | 11/16 | 87 | 2/– | 5-22 | +0.34 / +0.86 / +0.47 | −0.16 / +1.08 |
| ARI backs: Allgeier / Knight / Hull | ARI | 2/2, 1/1, –/0 | 1, 0, 0 | 8/6, 3/4, –/0 | 13, 0, 0 | 8/9, 4/6, –/4 | 21-83, 8-54, 2-3 | – | Allgeier +0.52 / +0.33 |

**Verified observations** (official pbp / frozen boards):
* CIN threw only 18 targetable passes on 26 dropbacks (53 offensive plays, won 19–9) against ~35 projected: the Chase/Gesicki/Brown miss
  is first a **team-volume** miss (−0.65 log), then conversion (Chase 1 catch on 5 targets, 85 air yards).
* ARI changed QBs in-game (Josh Johnson 16 targets, Kedon Slovis 11); listed starter was Johnson only.
* Lead-back carries were under-projected by both methods for winners or backs whose teammates were out: Allgeier 21 (mc 8),
  Hampton 22 (13), Henry 20 (14), Stevenson 18 (10). Team non-QB carries exceeded projections by +0.27 to +0.52 log in ATL, BAL, LAC, NE, ARI, CIN.
* Pregame-knowable: Allgeier's last-3 carry share was 0.60 with Conner and Benson on reserve (mc used ~0.43); Henry's 2026 share in
  games played was 0.73; Gordon's last-3 share 0.75.
* Malachi Fields: stable 0.14 pregame target share, 0.36 in this game with four 20+ catches (168 air yards). Nothing in pregame usage
  signalled it: allocation + conversion surprise, not an omission.
* Carnell Tate (8 of 10 games played, last-3 share 0.06 vs season 0.21) and Deebo Samuel (6 of 10 games) were returning-workload cases:
  both landed near or above their season shares, which the 60/40 season/last-3 blend in mc discounted.
* Isaiah Likely's last game share was 0.08 (down from 0.25 season); actual 0.09. Model held 0.21: a role decline visible pregame.
* Omitted by sim_v7 but produced: 24 players (`w12_unprojected_producers.csv`), led by Marvin Harrison Jr. (HOU, 63 yds, roster ACT,
  census flag SNAP_RISE; sp P90 60), Devontez Walker (BAL, 57), Andrei Iosivas (CIN, 51; nflverse weekly roster said RES).
  The census projects 19 of the 24; the other 5 were practice-squad elevations (roster DEV), a roster-status error (Iosivas) and a QB.

**Supported hypotheses** (not proven): CIN's low volume was game-state (early lead, low total), not defense; the missing carry share of
injured backs sitting in sim_v7's `_other` bucket explains part of the RB under-projection (the same fix cut the sp rushing bias from
−5.4 to +0.7 yds over 2,056 walk-forward player-games).

**Unknown / not inferable from public data:** why Chase's deep targets were incomplete (no FTN charting yet for Sunday games, no coverage
assignment), whether pressure drove CIN's low volume (CIN was sacked twice; true pressure is not charted), blocker-level causes of the rushing games.

## Data recovery manifest

`engines/spatial/DATA_MANIFEST.json` and `*.provenance.json` beside each file.

| source | status | rows / coverage |
|---|---|---|
| nflverse pbp 2026 (pulled 2026-11-30T02:30Z) | IMPORTED | 30,894 plays, weeks 1–12 (LV_CLE SNF missing) |
| nflverse pbp 2024 / 2025 | already in repo | 17,013 / 16,609 targets |
| FTN charting 2025, 2026 | IMPORTED | 2026: 28,477 plays wk 1–12 (Sunday wk 12 not yet charted) |
| NGS receiving weekly (separation, cushion, xYAC) | IMPORTED | 2016–2026 wk 12 |
| snap counts 2026 | IMPORTED | wk 1–12 (Sunday wk 12 not yet posted) |
| weekly rosters 2026 | IMPORTED | wk 1–12 |
| pbp participation 2026 (routes) | BLOCKED | release 404; no free 2026 route participation |
| SQLite db `ngs_route_charts` / `ngs_carry_charts` | VERIFIED 189 / 184 | images only; `route_run_percentages` null in all 189 |
| Sharp advanced box scores | VERIFIED | 150 games, 300 team-games, 1,224 quarter rows, 43 metrics (weeks 1–10) |
| PFF grades, coverage assignments, true pressure | BLOCKED | licensed; not fabricated |

## Remaining genuine blockers

1. Route participation / routes run for 2026: no free source (nflverse participation not published for 2026). Snap share is the proxy.
2. Coverage assignments, pressure source, OL grades: licensed (PFF / NGS event stream).
3. Stacking weights across mc / gr / sp need mc and gr walk-forward outputs on the same historical games (only aggregate calibration
   rows exist for sim_v7).
4. Possession-consistent TDs in sp need a drive engine (or using sim_v7 `mc` team TDs as the constraint).

## Recommended next engineering actions

1. Port the carry/target redistribution fix to sim_v7 `allocate_means` (shares of excluded players redistributed to the active set,
   zone/role-aware) and re-run sim_v7's own walk-forward; this is the highest-value change found.
2. Run mc and gr through `engines.spatial.validate`'s game list to fit stacking weights (CRPS-optimal linear pool) and measure disagreement.
3. Two-stage completion with FTN catchability (QB effect on catchable, receiver effect on catch|catchable) for 2025–26.
4. Joint mixed-effects multinomial for direction (QB × defense in one fit) to replace the two-stage residual.
5. Constrain sp TDs to sim_v7 team TD draws (shared margin/points), making sp possession-consistent.
