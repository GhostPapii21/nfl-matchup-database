# Round 3: tier-conditioned Equations W and X — results (research only)

**Verdict: no round-3 variant is promoted.** Round-1 `W_vol` (receiving) and `X_script` (rushing) stay the prospective
candidates. All round-3 code is opt-in (`NFL_EQ_W3` / `NFL_EQ_X3`, both off) and is imported by no production module.
`projection_ready=false` throughout.

Pre-registration: [PREREGISTRATION_R3.md](PREREGISTRATION_R3.md), committed (599f62c) before any fit or score.
Full tables (every variant, every comparison, every tier, both blocks): [tables_r3.md](tables_r3.md), rendered from
`results_r3_indep.json` / `results_r3_fit.json` by `render_tables.py`.

## Design (as pre-registered)

| item | value |
|---|---|
| fit block | 2025 wk10-18 (in-sample; parameters fitted here only) |
| evaluation block | 2024 wk10-18, **second-look** (viewed by rounds 1-2), not a pristine holdout |
| prospective | 2026 wk13-16, untouched |
| rows | stored sim_v7 walk-forward rows; rec_yds 1,372 rows / 134 games, rush_yds 499 / 134 (2024) |
| thresholds | **proxy**: point-in-time sim_v7 median + 0.5. No stored pregame market lines exist before 2026 wk8, so no market lines were substituted; fixed thresholds (40/60/80/100) reported separately |
| bootstrap | paired, game-clustered, B=2000, 90% intervals |
| acceptance (Rico, verbatim) | LLc 90% upper bound < 0; OR one threshold significant, the other's upper bound < +0.002, and CRPS upper bound < +0.05 |
| promotion | must pass vs sim_v7 mc AND vs round-1 W_vol / X_script; "tiers add value" additionally vs untiered U |

Tiers are assigned from the last 8 games **before** each week only (no hindsight). Receiver 1A/1B/2/3 and RB 1A/1B/2/3,
with `U` (insufficient history) kept separate, never folded into tier 3.

## Fitted parameters (2025 only; `fit_r3.json`)

| block | parameter | value |
|---|---|---|
| W1 team targets | NB r | 42.1 fixed (moment estimate 46.5, reported only) |
| W1 | b_total / b_spread / b_opp / b_script | .068 / .036 (se .11) / .625 / .224 (se 1.09); corr(spread, script) = -.994, collinear |
| W2 κ by tier | 1A / 1B / 2 / 3 / U | 129 / 91 / 167 / 77 / 52 |
| W2 ω by tier | 1A / 1B / 2 / 3 / U | .07 / .04 / .02 / .05 / .61 |
| W3 efficiency | family, σν, λ | lognormal, 0.3 (**grid edge**), 0 |
| X1/X2 κ by tier | 1A / 1B / 2 / 3 / U | 8.9 / 8.2 / 8.3 / 6.5 / 6.5 |
| X2 script terms | tier δ (1A/1B/2/3/U) | .98 / 2.04 / .84 / -.45 / -1.67 (ridge 1) |
| X3 yardage | s_eps, σ_eta, β_vol | 1.0 (**edge**), .2, .2 (**edge**) |
| double-count check | partial corr (script vs carry share) | .005 |

## 2024 second-look results (paired, 90% CI; negative = first variant better)

### Receiving yards (W)

| comparison | LLc | CRPS | rule |
|---|---|---|---|
| TH vs mc | -.0060 [-.0132, +.0002] | -.36 [-.54, -.19] | fail (LLc upper bound ≥ 0; LL0/LL20 neither significant) |
| TH vs W_vol | +.0022 [-.0016, +.0057] | -.02 [-.11, +.07] | fail |
| T vs W_vol | +.0031 [-.0005, +.0068] | +.05 | fail (LL0 significantly **worse**) |
| TH vs U (tiers add value?) | -.0005 [-.0023, +.0012] | -.03 | fail |
| TH vs TH_nojoint (joint allocation) | -.0014 [-.0026, -.0003] | -.02 | **PASS**: the joint draw helps |
| TH vs TH_noomega / noshock / noadot | +.0010 / +.0007 / +.0008 | +.02 each | each component slightly **hurts** |
| TH vs TH_wholeplay | +.0018 [+.0006, +.0031] | +.04 | whole-play resampling is better than the W3 law |

### Rushing yards (X)

| comparison | LLc | CRPS | rule |
|---|---|---|---|
| U / T / TH vs mc | -.024 / -.026 / -.020, all upper bounds < 0 | -.52 / -.54 / -.43 | **PASS** vs mc |
| T vs X_script | -.0049 [-.0116, +.0021] | +.04 [-.16, +.24] | fail (LL20 significant, LL0 upper bound +.0072 > +.002) |
| TH vs X_script | +.0006 | +.16 | fail |
| TH vs T | +.0054 [+.0006, +.0105] | +.12 | tier script terms overfit |
| TH vs TH_r1law (X3 mixture vs round-1 law) | +.0046 [+.0003, +.0090] | +.19 [+.05, +.33] | the two-component mixture is **worse** |

Calibration slope at line+20: receiving TH .80 vs W_vol .88; rushing U/T .93 vs X_script .76. Tiered rushing is
better calibrated in the tail but does not clear the acceptance rule against X_script.

The 2025 fit block shows W passing, but that is in-sample and not evidence.

## Checks and leakage

* Joint target allocation never exceeds team targets; independent Betas exceeded them by up to 39 targets (the failure the joint draw removes).
* Carries reconcile exactly to team runs; receptions never exceed targets; zero/negative gains retained (~1% receiving, ~2.5% rushing).
* Future-data corruption audit (`leakage_audit_r3.json`): **PASS** at 2024 wk11/15 and 2025 wk12/17 (36k-98k future plays corrupted each); tier features, week state and a full simulation are bit-identical. Control: corrupting the past changes tiers, so the audit can detect leakage.
* Tests: `engines/equations/tests/test_equations_r3.py`, 24 passed.

## Component classification

| component | status |
|---|---|
| Receiver/RB tier assignment (point-in-time) | Implemented, Tested, Executed |
| W1 NB team targets r=42.1 | Implemented, Executed, Rejected (no gain over W_vol) |
| W2 tier κ/ω, joint allocation | Implemented, Executed; joint draw **Passed** its component ablation; ω **Rejected** |
| W3 efficiency shock / aDOT dispersion / law | Implemented, Executed, Rejected (each hurts; whole-play better) |
| X1 τ², X2 tier carry allocation | Implemented, Executed; passes vs mc but **Rejected** vs X_script |
| X2 tier script terms (TH) | Rejected (overfit; TH worse than T) |
| X3 two-component mixture | Implemented, Executed, Rejected (worse than round-1 law) |
| Future-data corruption tests | Executed, Passed |
| Prospective freeze | none: nothing passed; round-1 freeze untouched |

## Gaps that limit this round

1. No market lines for 2024/2025, so all line metrics are on proxy thresholds.
2. Three grid parameters landed on edges (σν, s_eps, β_vol); a wider grid is a pre-registration change, not a re-run.
3. Spread and script are collinear (r = -.994), so their separate coefficients are not identifiable.
4. 2024 is a second look; only 2026 wk13-16 is prospective.

## Next candidates (not run; each would need its own pre-registration)

Keep the joint allocation (the one component that passed) on top of round-1 W_vol, and test the untiered/tiered RB
carry model (T) against X_script on the 2026 prospective block rather than on 2024 again.
