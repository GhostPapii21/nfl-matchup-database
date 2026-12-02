# Equations V / W / X, round 2 (t560u Priorities 1-5), refs NFL-75

Research only. It builds on PR #190 (head fdbfc361) and changes **no round-1 file**: `git diff fdbfc36 -- engines/equations/{__init__,common,eq_v,eq_w,eq_x}.py research/eq_vwx_2026-12-02`
is empty. New code is opt-in (`NFL_EQ_X2` / `NFL_EQ_W2` / `NFL_EQ_V2`, `engines/equations/flags_r2.py`) and off by default.
`projection_ready` stays false. Production weights, `pregame/*.py`, the frozen QDRE-N+DOOE blend (e47b91a8) and the
7:33 AM ET Week 13 W/X freeze are untouched. The rejected pressure/blitz/coverage tilts stay disabled, and weather is not used.
No Odds API, paid PFF, Codex or paid agents.

**Order of work (git history):** `PREREGISTRATION_R2.md` (09d47cd) → W/X settings fitted on 2025 weeks 10-18 only (46ef144)
→ V fitted on 2025 only (f96bd36) → leakage audit → 2024 scored → `CANDIDATES_FROZEN_R2.json`.
2024 weeks 10-18 is labelled **second-look holdout (block previously viewed)**. Round 1 already scored V/W/X on it.
2026 weeks 4-12 was not used. 2026 weeks 13-16 is the clean lockbox.

## Bottom line
**No round-2 stage passed its pre-registered gates on 2024.** Under the pre-registration nothing new is frozen, and no round-2
Week 13 predictions are written. The round-1 prospective plan (W_vol, X_script_hier, the blend) is unchanged.
Round-1 references were reproduced exactly: W_vol vs mc LL0 −0.0091 [−0.0179, −0.0006]; X_script vs mc LL0 −0.0359 [−0.0575, −0.0141].

* **P1 (X tau², roles):** the linear-tau artifact is real (below), but fixing it did not move 2024 scores. P1a vs X_script ΔLLc
  +0.0008 [−0.0011, +0.0028]. Role shares made line+20 worse (P1b vs P1a ΔLL20 +0.0032 [−0.0000, +0.0063]).
* **P2 (X short/explosive mixture):** clearly worse on 2024 (P2a vs P1b ΔLLc +0.0133 [+0.0059, +0.0209], CRPS +0.46).
  Dropping the per-back mean shift and the game shift made the rushing distributions too narrow: the line+20 slope fell from 0.69 to 0.42
  and P10-P90 width from 76.6 to 70.7 yards. On the 2025 fit block it had *helped* line+20 (−0.0092 [−0.0147, −0.0039]), so it
  did not transfer. eta/beta_vol (P2b) added nothing (ΔLLc −0.0007 [−0.0033, +0.0018]).
* **P3 (W spread / opponent volume / nu_game):** P3a passes G-mc (ΔLL20 −0.0088 [−0.0160, −0.0018], ΔLLc −0.0086
  [−0.0156, −0.0018]) and moves the line+20 slope 0.877 → 0.912. Its increment over W_vol is not significant (ΔLL20 −0.0015
  [−0.0035, +0.0004]), and it fails line+0 non-inferiority by a hair (hi90 +0.0025 vs +0.002). P3b chose sigma_nu = 0.1 and lambda = 0 on 2025,
  so the shared shock reduced to a small catch-rate shock, and it added nothing.
* **P4 (W aDOT-linked cr/CV):** worse than P3b at line+0 (+0.0023 [+0.0004, +0.0042]). The low-aDOT tercile CRPS condition held,
  but the high-aDOT tercile CRPS got worse (+0.084 [+0.016, +0.151]).
* **P5 (V hierarchical logit ridge):** misses the rule. Snap CRPS vs round-1 V is −0.0042 [−0.0085, +0.0005] on the return game (not
  below 0), and carry share is not non-inferior (n = 29). It *is* better on the 2nd game back (snap −0.0086 [−0.0142, −0.0029], target
  −0.0017 [−0.0029, −0.0005]), a case round 1 never modelled. That is reported only. Under the rule it is not a pass.

## Part 1 checks
**Linear-tau artifact (2025 weeks 10-18 plays, `diag_tau.json`).** The linear form (b0 -0.252, b1 -0.294, b2 0.794, b3 -0.168) implies
a +14 lead at kickoff changes logit P(run) by **-0.588**. Empirically, in Q1 teams up 10+ run at 0.500 (n = 60) and teams up 4-9 at 0.488
(n = 334), vs 0.453 when within 3 (raw logit difference for 10+: +0.190). So the negative early-lead effect is an extrapolation artifact,
as claimed. tau² (b1 -0.118, b2 0.718, b3 -0.170) cuts it to -0.236 and improves fit log loss per play from
0.65643 to 0.65522. On 2024 the effect on prop scores is nil (P1a vs a frozen-linear control: ΔLLc −0.0003 [−0.0019, +0.0014]).

**Spread sign (W).** Round 1 never constrained it; the fitted b_spread was +0.003. Round 2 (with log opp_rel): b_spread
**+0.0135** (per 7 points, + = favoured), b_total 0.0679, b_opp 0.623 (opponent targets faced per game), NB size 46.5.
After conditioning on the team's own recent target rate, the empirical spread sign on 2025 is slightly positive, not negative.
def_allow_pos is now share-based (funnelling only).

**Role-based carry share (fit, 2025 weeks 10-18, 15486 play×back rows).** gamma_lead -0.023 (se 0.036), gamma_passing_down
+0.134 (0.068), gamma_backup +0.060 (0.028), delta_blowout **1.512** (0.204; 164 lead rows in blowouts).
The blowout benching of lead backs is real. The other margin×time share slopes are small.

Carries by margin quartile, 2024 (simulated: quartile of the simulated final margin; realized: quartile of the realized margin, diagnostic only):

| role | rows | P1a sim q1..q4 | P1b sim q1..q4 | realized q1..q4 |
|---|---|---|---|---|
| backup | 243 | [5.85, 6.45, 6.95, 7.64] | [5.74, 6.42, 7.04, 7.86] | [6.23, 6.19, 6.21, 7.2] |
| lead | 231 | [13.6, 15.01, 16.17, 17.78] | [13.66, 15.01, 16.03, 16.56] | [12.21, 14.93, 16.81, 16.18] |
| passing_down | 25 | [3.63, 4.0, 4.34, 4.83] | [3.44, 3.99, 4.44, 5.14] | [2.43, 5.86, 3.0, 8.78] |

## Fitted settings (2025 only; `fit_r2.json`, grids with every value in the file)
sigma 1999-2023 = 13.2499 · P2b: sigma_eta 0.0, beta_vol 0.2 · P3b: sigma_nu 0.1, lambda 0.0 ·
alpha1 -0.0817 (se 0.0148; deeper aDOT → lower catch rate) · P4: alpha2 0.02, family lognormal · aDOT terciles (fit) [6.15, 10.38].
The best few grid points were within about 0.0005 LLc of each other, close to Monte Carlo noise (P3b rows with sigma_nu = 0 differ only by RNG), so the
chosen grid points are weakly identified. V (snap): ridge lambda 30, sigma_res 1.084, coef {'intercept': -0.222, 'log1p_missed': -0.257, 'game_back2': 0.349, 'inj:soft_tissue': 0.028, 'inj:structural_joint': -0.06, 'inj:concussion_illness': 0.19, 'inj:other_or_unlisted': -0.159, 'prac:FP': 0.09, 'prac:LP': 0.043, 'prac:DNP': 0.056, 'prac:NL': -0.189}.
V target: lambda 100 (grid edge; injury/practice dummies shrunk to ≈0). V carry: n = 32 in 2025.

## 2024 results: second-look holdout (block previously viewed), PROXY lines, 90% paired game bootstrap (B=2000, seed 7)

**X, rushing yards** (499 rows / 134 games). Absolute values, with the line+20 calibration slope [90% game-bootstrap CI]

| method | LL0 | LL20 | LLc | CRPS | slope line+20 |
|---|---|---|---|---|---|
| mc | 0.6967 | 0.5528 | 0.6248 | 17.225 | 0.641 [0.34, 0.99] |
| X_script | 0.6609 | 0.5473 | 0.6041 | 16.641 | 0.762 [0.42, 1.13] |
| P1a | 0.6616 | 0.5482 | 0.6049 | 16.684 | 0.745 [0.40, 1.11] |
| P1b | 0.6634 | 0.5514 | 0.6074 | 16.728 | 0.686 [0.35, 1.05] |
| P2a | 0.6762 | 0.5653 | 0.6207 | 17.187 | 0.421 [0.13, 0.72] |
| P2b | 0.6762 | 0.5639 | 0.6200 | 17.207 | 0.436 [0.11, 0.77] |
| P1a_lin_control | 0.6615 | 0.5489 | 0.6052 | 16.656 | 0.726 [0.40, 1.08] |

Deltas (candidate − comparator). PASS needs both G-mc and G-inc.

| stage | comparator | ΔLL0 | ΔLL20 | ΔLLc | ΔCRPS | skill LLc | gate | flags |
|---|---|---|---|---|---|---|---|---|
| P1a | G_mc | -0.0351 [-0.0571, -0.0131] | -0.0046 [-0.0250, +0.0163] | -0.0198 [-0.0383, -0.0013] | -0.541 [-1.031, -0.076] | +0.0318 | fail | NON-INFERIORITY FAIL at LL20 (hi90 +0.01634 >= +0.002) |
| P1a | G_inc_vs_X_script | +0.0007 [-0.0017, +0.0031] | +0.0009 [-0.0013, +0.0032] | +0.0008 [-0.0011, +0.0028] | +0.043 [-0.005, +0.093] | -0.0014 | fail | NON-INFERIORITY FAIL at LL20 (hi90 +0.00322 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.0929 >= +0.05) |
| P1b | G_mc | -0.0333 [-0.0551, -0.0113] | -0.0014 [-0.0220, +0.0193] | -0.0173 [-0.0361, +0.0018] | -0.497 [-0.999, -0.006] | +0.0278 | fail | NON-INFERIORITY FAIL at LL20 (hi90 +0.01934 >= +0.002) |
| P1b | G_inc_vs_P1a | +0.0018 [-0.0011, +0.0047] | +0.0032 [-0.0000, +0.0063] | +0.0025 [-0.0001, +0.0051] | +0.044 [-0.026, +0.113] | -0.0042 | fail | NON-INFERIORITY FAIL at LL20 (hi90 +0.00632 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.1129 >= +0.05) |
| P1b | vs_round1_X_script | +0.0026 [-0.0007, +0.0057] | +0.0041 [+0.0009, +0.0076] | +0.0033 [+0.0004, +0.0062] | +0.087 [+0.008, +0.163] | -0.0055 | fail | NON-INFERIORITY FAIL at LL20 (hi90 +0.00755 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.1635 >= +0.05) |
| P2a | G_mc | -0.0205 [-0.0465, +0.0058] | +0.0125 [-0.0121, +0.0384] | -0.0040 [-0.0265, +0.0196] | -0.038 [-0.628, +0.578] | +0.0065 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00582 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.5779 >= +0.05) |
| P2a | G_inc_vs_P1b | +0.0128 [+0.0050, +0.0206] | +0.0138 [+0.0060, +0.0221] | +0.0133 [+0.0059, +0.0209] | +0.459 [+0.253, +0.672] | -0.0219 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.02056 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.6716 >= +0.05) |
| P2a | vs_round1_X_script | +0.0153 [+0.0060, +0.0247] | +0.0180 [+0.0089, +0.0276] | +0.0167 [+0.0079, +0.0255] | +0.546 [+0.308, +0.794] | -0.0276 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.02466 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.7939 >= +0.05) |
| P2b | G_mc | -0.0205 [-0.0456, +0.0047] | +0.0111 [-0.0133, +0.0365] | -0.0047 [-0.0267, +0.0185] | -0.018 [-0.608, +0.578] | +0.0075 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00467 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.5782 >= +0.05) |
| P2b | G_inc_vs_P2a | +0.0000 [-0.0024, +0.0024] | -0.0014 [-0.0050, +0.0021] | -0.0007 [-0.0033, +0.0018] | +0.020 [-0.039, +0.077] | +0.0011 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00244 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.0767 >= +0.05) |
| P2b | vs_round1_X_script | +0.0154 [+0.0072, +0.0232] | +0.0166 [+0.0088, +0.0248] | +0.0160 [+0.0087, +0.0236] | +0.566 [+0.339, +0.803] | -0.0265 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.02319 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.8026 >= +0.05) |

Stage verdicts: P1a: **FAIL** · P1b: **FAIL** · P2a: **FAIL** · P2b: **FAIL**

**W, receiving yards** (1372 rows / 134 games). Absolute values, with the line+20 calibration slope [90% game-bootstrap CI]

| method | LL0 | LL20 | LLc | CRPS | slope line+20 |
|---|---|---|---|---|---|
| mc | 0.6841 | 0.5242 | 0.6042 | 15.703 | 0.762 [0.56, 0.99] |
| W_vol | 0.6750 | 0.5169 | 0.5960 | 15.356 | 0.877 [0.66, 1.14] |
| P3a | 0.6758 | 0.5154 | 0.5956 | 15.328 | 0.912 [0.70, 1.17] |
| P3b | 0.6753 | 0.5160 | 0.5957 | 15.341 | 0.896 [0.68, 1.15] |
| P4 | 0.6777 | 0.5167 | 0.5971 | 15.370 | 0.882 [0.66, 1.14] |

Deltas (candidate − comparator). PASS needs both G-mc and G-inc.

| stage | comparator | ΔLL0 | ΔLL20 | ΔLLc | ΔCRPS | skill LLc | gate | flags |
|---|---|---|---|---|---|---|---|---|
| P3a | G_mc | -0.0083 [-0.0172, +0.0004] | -0.0088 [-0.0160, -0.0018] | -0.0086 [-0.0156, -0.0018] | -0.374 [-0.568, -0.178] | +0.0141 | PASS | — |
| P3a | G_inc_vs_W_vol | +0.0008 [-0.0010, +0.0025] | -0.0015 [-0.0035, +0.0004] | -0.0004 [-0.0020, +0.0012] | -0.028 [-0.070, +0.013] | +0.0006 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00254 >= +0.002) |
| P3b | G_mc | -0.0088 [-0.0181, +0.0004] | -0.0082 [-0.0156, -0.0011] | -0.0085 [-0.0158, -0.0014] | -0.361 [-0.558, -0.161] | +0.0141 | PASS | — |
| P3b | G_inc_vs_P3a | -0.0005 [-0.0016, +0.0007] | +0.0006 [-0.0007, +0.0019] | +0.0001 [-0.0010, +0.0011] | +0.013 [-0.007, +0.036] | -0.0001 | fail | — |
| P3b | vs_round1_W_vol | +0.0003 [-0.0015, +0.0022] | -0.0009 [-0.0029, +0.0010] | -0.0003 [-0.0019, +0.0013] | -0.015 [-0.057, +0.028] | +0.0005 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00218 >= +0.002) |
| P4 | G_mc | -0.0065 [-0.0154, +0.0021] | -0.0076 [-0.0146, -0.0006] | -0.0070 [-0.0138, -0.0002] | -0.332 [-0.531, -0.138] | +0.0116 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00214 >= +0.002) |
| P4 | G_inc_vs_P3b | +0.0023 [+0.0004, +0.0042] | +0.0006 [-0.0010, +0.0023] | +0.0015 [+0.0000, +0.0030] | +0.029 [-0.000, +0.057] | -0.0025 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00420 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.0574 >= +0.05) |
| P4 | vs_round1_W_vol | +0.0027 [+0.0005, +0.0048] | -0.0003 [-0.0025, +0.0020] | +0.0012 [-0.0007, +0.0030] | +0.014 [-0.029, +0.058] | -0.0020 | fail | NON-INFERIORITY FAIL at LL0 (hi90 +0.00477 >= +0.002); NON-INFERIORITY FAIL on CRPS (hi90 +0.0576 >= +0.05) |

Stage verdicts: P3a: **FAIL** · P3b: **FAIL** · P4: **FAIL**

**V, workload given active** (2024 return events: game_back 1 n=142, game_back 2 n=111). Share CRPS / RMSE

| metric | game back | n | CRPS V2 | V round 1 | B1 pooled | B0 point | ΔCRPS V2−V1 | ΔCRPS V2−B1 | RMSE V2 / V1 |
|---|---|---|---|---|---|---|---|---|---|
| snap | 1 | 142 | 0.1086 | 0.1127 | 0.1139 | 0.1657 | -0.0042 [-0.0085, +0.0005] | -0.0053 [-0.0104, +0.0001] | 0.1926 / 0.1976 |
| snap | 2 | 111 | 0.1105 | 0.1192 | 0.1189 | 0.1507 | -0.0086 [-0.0142, -0.0029] | -0.0084 [-0.0144, -0.0023] | 0.1967 / 0.2087 |
| target | 1 | 67 | 0.0441 | 0.0441 | 0.0439 | 0.0626 | -0.0000 [-0.0009, +0.0008] | +0.0002 [-0.0005, +0.0009] | 0.0730 / 0.0732 |
| target | 2 | 58 | 0.0487 | 0.0504 | 0.0504 | 0.0670 | -0.0017 [-0.0029, -0.0005] | -0.0017 [-0.0029, -0.0006] | 0.0832 / 0.0869 |
| carry | 1 | 29 | 0.1038 | 0.1036 | 0.1028 | 0.1617 | +0.0002 [-0.0092, +0.0104] | +0.0011 [-0.0085, +0.0115] | 0.1779 / 0.1719 |
| carry | 2 | 26 | 0.1418 | 0.1390 | 0.1394 | 0.1784 | +0.0027 [-0.0179, +0.0247] | +0.0023 [-0.0189, +0.0246] | 0.2383 / 0.2335 |

V rule (game_back 1): snap superior False, target non-inferior True, carry non-inferior False → **FAIL**


## UNAVAILABLE / not run
* **Practice trajectory (Wed/Thu/Fri):** UNAVAILABLE. The nflverse injury file has one practice status per player-week. The
  labelled substitute is the final practice status (FP/LP/DNP/not listed). Injury type IS available (report_primary_injury).
* Route participation: still UNAVAILABLE (as in round 1).
* Downstream W/X prop log loss on 2024 returning players (P5 secondary, report-only): not run.
* Priority 6 (QB quality, weather, opponent pace/rush efficiency): not run, and not pre-registered. Weather stays a flag only.

## Freeze
`CANDIDATES_FROZEN_R2.json`, frozen_utc 2026-12-02T13:07:27Z (8:07 AM ET Dec 2). It lists the stage outcomes and the code/config sha256.
Primary and secondary candidates: none. No round-2 Week 13 predictions (nothing passed).

## Reproduce
```
PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py diag_tau
PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py fit
PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_v2.py fit
PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/leakage_audit.py
for b in fit indep; do PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py build --block $b; PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py score --block $b; done
PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_v2.py score
python3 -m pytest -q engines/equations/tests/test_equations_r2.py
python3 -m pytest -q engines/equations/tests engines/spatial/tests engines/dooe/tests engines/sim_v7/tests pipeline/tests dashboard/tests
```
Quantile outputs go to `runs/eq_vwx_r2/` (rebuildable, not committed). Run time is about 30 s per block build on 8 cores.
One scoring-only fix was made after the fit commit: a column-name clash in `run_r2.score` merge (`c_actual`). No model code changed.
Results: `results_r2_indep.json`, `results_r2_fit.json` (in-sample), `results_v2_indep.json`. Files and hashes: `MANIFEST.json`. Tests: `test_logs/`.

## Addenda A1/A2 (Rico t561u/t562u): elite backs and A/B/C tiers
See `ELITE_TIERS.md` (tables), `results_elite_indep.json`, `results_tiers_indep.json`. Reproduce:
`PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_elite.py` and `PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_tiers.py` (after `run_r2.py build`).
