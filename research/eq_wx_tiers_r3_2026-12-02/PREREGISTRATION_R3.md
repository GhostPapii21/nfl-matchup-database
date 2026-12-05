# Round 3: tier-conditioned Equations W and X — preregistration (refs NFL-75)

Committed **before any round-3 parameter is fitted or any round-3 number is scored.** Research only, opt-in
(`NFL_EQ_W3` / `NFL_EQ_X3`, `engines/equations/flags_r3.py`, all OFF). No round-1/round-2 file is edited.
`projection_ready` stays false. Production defaults, frozen forecasts (round-1 W/X Week 13 freeze, QDRE/DOOE 50/50 blend)
and historical LOCK/SCORE evidence are untouched.

## Blocks
* **Fit:** 2025 weeks 10-18 (the only block any setting is chosen on).
* **Evaluation:** 2024 weeks 10-18. Label everywhere: **second-look historical evaluation (block previously viewed by
  rounds 1-2, not a pristine holdout).**
* **Prospective:** 2026 weeks 13-16, untouched. 2026 weeks 4-12 are not used for any choice.
* Rows: the stored sim_v7 walk-forward rows (`runs/simv7_wf/bt25.parquet`, `research/eq_vwx_2026-12-02/inputs/bt24.parquet`),
  same row filters as rounds 1-2 (receiving: WR/TE/RB with threshold >= 10.5; rushing: RB/FB with threshold >= 10.5).

## Lines (gap documented up front)
Verified pregame **market** lines do not exist in the repo for 2024 or 2025 weeks 10-18 (stored book prices start 2026 wk8).
So the preregistered primary threshold is the rounds-1/2 **model-median threshold** (point-in-time sim_v7 median + 0.5),
labelled "model threshold, NOT a market line". It is not a market line and is never reported as one. Fixed-threshold
diagnostics are reported separately: receiving 40/60/80/100 yds, rushing 40/60/80/100 yds.
Market-line scoring is possible only on 2026 wk8-12 (`research/book_test_2026-12-02/main_lines_pregame_3mk.csv`), which is
an exploratory block; it may be reported as exploratory, never as acceptance evidence.

## Tiers (pregame only; recomputed at every cutoff from plays strictly before the week)
Window = the player's last 8 team-games with >= 1 touch (target or carry) for his latest team, current season weeks < w,
prior season at weight 0.5 (same window convention as rounds 1-2). No player names anywhere in code.

**Receivers (Equation W).** target share s = (targets + 0.5) / (team targets in those games + 5); aDOT a = shrunk aDOT (k=30
to the position mean, round-1 definition). Precedence, evaluated top to bottom, first match wins:
1. **U (insufficient)**: < 3 games or < 12 targets in the window, or missing position. Uses the pooled (untiered)
   parameters. Never silently Tier 3.
2. **1A**: s >= 0.24 and a < 12.5.
3. **1B**: s >= 0.18 and a >= 12.5.  (1A/1B are disjoint by aDOT; s >= 0.24 with a >= 12.5 is 1B.)
4. **2**: 0.16 <= s < 0.24, or (TE and s >= 0.15).  (Covers s in [0.18, 0.24) with a < 12.5.)
5. **3**: everything else (s < 0.16, and not a TE at >= 0.15).
Lower bounds inclusive, upper bounds exclusive.

**Running backs (Equation X).** carry share c = (designed carries + 0.5) / (team designed runs in those games + 5);
receiving involvement **= target share** (targets / team targets, same games). Route participation is NOT used (no 2024/2026
source) and is never substituted for target share. Explosive-run rate for tiering: e = (n_{>12} + 80 x league) / (n + 80),
league = point-in-time all-back rate (the global lagged prior). Precedence:
1. **U**: < 3 games or < 20 carries in the window.
2. **1A**: c >= 0.55 and (e >= 0.11 or target share >= 0.10).
3. **1B**: c >= 0.55, not 1A.
4. **2**: 0.38 <= c < 0.55.
5. **3**: c < 0.38.
Explosive = carry gaining > 12 yards (13+). Tier explosive priors are estimated only after tiers are assigned:
tier prior = pooled point-in-time explosive rate of the tier's backs; player rate shrunk to it with k = 80.

## Equation W3 (receiving)
* **W1 volume:** T_team ~ NegBin(mu, r = 42.1). log mu = log(rate_team) + b0 + b_tot (total-44)/10 + b_spr spread/7
  + b_opp log(opp_rel) + b_scr script_exp. spread: team view, + = favoured; sign unconstrained. opp_rel = opponent's shrunk
  targets faced per game / league (opponent-adjusted passing pace). script_exp = pregame expected pass-rate shift implied by
  the X1 run model over the simulated margin path (mean over trials of logit p_run(m_k, tau_k) - logit p_run(0, tau_k)).
  Coefficients fitted by Poisson GLM on 2025 weeks 4-18 team-games with point-in-time rates (r fixed at 42.1, not refit).
* **W2 joint allocation:** candidates = every receiver sim_v7 simulated for that team-game (its own pregame set) plus an
  OTHER bucket. Shares: g_i ~ Gamma(kappa_i m_i, 1/kappa_i), shares = g / sum(g) (sums to 1), targets ~ Multinomial(T_team,
  shares). So player targets can never exceed team targets. m_i = shrunk share x (1 + omega_tier (def_allow_pos - 1)),
  OTHER = 1 - sum of candidates' recent shares (floor 0.02). Variants: kappa/omega pooled (round-1 kappa, lam_def);
  tier fixed at spec (kappa 80/80/55/30, omega .35/.45/.50/.50; U = pooled); tier hierarchical (below).
* **W3 efficiency:** shared team-game shock nu ~ N(0, sigma_nu) per trial (shared by all receivers of the team).
  Catch prob: logit cr_i = logit(cr_prior(aDOT)) shrunk (k=20), cr_prior = logit(cr_pos) + alpha1 (aDOT - aDOT_pos)
  (continuous), plus nu. Per-catch yards: with prob pi0_pos (empirical point-in-time share of catches <= 0 yds) draw from
  the empirical <= 0 pool (keeps zero and negative gains); else a positive continuous law (Gamma or LogNormal, family chosen
  on 2025) with mean m_i+ x exp(lambda_tier nu) and CV = CV_pos+ + alpha2 (aDOT - aDOT_pos) (floor 0.3). No separate
  explosive component: the tail is the continuous law's own tail (no double counting). Comparator per-catch law: round-1
  whole-play resampling on the same targets.

## Equation X3 (rushing)
* **X1:** logit P(run_k) = b0 + a_team + b1 m_k + b2 m_k tau_k^2 + b3 tau_k (round-2 fitted slopes reused, 2025 fit only),
  m_k = clip(team margin / 7, -3, 3) at the start of segment k (8 segments of 7.5 min), tau_k = elapsed share of regulation
  in [0, 1] at the segment midpoint. Linear form kept as an ablation.
* **X2 joint carry allocation per segment:** logit-share_ik = log g_i + gamma_tier m_k tau_k - delta_tier B_k, with
  B_k = I(|m_k| > 2.5 and tau_k > 0.75) (blowout/garbage time, either side), g_i ~ Gamma(kappa_i m_i, 1/kappa_i), shares
  normalised over candidates + OTHER (QB designed runs and non-backs), carries_k ~ Multinomial(runs_k, shares_k).
  Player carries sum to team designed runs. Tier hierarchical: gamma_tier = gamma + u_tier, delta_tier = delta + v_tier,
  ridge on u, v (partial pooling; penalty chosen on 2025 by held-out-week log likelihood). Sign of Tier-1B gamma is not
  constrained. Kappa: pooled (round-1) / tier spec 25/25/12/8 / tier hierarchical.
* **X3 yards:** Y_c ~ (1 - p_ig) Empirical_<=12 (includes negatives) + p_ig Empirical_>12, both point-in-time all-back pools,
  the ordinary draw shifted by the back's shrunk ordinary-run mean minus league (k = 60) plus a shared game efficiency shock
  eps_g ~ N(0, s_eps). logit p_ig = logit(p_i) + eta_g + beta_vol (C - E[C]) / SD(C), p_i shrunk to its TIER prior (k=80),
  eta_g ~ N(0, sigma_eta). E[C], SD(C) are from the simulated pregame carry distribution, never actual carries.
  Double-count check: beta_vol acts on within-simulation carry deviations that the script has already produced; it is fitted
  holding the X2 script terms fixed, and the fitted value is reported with the realized-margin partial correlation on 2025.

## Settings chosen on 2025 only
Grids (LLc = 0.5 LL(line) + 0.5 LL(line+20) on the model threshold; ties within 1e-5 go to the simpler setting):
sigma_nu {0, .1, .2, .3}; lambda (pooled) {0, .5, 1}; family {gamma, lognormal}; s_eps {0, .5, 1.0}; sigma_eta {0, .2, .4};
beta_vol {0, .1, .2}. Hierarchical kappa/omega/gamma/delta: moment / likelihood fits with partial pooling toward the pooled
estimate (weight n_tier / (n_tier + n0), n0 = 200 player-games), reported in `fit_r3.json`.

## Ablation set (all built with the same rows, N = 2000 draws per row)
1 `mc` (sim_v7 baseline). 2 `W_vol`, `X_script` (round-1 candidates; reproduced). 3 `U` untiered W3/X3.
4 `T` tier-conditioned, spec parameters. 5 `TH` tier-conditioned, hierarchical partial pooling.
6 Component ablations on TH: W: `-joint` (independent Beta shares), `-omega`, `-shock` (sigma_nu=0), `-adot` (alpha1 = alpha2 = 0),
`+wholeplay` (whole-play per-catch law); X: `-tau2` (linear), `-script` (gamma = delta = 0), `-mix` (round-1 per-carry law),
`-eta`, `-vol` (beta_vol = 0).

## Metrics (overall and by tier: 1A, 1B, 2, 3, U)
LL at threshold, +20, +30; LLc; CRPS; Brier at threshold and +20; bias (mean - actual); line+20 calibration slope (target
range 0.95-1.05, reported with game-bootstrap CI); P10-P90 and P05-P95 interval coverage; upper-tail reliability (share above
P80/P90/P95); n rows, n games. Fixed thresholds reported separately. All CIs: 90% paired game-clustered bootstrap, B = 2000, seed 7.

## Acceptance rule (exactly as given by Rico; not weakened)
A candidate passes vs a comparator if EITHER
(a) LLc (equal-weight threshold and threshold+20) 90% CI upper bound < 0; OR
(b) one of LL(threshold), LL(+20) has 90% CI upper bound < 0, the other's upper bound < +0.002, and CRPS upper bound < +0.05.
**Promotion** of a candidate needs a pass vs `mc` AND vs the round-1 candidate (`W_vol` / `X_script`). A tiered candidate
additionally needs a pass vs `U` to count as "tiers add value". Everything that fails stays disabled.

## Leakage / corruption tests
For sampled cutoffs, corrupt every play in the target week and later (yards, targets, carries, air yards, scores) and
re-derive tiers and every feature: they must be bit-identical. Also shuffle future-week outcomes and re-run one game's
build: identical quantiles. Unit tests: receptions <= targets, player targets sum <= team targets, carries sum = team designed
runs minus OTHER, inactive (absent) candidates get 0, negative gains are present, tier boundaries as specified.
