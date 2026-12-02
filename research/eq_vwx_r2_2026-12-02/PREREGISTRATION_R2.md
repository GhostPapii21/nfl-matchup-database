# Equations V / W / X, round 2: pre-registration (refs NFL-75)

Written and committed **before any round-2 parameter is fitted**. It covers Rico's t560u roadmap, Priorities 1-5.
Builds on PR #190 (branch `research/eq-vwx-blend-freeze-w13`, head fdbfc361). Nothing in round 1 is edited:
the frozen QDRE-N+DOOE blend (sha e47b91a8), the 7:33 AM ET Week 13 W/X freeze, `CANDIDATES_FROZEN_{WX,V}.json`,
`fit_choices.json` and `engines/equations/{common,eq_v,eq_w,eq_x}.py` stay as they are. New code lives in new files
(`engines/equations/eq_x2.py`, `eq_w2.py`, `eq_v2.py`). Each one is opt-in (`NFL_EQ_X2=1`, `NFL_EQ_W2=1`,
`NFL_EQ_V2=1`) and off by default. `projection_ready` stays false. Production weights, `pregame/*.py` and the rejected
pressure/blitz/coverage tilts (still disabled) are untouched. Weather is not used (it stays a flag only). No Odds API,
paid PFF, Codex or paid agents.

## Blocks and honesty labels
| block | role | label |
|---|---|---|
| 2025 weeks 10-18 | the only block where round-2 settings are chosen | FIT |
| 2024 weeks 10-18 | out-of-sample test, scored once per stage after this file is committed | **second-look holdout (block previously viewed)**: round 1 already scored V/W/X on it, so it is not a clean holdout |
| 2026 weeks 4-12 | not used for any decision | EXPLORATORY only |
| 2026 weeks 13-16 | clean prospective lockbox; frozen predictions written before each week's first kickoff; scored once after Week 16 | PROSPECTIVE |

After any 2024 number is seen, no parameter, shrinkage constant, grid, threshold or stage order below is changed.

## Shared conventions (unchanged from round 1 unless stated)
* Rows: the round-1 walk-forward rows (`runs/simv7_wf/bt25.parquet` for 2025, `research/eq_vwx_2026-12-02/inputs/bt24.parquet`
  for 2024), receiving rows WR/TE/RB/FB and rushing rows RB/FB with proxy line >= 10.5.
* Line = stored PROXY line (point-in-time sim_v7 median + 0.5). No book lines exist for 2024/2025.
* N = 2000 simulated games per row; RNG seeded by sha256(block, game_id, player_id, method tag).
* Every player/team input comes from `common.window(season, week)`: same-season plays with week < target week (weight 1)
  plus the prior season (weight 0.5). The 2023 play-by-play is not loaded, so 2024 states use only 2024 weeks < week.
* Margin SD for the script path (sigma): **changed** to the SD of (result - spread_line) over REG seasons 1999-2023 (strictly
  before the 2024 block). Round 1 used seasons < 2025, which includes 2024 results (see LEAKAGE_AUDIT.md). Round-1
  reference models are rebuilt exactly as frozen (sigma 13.2243) so they reproduce round 1's numbers.

## Metrics (every stage, 2024 weeks 10-18)
LL0 = log loss of P(stat > line); LL20 = log loss of P(stat > line + 20); LLc = 0.5*LL0 + 0.5*LL20; CRPS (101-point grid);
line+20 calibration slope (logistic recalibration of outcome on logit p; target 0.95-1.05); log-loss skill score
SS = 1 - LL_model / LL_reference. LL10 and LL30 are also reported. Every difference gets a 90% paired game bootstrap
(B = 2000, seed 7, resampling game_id). The slope gets a 90% game-bootstrap interval with the same seed and B.

## Decision rule (Part 3 of t560u)
A stage PASSES against a comparator if both of these hold:
1. **Superiority:** the 90% CI upper bound of delta LLc < 0, OR the 90% CI upper bound of delta LL at the stage's
   **targeted** threshold < 0.
2. **Non-inferiority:** the 90% CI upper bound of delta LL at the non-targeted threshold < +0.002, AND the 90% CI upper
   bound of delta CRPS (yards) < +0.05.

Targeted thresholds: P1 (script/volume) = line+0; P2a, P2b, P3a, P3b and P4 (tail/efficiency) = line+20. P3a changes
volume, but it is part of the P3 calibration module, so line+20 is its target. Non-targeted = the other one of {line+0, line+20}.

Each stage is gated against two comparators:
* **G-mc:** sim_v7 mc (the production baseline).
* **G-inc:** its parent in the fixed stack below. That is the stage's own increment.

A stage is a **PASS** only if it passes both G-mc and G-inc. A failed non-inferiority bound is flagged before the next stage
is run. The stacks are fixed in advance and are cumulative regardless of pass/fail (no path chosen after looking at 2024):

* X stack: X_script (round-1 reference, pooled) -> **P1a** -> **P1b** -> **P2a** -> **P2b**
* W stack: W_vol (round-1 reference) -> **P3a** -> **P3b** -> **P4**

Frozen for the prospective lockbox: for each equation, the deepest stage S such that S and every stage before it in the stack
PASS. Stages that pass their own gates after a failed parent are frozen as secondary only.
Round-1 X_script_hier is reported alongside as an extra reference only.

## Priority 1: Equation X script (targeted threshold: line+0)
Diagnostic first: with the round-1 linear form fitted on 2025 weeks 10-18 plays, report the implied logit change for a
+14 lead at tau = 0 and at tau = 1/16, next to the empirical first-quarter run rate by margin bucket (team-adjusted).
That checks whether the claimed linear-tau artifact is real.

**P1a (convex late-game interaction):**
logit P(run_k) = b0 + a_team + b1*m_k + b2*m_k*tau_k^2 + b3*tau_k, with m_k = clip(margin_k/7, -3, 3) and tau_k the elapsed share.
b0, b1, b2 and b3 are fitted ONCE on 2025 weeks 10-18 designed-run/dropback plays (same play filter as round 1) and frozen.
a_team is re-estimated point-in-time each week (ridge 20 toward 0) with the slopes held fixed as an offset. The
round-1 pooled path code is reused: 8 segments, Poisson plays, pace lognormal(0, 0.06), plays_b_total 0.00682,
sigma = 1999-2023 SD, carry share Beta(kappa = 10).

**P1b (+ role-based carry share):**
logit(m_share_k) = logit(p0) + gamma_role*m_k*tau_k - delta_blowout*I(m_k > 2.5 and tau_k > 0.75 and role = lead),
where p0 ~ Beta(m_shrunk*10, (1 - m_shrunk)*10) is drawn per trial (round-1 share prior) and carries_k ~ Binomial(runs_k, share_k).
* Roles are point-in-time from the window. Among backs (RB/FB) whose latest window carry was for this team:
  lead = the highest last-8 carry share; passing_down = a non-lead back with targets/(targets + carries) >= 0.35 over the window;
  backup = everyone else (and any back with no window history).
* Fit: gamma_lead, gamma_passing_down, gamma_backup and delta_blowout come from an offset logistic on 2025 weeks 10-18:
  one row per (designed non-QB run, candidate back of that team that week), y = 1 if that back carried, offset =
  logit(m_shrunk), ridge 1.0. Frozen.
* Check: simulated mean carries by quartile of the simulated final margin, split by role, next to realized carries by
  quartile of realized final margin (diagnostic only; the realized margin is never an input).

## Priority 2: Equation X per-carry law (targeted threshold: line+20)
**P2a:** remove the additive shift and eps_game. Y_c ~ (1 - p_exp_i)*Empirical_short(<= 12) + p_exp_i*Empirical_explosive(> 12),
using league point-in-time non-QB designed-run pools. p_exp_i = (n_exp_i + 80*p_exp_league)/(n_i + 80), with window weights. Carries from P1b.
**P2b:** logit(p_exp_ig) = logit(p_exp_i) + eta_game + beta_vol*(C - E[C])/SD(C), with eta_game ~ N(0, sigma_eta^2) per trial,
and E[C], SD(C) taken across that row's trials.
Grid: sigma_eta in {0, 0.2, 0.4, 0.6, 0.8} x beta_vol in {-0.2, -0.1, 0, 0.1, 0.2}. Choose by the lowest fit-block (2025 weeks 10-18,
every row) mean LLc. Ties (within 1e-5) go to the smaller |parameters|.

## Priority 3: Equation W shared efficiency + spread / opponent volume (targeted threshold: line+20)
**P3a:** mu = rate_team*exp(b0 + b_tot*(total - 44)/10 + b_spr*spread/7 + b_opp*log(opp_rel)). opp_rel = the opponent
defence's shrunk targets faced per game (last 8, + 3 league-mean pseudo-games) / league mean. The spread has no sign
constraint (it was unconstrained in round 1 too; its fitted sign is reported). Poisson fit on 2025 weeks 4-18 team-games
with point-in-time rates (the same rows as round 1), and NegBin size by moments. def_allow_pos is redefined as **share-based**:
(defence's targets to the position + K*league share)/(defence's total targets faced + K), divided by the league share,
K = 4 x league targets per team-game, current season only. That way it measures funnelling, not total volume. kappa = 60 and
lam_def = 0.5 stay frozen from round 1. Per-catch law: round-1 gamma.
**P3b:** nu_game ~ N(0, sigma_nu^2) per trial, shared by catch rate and yardage:
logit(cr_g) = logit(cr_i) + nu_game; mean Y_c scaled by exp(lambda*nu_game) (per-catch CV unchanged).
Grid: sigma_nu in {0, 0.1, 0.2, 0.3, 0.4} x lambda in {0, 0.5, 1.0, 1.5}. Choose by the lowest fit-block mean LLc.

## Priority 4: Equation W aDOT-linked catch rate and dispersion (targeted threshold: line+20)
logit(cr_prior_i) = logit(cr_pos) + alpha1*(aDOT_i - mean_aDOT_pos); cr_i = (catches_i + 20*cr_prior_i)/(targets_i + 20).
CV_i = max(0.3, CV_pos + alpha2*(aDOT_i - mean_aDOT_pos)); per-catch mean = the round-1 shrunk mean (k = 30).
aDOT_i = the round-1 shrunk aDOT (k = 30); CV_pos = the point-in-time league per-catch CV at the position.
alpha1 comes from an offset logistic on 2025 weeks 10-18 targets (offset logit(cr_pos), ridge 1.0).
alpha2 in {0, 0.01, 0.02, 0.03, 0.04} x family in {Gamma, LogNormal} is chosen by the lowest fit-block mean LLc.
Built on P3b. Extra report: LL20, LL30 and CRPS by aDOT tercile, with cut points = terciles of the fit-block rows.
Extra condition for PASS: for the low-aDOT tercile, the CRPS 90% CI upper bound vs the parent must be < +0.05.

## Priority 5: Equation V hierarchical logit workload (separate rule, below)
Per metric s in {snap share, target share, carry share}: delta = logit(s_return) - logit(s_pre), with shares clipped to [0.02, 0.98] and
s_pre = the mean of up to 4 played games before the absence (round-1 events, base snap >= 0.25, same per-metric MIN_BASE).
delta = beta0 + u_inj_type + u_practice + beta1*log(1 + games_missed) + beta2*I(game_back = 2) + eps.
* inj_type is from report_primary_injury on the return week's report, else the latest report during the absence:
  soft_tissue = {Hamstring, Groin, Calf, Quadricep, Thigh, Oblique, Pectoral, Abdomen}; structural_joint =
  {Ankle, Knee, Shoulder, Foot, Toe, Hip, Achilles, Wrist, Elbow, Hand, Heel, Thumb, Finger, Ribs, Rib, Back, Neck}; concussion_illness =
  {Concussion, Illness}; other_or_unlisted = everything else, including no report.
* practice: the nflverse injury file has ONE practice status per player-week (no Wed/Thu/Fri rows), so the 3-level **trajectory
  is UNAVAILABLE**. The labelled substitute is the final practice status {FP, LP, DNP, not listed}.
* game_back: events at the first and second played games after the absence (the base stays pre-absence).
* Ridge: the u_* dummies are penalized and beta0/beta1/beta2 are not. lambda in {0.1, 1, 3, 10, 30, 100} is chosen by 5-fold CV grouped
  by game_id on 2025 (MSE of delta). The predictive law is logit(s) ~ N(logit(s_pre) + delta_hat, sigma_res^2), with sigma_res = the 2025 residual SD.
* 2024 metrics: share RMSE and CRPS vs round-1 V (the cell-ratio model in v_model_2025.json), B1 (pooled ratio) and B0 (point at baseline),
  on game_back = 1 (comparable to round 1). game_back = 2 is reported vs B0/B1.
* V rule: PASS if snap-share CRPS 90% CI upper bound vs round-1 V < 0 AND the target- and carry-share CRPS upper bounds vs round-1 V
  < +0.002.
* Downstream W/X prop log loss on 2024 returning players: secondary, report-only, only if the rows can be matched without new inputs.

## Priority 6
Not executed in this pre-registration. If it is run later, it gets its own addendum committed before fitting. Weather
would be a research-only labelled ablation and never changes production numbers.

## Leakage audit (before any 2024 score)
`LEAKAGE_AUDIT.md`: for 2024 weeks 10-18, perturb every 2024 play at week >= target week (yards, air yards, completions,
receivers, rushers) and assert byte-identical point-in-time states for def_allow_pos, rate_team, league pools, explosive
rates, aDOT, catch rates, carry shares, run-model data and the new round-2 inputs. Also list every constant that touches
data at or after 2024 week 10.

## Prospective
Passing candidates go into `CANDIDATES_FROZEN_R2.json` (with sha256 of config + code). Week 13 predictions are written
before TNF KC@LA kickoff (Thu Dec 3, 8:15 PM ET) where feeds exist. No evaluation until Weeks 13-16 are complete. Nothing is
retuned. Adoption of anything needs Rico's OK.
