# SIM V7 DOOE: Dynamic Offensive Opportunity Engine, results and review

Branch `claude/project-thread-piaprc`, built on the spatial engine (`claude/project-thread-yesu0i` @ 9c1d919, draft PR #179).
`projection_ready = false` everywhere. Nothing frozen was rewritten. Everything ran locally, with no GitHub Actions.

Status labels: **EXECUTED AND VERIFIED**, **IMPLEMENTED BUT NOT EXECUTED**, **PARTIALLY IMPLEMENTED**, **BLOCKED**, **FAILED**.

## 0. Bottom line

1. **ChatGPT's 12-team diagnostic reproduces exactly**: MAE 7.8417, RMSE 9.0016, bias -0.0917, pooled conversion 80.38%, and oracle 0.87×dropbacks MAE 3.0975. However, its projection column is `0.96 × median(MC QB pass_att)`, not the engine's team targets.
   - The exact MC team-target mean has MAE 8.18 on those 12 teams and 7.64 on all 20 offenses (bias +2.33).
   - Over all 20 offenses the pooled conversion is 0.819, not 0.80.
   - A pregame league constant (0.845) beats 0.87 as an oracle (MAE 2.49 vs 2.64).
   - The "−5 non-QB carries" is mostly an allocation artifact: MC's team skill-designed volume was unbiased (+0.13). It looks short only because absent backs' carries sat in `_other`. GR genuinely drops absent players' carries (−4.55).
2. **DOOE simulates the team volume from a play-by-play clock** rather than drawing it from a NegBin. On the untouched 2026 evaluation block (129 games, 258 team-games), V4 is never significantly worse than the best non-mechanistic baseline (V1, opponent-adjusted log-linear) on any team metric. It is significantly better on:
   - possessions: CRPS −0.067
   - third-down attempts: −0.080
   - third-down conversions: −0.040
   - scrambles: −0.045

   Against the spatial engine's original NegBin volume (SP_V0), V4 is significantly better on:
   - team targets: CRPS −0.232
   - lead-RB rushing yards: −0.578
   - QB rushing yards: −0.263
   - TE receiving yards: −0.112
   - player targets: −0.008
3. **Week 12 (development case study, not a holdout)**: on the common player set, DOOE has the lowest player-target MAE (V3 1.646, V4 1.663 vs SP 1.702, MC 1.775, GR 1.758) and the lowest carries MAE (V4 2.44 vs SP 2.78, MC 3.00, GR 3.22). However, team targets were over-projected by +3.5 per team. Week 12 was an unusually low-pass slate. The same models show only +0.2 bias over the 2026 evaluation block.
4. **Oracle decomposition (Week 12)**: knowing actual dropbacks and designed rushes (O2) cuts team-target MAE from 7.05 to 2.90. Knowing total plays alone (O1) only gets to 5.63. Player-opportunity knowledge (O4) is the big lever for player yards: rec-yds MAE falls from 12.3 to 8.2 and rush-yds from 11.5 to 5.2. Team volume (O3) barely helps: 12.3 to 12.0 and 11.5 to 9.4. **Most of the remaining player-yard error is allocation and conversion, not team volume.**
5. Several pieces were built and tested but showed no detectable gain: the latent correlation (MVN vs independent), coach vs team effects, the defensive suppression terms, and coach tempo. Section 4 has the CIs. One real bug was found and fixed on the development block only: the team-tempo centring (Jensen) bug, which added about 1.5 plays per team-game.

## 1. Data and provenance (no fabricated inputs)

| input | source | use |
|---|---|---|
| nflverse pbp 2024, 2025, 2026 wks 1–12 | `engines/dooe/data.py:PBP` (sha256 in every slate receipt) | all fitting, strictly before each cutoff |
| FTN charting 2025, 2026 | `data/historical/nflverse/charting/` | Eq J test only |
| ESPN public summary JSON, 10 W12 games | `data/historical/espn/` + `PROVENANCE.json` (pulled 2026-11-30T04:48Z) | **postgame only**: LV_CLE finals (missing from nflverse) + parity check |
| frozen sim_v7 slate (MC/GR/BIAS) | `/mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate` | reproduced bit-for-bit, read-only |
| frozen spatial slate (SP) | `runs/spatial_slate_2026-11-29` | reproduced to ~1e-6, read-only |

There are no pressure rates, blocker losses or coverage assignments anywhere in DOOE. The "disruption" latent is a residual team-game effect on sack/scramble rates, estimated by method of moments net of sampling noise. ESPN parity on 9 games: counts within ±2, possessions within 1, TOP within 50 s.

## 2. Equation-by-equation verdict

| Eq | what | status | evidence / verdict |
|---|---|---|---|
| A | clock + possessions from the simulated clock; NB benchmark | **EXECUTED AND VERIFIED** | Possessions are an output of the clock (whole-play elapsed pools by outcome kind × 4 clock regimes, coach tempo, pace latent, halftime, OT). The count benchmark (`runs/dooe_wf_bench/benchmarks.json`) shows possessions are strongly **under-dispersed** (training var/mean 0.19–0.21). NB therefore collapses to Poisson, and both lose to a discretised normal (Δlog-score −0.23, CI [−0.32, −0.14] on eval) and to a binomial (best). DOOE possessions CRPS 0.922 vs V1 0.988 on eval (significant). |
| B | state transitions | **EXECUTED AND VERIFIED** | Downs, distance, TD truncation, safeties, turnovers on downs, return TDs, punts by 10-yd bucket, FG make curve, PAT/2pt. Invariants are tested in `engines/dooe/tests` and checked in every slate run. |
| C | third-down benchmark | **EXECUTED AND VERIFIED** | Play-level: logistic + ridge team effects vs league distance buckets. Brier 0.2135 vs 0.2139 on dev (no gain), and **worse** on eval (+0.0048, CI [+0.002, +0.007]). So team third-down effects should stay heavily shrunk. Team-game level: DOOE third_conv CRPS 1.196 vs V1 1.236 (significant). |
| D | play selection, coach vs team | **EXECUTED AND VERIFIED** | Ridge multinomial with offense/4th-down/defense groups. Coach-vs-team ablation (`V4_team_effects`) differences are all within ±0.02 CRPS. A few are significant but tiny, so there is **no evidence that the coach level matters** beyond the team level. |
| E | dropback outcome multinomial | **EXECUTED AND VERIFIED** | target / untargeted / sack / scramble with QB, offense and defense groups. Sacks are unbiased on eval (−0.12). Scrambles CRPS 0.80 vs SP_V0 0.83. The MC engine's scramble rate is ≈0.2/team, which is broken (Week 12 bias −1.79). |
| F | defensive suppression, hierarchical shrinkage | **EXECUTED AND VERIFIED** | Defense groups in play selection and dropback outcomes, plus run-defense ridge factors. The `V4_no_defense` ablation is within noise on both blocks. It is retained for structure, but there is **no demonstrated predictive gain**. |
| G | shared latent effects (MVN), no double-counted QB shock | **EXECUTED AND VERIFIED** | 5 latents: pace, pass, rush_eff, accuracy, disruption. The accuracy sd is replaced by the spatial out-of-sample sigma (0.175), so the spatial QB-game shock is counted once (tested). Corr vs indep vs none: ablation differences within ±0.02 CRPS. The correlation structure is **not shown to help**. |
| H | personnel redistribution; MC backup overfeeding; GR absent players | **PARTIALLY IMPLEMENTED** | DOOE: vacated carry/target shares enter play selection, and the active-only receiver/rusher sets come from the spatial census. On eval, `V4_no_personnel` is significantly worse for carries (−0.009), rushing yards (−0.065) and lead-RB rush yds (−0.111). The empirical test (`rb_redistribution.json`) shows the proportional rule overfeeds the lead active back by ≈6 pp, and ≈13% of a vacancy goes to players with no prior share. That adjustment is **not yet in the engine**. The **GR absent-player fix in the frozen sim_v7 engine was not made** (it changes a frozen method). The bug is quantified: modeled skill carries bias −4.55. |
| I | receiving + rushing opportunity | **EXECUTED AND VERIFIED** | Zone → receiver via the spatial cond P(i\|z), Dirichlet role shocks, rusher Dirichlet. Player targets and carries are graded on both blocks and on Week 12. |
| J | receiving yards; FTN catchability | **EXECUTED AND VERIFIED (test)**, not adopted | The two-stage P(catchable)·P(catch\|catchable) beats single-stage completion out of sample on both blocks (Brier Δ −0.00023 dev, −0.00017 eval, both CIs exclude 0). The gain is about 0.1% of Brier, so it is **statistically detectable and practically negligible**, and it is not wired into the simulator. |
| K | conditional game scripts | **EXECUTED AND VERIFIED** | Every slate record carries unconditional + trailing_8plus / within_7 / leading_8plus cells. Scenario frequencies sum to 1 (evidence checker). OS_script oracle on Week 12 does not help (rec 12.42 vs U 12.31). |
| L | CRPS stacking, three-method ensemble | **BLOCKED** | There are no stored MC/GR/SP samples or quantiles for pre-Week-12 weeks, and stacking weights may not be trained on the evaluation set. Fitting weights on Week 12 itself would be leakage. To unblock: store quantile grids for every method on 2026 weeks 10–11 or later, then fit on those and evaluate on later weeks. |

## 3. Variants

| variant | definition | status |
|---|---|---|
| V0 | spatial engine as frozen (NegBin team volume), `SP_V0` | EXECUTED AND VERIFIED |
| V1 | opponent-adjusted log-linear counts + ridge team-season effects | EXECUTED AND VERIFIED |
| V2 | V1 + coach dropback logit, binomial targets | EXECUTED AND VERIFIED |
| V3 | DOOE dynamic, no personnel, independent latents (`V3_dynamic`) | EXECUTED AND VERIFIED |
| V4 | DOOE full: coach effects, correlated latents, personnel, defense, tempo (`V4_full`) | EXECUTED AND VERIFIED |
| ablations | team effects / no defense / no latent / indep latent / no personnel / no tempo | EXECUTED AND VERIFIED |
| baselines | league climatology, team EWMA + residuals | EXECUTED AND VERIFIED |

## 4. Historical chronological validation (`runs/dooe_wf/`, `blocks.json`)

Every model is refit at each week's first-kickoff cutoff, using only data before the cutoff, and simulated at 2,000 trials per variant per game.
- Development block: 2025 weeks 10–18, 137 games. The tempo bug and every design decision were found and made here.
- Evaluation block: 2026 weeks 4–12, 129 games. It was looked at once, after the code was frozen.

The pre-fix (buggy tempo) dev run is kept only for the record in the project files.

Evaluation block, team CRPS / bias (* = paired game-bootstrap 90% CI excludes zero):

| metric | V4_full | V3 | V1 | league | SP_V0 | V4 − V1 |
|---|---|---|---|---|---|---|
| possessions | 0.922 / −0.10 | 0.926 | 0.988 / −0.33 | 0.972 | – | −0.067* |
| plays | 4.445 / −0.54 | 4.472 | 4.520 / −0.46 | 4.530 | – | −0.076 |
| plays/poss | 0.554 / −0.01 | 0.559 | 0.566 / +0.15 | 0.581 | – | −0.012 |
| dropbacks | 4.790 / +0.41 | 4.807 | 4.761 / +0.02 | 4.802 | – | +0.028 |
| targets | 4.416 / +0.20 | 4.437 | 4.432 / −0.10 | 4.509 | 4.648 / −0.91 | −0.016 (vs SP_V0 −0.232*) |
| sacks | 0.994 / −0.12 | 0.993 | 1.008 | 0.999 | – | −0.015 |
| scrambles | 0.801 / +0.22 | 0.802 | 0.846 | 0.854 | 0.827 | −0.045* |
| designed | 3.730 / −0.90 | 3.764 | 3.792 / −0.45 | 3.800 | 3.777 | −0.062 |
| third_att | 1.417 / +0.26 | 1.422 | 1.498 / −0.24 | 1.456 | – | −0.080* |
| third_conv | 1.196 / +0.01 | 1.200 | 1.236 | 1.211 | – | −0.040* |
| rz_poss | 0.738 / −0.26 | 0.737 | 0.718 / +0.15 | 0.754 | – | +0.019 |
| off_td | 0.743 / −0.25 | 0.745 | 0.723 / +0.08 | 0.770 | – | +0.020 |

Known remaining biases, the same sign in both blocks:
- designed rushes too low: −0.9 to −1.0
- red-zone possessions too low: −0.26
- offensive TDs low on eval: −0.25

These point at run-play selection near the goal line and at drive success. Plays/poss on dev (−0.21) became −0.01 on eval. The dev-block pass excess (+1.4 dropbacks) tracks a league-wide late-2025 run shift that the league climatology shows too (+1.24). A season-phase covariate was checked and rejected, because 2024 went the other way.

Player level, eval, V4 − SP_V0 CRPS:
- significantly better: rush yds −0.204*, lead-RB rush yds −0.578*, QB rush yds −0.263*, QB carries −0.049*, TE rec yds −0.112*, lead-RB receptions −0.017*, targets −0.008*
- no significant loss anywhere

Strata (favorite/underdog, margin band, offense and defense strength, QB change, RB injury, coaching change, weather) are in `runs/dooe_wf/report.json["strata"]` (pooled). Most cells have fewer than 60 team-games, and their CIs include zero, so **no stratum-level predictive claims are made**.

## 5. Week 12 slate (development case study)

`runs/dooe_w12/slate`: 10 games × {V3_dynamic, V4_full} × 100,000 trials. Each game carries unconditional + 3 script cells, a receipt with the frozen-input and output sha256, and invariants.
- Evidence checker (`runs/dooe_w12/evidence/`): MC, GR, SP and DOOE are VERIFIED on all 10 games, with BIAS DERIVED_FROM_MC (never counted as independent).
- Infrastructure: peak RSS 1,525 MB, about 70 s per variant per game, 1,692 s total including 201 s of fitting (on 4 shared CPUs).

Week 12 grading (`w12_team_table.csv`, `w12_player_table.csv`, `w12_summary.json`) covers 20 of 20 offenses, with LV_CLE from ESPN official finals and none ungraded.

| team metric | V4 MAE / bias | other |
|---|---|---|
| possessions | 1.20 / −0.29 | – |
| plays | 5.60 / +0.52 | – |
| targets | 7.05 / +3.52 | MC 7.64 / +2.33, SP 6.99 / +2.54 |
| dropbacks | 7.80 / +3.03 | – |
| designed | 4.40 / −2.03 | MC 4.56 / +0.33, SP 5.38 / −2.92 |
| off_td | 0.60 / −0.05 | – |

Player MAE of the median on the common set:

| market | V4 | V3 | SP | MC | GR |
|---|---|---|---|---|---|
| targets | 1.663 | 1.646 | 1.702 | 1.775 | 1.758 |
| receptions | 1.242 | 1.247 | 1.230 | 1.202 | 1.297 |
| rec_yds | 15.67 | 15.70 | 15.72 | 16.32 | 15.58 |
| carries | 2.436 | 2.509 | 2.782 | 3.000 | 3.223 |
| rush_yds | 14.23 | 14.21 | 14.44 | 14.24 | 15.67 |

That is 10 games with no CIs, so these are **not significance claims**.

Oracles (O1–O5 **are diagnostics, not predictive results**: each conditions on actual game facts by rejection sampling on the 100k trials), as player MAE of the median:

| oracle | rec yds | rush yds |
|---|---|---|
| U | 12.31 | 11.53 |
| O1 plays | 12.03 | 11.44 |
| O2 dropbacks + designed | 11.94 | 9.57 |
| O3 team volume | 11.98 | 9.38 |
| O4 player opportunity | 8.24 | 5.19 |
| O5 conversion | 6.81 | – |

Team targets: U 7.05 → O1 5.63 → O2 2.90.

## 6. Bug found and fixed (development block only)

`engines/dooe/models.py` team tempo was `mean(log(elapsed / league_mean_elapsed))`. By Jensen that is negative for every team, so every team played too fast: plays +1.8 and possessions +0.66 per team-game on dev weeks 10–16.
- It is now centred on the league mean of log elapsed. There is a regression test (`test_fitted_simulation_invariants`).
- The fix was made before any 2026 evaluation week had been simulated. The pre-fix run is archived, not deleted.

## 7. Blockers and open items

- **Eq L stacking: BLOCKED.** It needs per-method quantile storage on weeks before the evaluation set (see the table).
- **GR absent-player attribution in frozen sim_v7: not done.** It would change a frozen method and needs its own run and review. Quantified at −4.55 modeled skill carries.
- **Redistribution refinement**: reserve about 13% of a vacancy for unlisted players and damp the lead-back gain by about 6 pp. This has been measured but not implemented.
- **Designed-rush, red-zone and TD under-projection** in DOOE: the same sign in both blocks, so it is the next calibration target. Any fix must be developed on 2025 data only.
- Walk-forward uses 2,000 trials per game-variant. The Week 12 slate uses 100,000.

## 8. Reproduce

```
pip install -r requirements-test.txt scipy
PYTHONPATH=. python research/dooe_w12/reproduce_frozen.py                    # frozen MC/GR volumes (bit-for-bit)
PYTHONPATH=. python research/dooe_w12/sp_team_volume.py --out runs/dooe_w12/sp_team_volume.json
PYTHONPATH=. python research/dooe_w12/diagnostic.py --out runs/dooe_w12/diagnostic.json
PYTHONPATH=. python -m engines.dooe.walkforward run --weeks 2025:10-18 2026:4-12 --n 2000 --out runs/dooe_wf --procs 4
PYTHONPATH=. python -m engines.dooe.walkforward report --dir runs/dooe_wf
PYTHONPATH=. python research/dooe_wf/blocks.py --dir runs/dooe_wf --out runs/dooe_wf/blocks.json
PYTHONPATH=. python research/dooe_wf/benchmarks.py --out runs/dooe_wf_bench/benchmarks.json
PYTHONPATH=. python research/dooe_wf/ftn_catchability.py --out runs/dooe_wf_bench/ftn_catchability.json
PYTHONPATH=. python research/dooe_wf/rb_redistribution.py --out runs/dooe_wf_bench/rb_redistribution.json
PYTHONPATH=. python -m engines.dooe.slate --out runs/dooe_w12/slate --n 100000        # ~28 min, 1.5 GB
PYTHONPATH=. python -m pipeline.execution_evidence --game 2026_12_NO_CIN --sim-dir <frozen sim_v7> --sp-dir runs/spatial_slate_2026-11-29 --dooe-dir runs/dooe_w12/slate
PYTHONPATH=. python research/dooe_w12/grade.py --slate runs/dooe_w12/slate --trials /tmp/claude-0/dooe_w12_trials --out runs/dooe_w12
python -m pytest -q engines/dooe/tests pipeline/tests engines/spatial/tests engines/sim_v7/tests   # DOOE_SLOW=1 adds the fitted sim
```
