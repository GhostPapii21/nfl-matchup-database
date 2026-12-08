# SIM V7 spatial engine: independent mathematical review of Equations A–L

Research only. Nothing here sets `projection_ready`. Every number below comes from a command in
`engines/spatial/RESULTS.md` and a file under `engines/spatial/` or `runs/spatial_*`.

## 0. What the data can and cannot identify

| Concept in the spec | What we actually have | Consequence |
|---|---|---|
| Target location (zone) | nflverse `pass_location` (L/M/R) x `air_yards` on every targeted pass, 2024–26 (44,671 targets, 1 with unknown zone) | Zones are **target endpoints**. Fully identified. |
| Pre-snap alignment | none in free data | not modeled; never inferred from target side |
| Route path / route type | NGS "route charts" in the SQLite db are 189 **JPEG images** of *targeted* routes, weeks 1–7; `route_run_percentages` is null in all 189 | zero usable numeric route data; no route participation |
| Catch location vs target location | not separately charted | treated as the same; YAC carried by the real play |
| Route participation / TPRR | not in nflverse 2026 (`pbp_participation_2026` 404) | **proxy**: offensive snap share (`POS_TARGET_RATE` x snap share prior; optional `eta` role exponent) |
| Catchable / contested / drop / first read | FTN charting 2025–26 via nflverse (10,547 charted 2026 targets) | used for diagnostics and the two-stage completion check |
| Coverage shell, man/zone per play, pressure origin, blocker losses | not available free (FTN has blitzers / pass rushers / out-of-pocket only) | never invented |
| Rushing lane | nflverse `run_location` x `run_gap` (8 lanes incl. UNK) | lane = charted direction, **not** the blocking concept or gap assignment |

## Equation A: QB directional tendency

Proposed: `P(q,z) = [Σ w(g) A(q,z,g) + κ π(z)] / [Σ w(g) A(q,g) + κ]`, `w = exp(-λΔg)`.

* **Validity.** This is the posterior mean of a Dirichlet(κπ) prior updated with recency-weighted multinomial counts. Weighting counts
  is a power-likelihood (each game's likelihood raised to `w(g)`), which is a legitimate discounting device, not a full dynamic model.
* **Assumptions.** Stationary tendency within the weighting window; zones exchangeable across targets in a game (they are not, see E).
* **Identifiability / sample size.** With 13 cells and ~30 targets a game, one game identifies almost nothing: the per-cell standard error at
  p=0.08 after 10 games (~300 targets) is ±0.016, about the size of the QB-to-QB differences we are trying to find.
* **Corrections tested (chronological: fit on 2025, score on 2026 weeks 1–11, 335 QB-games, 10,308 targets):**

| model | test log loss / target |
|---|---|
| raw QB frequencies (no shrinkage) | 2.3090 |
| proposed (λ=0.1, κ=20, league prior) | 2.2931 |
| league prior only (no QB information) | 2.2924 |
| **fitted: λ=0 per game, κ=400, league prior, prior-season games weighted 0.5** | **2.2860** |

  The proposed κ=20 is **worse than ignoring the QB entirely**. QB direction signal is real but weak: the fitted model gains
  0.0064 nats/target over league-only (paired game bootstrap 90% CI 0.0044–0.0083). Per-game exponential decay did not help (λ=0 won);
  what helped was a season-boundary discount (σ=0.5), i.e. regime change at the offseason, plus very heavy shrinkage.
  A team/scheme prior (team's own recent profile) and a different-team discount (ρ) were tested and not selected.
* **Recency unit.** Games played by the QB vs days: the grid used games plus an explicit season multiplier; with λ=0 the unit is moot.
* **Down/distance, pressure, coverage conditioning.** Not fitted. With κ≈400 needed for the marginal, conditioning 13 cells on more states
  would need a hierarchical log-linear model with shared main effects (`log P ∝ a_z + b_q,z + c_state,z`), not separate tables.
* **Failure cases.** New QB: falls back to league (κ dominates). Mid-season coordinator change: not detected automatically (only season boundary).

## Equation B: defensive spatial adjustment

Proposed: `P* ∝ P × exp(βᵀX(z))`.

* **Validity.** A softmax tilt of a baseline is a log-linear (exponential-family) update; it preserves normalisation and positivity and
  is the right functional form. The issue is what goes into X.
* **Opportunity vs efficiency (the double-count).** Raw "targets allowed by zone" mixes (1) the opposing QBs' own tendencies,
  (2) what the defense funnels, (3) volume. We use an **opponent-adjusted target-allowance residual**:
  `X(d,z) = log[(Σ w O(d,z,g) + m q_z) / (Σ w E(d,z,g) + m q_z)]` where `E = N_g × P_pregame(opposing QB, z)` is each opponent's
  *own* pregame expectation. This answers "where do offenses throw more than they normally would against this defense" (opportunity),
  and nothing else. Efficiency (yards per target allowed vs zone expectation) is a separate object (`defense_efficiency`) that is
  allowed only into completion/yardage, never into direction, so a defense is not counted twice.
* **Result.** Fitted β=0.7 (decay 800 days, m=40). Test gain 0.00035 nats/target, **90% CI −0.0006 to +0.0013: not significant**.
  β=1 on the raw ratio is worse than no tilt. Defensive directional funnels are mostly noise at this sample size; the tilt is kept at
  the fitted value but should be treated as unproven. Defensive *completion* effects (Eq D) are better supported.
* **Alternatives.** A mixed-effects multinomial logit `log P(z) = a_z + u_q,z + v_d,z` fitted jointly would control QB and defense
  simultaneously (our residual approach controls QB in a first stage only). Recommended next step.

## Equation C: player target allocation

Proposed: per-zone softmax `S(i,z)` with utility including route exposure, TPRR, QB preference, recent role, redistribution, matchup.

* **Double counting.** Route exposure × TPRR × historical share × QB preference all measure the same thing (how often i is targeted).
  Putting all of them in one utility double-counts unless the coefficients are jointly fitted, and the proposed separate estimation of
  `P(q,z)` and `S(i,z)` is only coherent if `Σ_z P(z) S(i,z)` reproduces i's share.
* **Correction: joint factorisation.** `P(i,z | team) = share_i × aff_i(z)`, then `P(i | z) = P(i,z) / Σ_j P(j,z)` over the **active set
  plus an explicit OTHER bucket**. Under a neutral matchup `Σ_z P(z) P(i|z) = share_i` exactly (unit-tested), so there is one share and one
  zone affinity and nothing is counted twice. `share_i` is a recency-weighted target share whose denominator is team targets in games the
  player **had offensive snaps** (not only games with a target), shrunk toward `POS_TARGET_RATE[pos] × recent snap share`
  (measured 2024–26: WR 0.237, TE 0.168, RB 0.171 team-target share per unit snap share). `aff_i(z)` is shrunk to the position zone profile.
* **Constraints (all unit-tested).** Total targets = team targetable passes; inactive players have zero mass and their zone-specific mass
  flows to the active players who share those zones (role-dependent, not pro rata); OTHER keeps only active-but-unmodeled mass (2% floor),
  so unknown targets are never assigned to known players; no player can be drawn outside the active set.
* **Route participation constraint.** True routes are unavailable; snap share is the proxy, and the optional role exponent η scales share by
  (last-game snap share / ewm snap share)^η. Ablation V4 tests it.
* **Alternatives.** Conditional multinomial logit on player-game rows with competing alternatives is the right estimator once route data
  exist; nested logit (zone then player) is what the factorisation above already is.

## Equation D: completion probability

Proposed: beta-binomial shrinkage per (q,i,z) then a logit adjustment.

* **Problem.** Per (q,i,z) cells are tiny (median cell < 5 targets); shrinkage then a second additive logit layer is a two-step estimator whose
  second step double counts whatever the first already absorbed.
* **Correction.** One hierarchical logit, MAP-fitted: `logit p = a_zone + u_qb + v_receiver + d_defense×depth`, Gaussian priors
  (sd 0.25 / 0.30 / 0.15) = ridge shrinkage, recency weight exp(−age/365d). Unseen players fall back to the zone baseline. Probabilities are
  in (0,1) by construction. Out-of-sample (fit < 2026-09-01, score 2026 to Week 11, 10,547 targets), Brier:

| terms | Brier | log loss |
|---|---|---|
| zone only | 0.20242 | 0.59284 |
| + QB | 0.20238 | 0.59294 |
| + receiver | 0.20202 | 0.59217 |
| + defense × depth | **0.20176** | **0.59145** |

  QB effects add nothing once zone is known (depth is what drives QB completion%); receiver and defense terms each help a little.
* **Two-stage decomposition (FTN 2026).** P(catchable)=0.737, P(cmp | catchable)=0.903, P(cmp | uncatchable)=0.011, drop rate on catchable
  0.054, contested 15.4% with 0.388 completion. So `P(cmp) ≈ P(catchable) × P(catch | catchable)` is accurate (the uncatchable leak is 1%),
  and catchability is where QB accuracy lives. FTN only covers 2025–26, so the two-stage model is a recommended next step, not implemented.
* **Interceptions / throwaways.** Throwaways and spikes have no intended receiver and are excluded from targetable passes (they stay in dropbacks).
  Interceptions are incompletions in this layer.

## Equation E: directional randomness

* **Validity.** Dirichlet-multinomial is the conjugate overdispersed multinomial; it cannot represent zone-to-zone correlation beyond the
  fixed negative Dirichlet covariance, which a logistic-normal can.
* **Fitted.** League φ=317 (MLE on 2025 predictions). Test log-likelihood: multinomial −23,563.8, DM league φ −23,546.7 (+17.1),
  DM per-QB φ (penalised toward league, sd 0.75 on log φ) −23,547.7. **Per-QB concentration does not beat a single league φ out of sample**;
  the spec's "do not give every QB the same randomness" is not supported by 2026 data, so one φ is used. With N≈30 and φ≈317 the variance
  inflation is only (N+φ)/(1+φ) ≈ 1.09: game-level direction is close to multinomial once tendencies are shrunk properly.
* **Game script vs residual randomness.** Script enters through volume (below), so φ is residual randomness conditional on N.

## Equation F: reception randomness

* **Problem.** A player-level Beta(μκ,(1−μ)κ) per game ignores that targets come from zones with very different catch rates
  (L0 0.82 vs M3 0.43) and makes teammates' completions independent.
* **Correction.** Each target is a Bernoulli with its own zone/player/defense probability (so receptions are Poisson-binomial given zones),
  plus a **shared QB-game logit shock** e ~ N(0, σ) on every throw. In-sample the random effects absorb it (dispersion ratio 0.96), so σ is
  estimated out of sample: game completion variance ratio 1.198 ⇒ **σ = 0.175**. Unit test confirms the shock creates positive
  teammate correlation in completion rate.

## Equation G: receiving yardage

* `E[Y|cmp] = E[air|cmp] + E[YAC|cmp]` holds for expectations; it says nothing about the joint tail (deep completions have small YAC,
  screens have negative air and large YAC). Normality is badly wrong (median ≈ 8, right tail to 90+, mass below 0).
* **Correction.** Draw **whole real completed plays** (yards, TD flag, implicitly air/YAC and field position) from the player's own pool for
  that depth band with weight n/(n+25), else the position × zone pool (last 730 days). This preserves the air–YAC dependence, negative yards,
  screens, heavy tails, and goal-line truncation, because each draw is a real play that already stopped at the goal line.
* **Known limitation.** Field position is not linked to a drive engine, so the pool's mix of field positions is the player's historical mix.

## Equation H: explosive plays

* A separate logistic explosive event followed by an independent yardage draw can contradict itself (an "explosive" 6-yard catch).
* **Correction.** Explosive = `yards ≥ 20` (receiving) / `≥ 10` (rushing) on the **same** drawn play (thresholds configurable). Unit-tested.
  Low-volume/high-upside players are handled by the player's own deep-band pool, i.e. an empirical mixture.

## Equation I: defensive impact on the ceiling

* **Neutral counterfactual.** Same QB, same active set, same volume model and margin draws; defense terms removed
  (no direction tilt, no defensive completion effect). Not "league-average defense", which would also change volume.
* **Paired simulation.** Common random numbers: neutral, opportunity-only (tilt) and full matchup runs reuse identical uniforms, so
  ΔP90 and the decomposition `Δmean = Δopportunity + Δcompletion/efficiency` are not Monte Carlo noise (unit test: CRN paired-difference SD
  < 0.8× independent-seed SD). Team-level volume suppression enters through the volume model's defense term in all three runs alike.
* **No artificial caps.** No player is capped by a defensive rank; any shift comes only from fitted terms.

## Equation J: game-script mixture

* **Overlap.** Static labels like "leading", "high-scoring", "QB under pressure" overlap, so `Σ P(S=s) F(y|s)` double counts.
* **Correction.** One latent final margin m ~ Normal(market spread, 13.5), shared by both teams (home m, away −m). Scripts are disjoint bands
  of m (trail ≤ −8, within 7, lead ≥ 8), so the mixture is exact. Volumes are log-linear in m (fitted: pass −0.0036/pt, rush +0.0091/pt,
  2024–26 as-of rates), so pass volume, carries and therefore targets, checkdowns (via zone shares) and red-zone usage move with script.
* **Not modeled.** Script-dependent direction (deeper when trailing), clock management, personnel rotation beyond volume.

## Equation K: rushing

* `E[carries] × E[YPC]` ignores the dependence between volume and efficiency. Here carries per rusher are a Dirichlet-multinomial
  allocation of team designed rushes (QB scrambles separate, kneels excluded), and yards/TD come from whole real rushes (own pool weight
  n/(n+40)). Lanes are reported from charted direction only; no blocking concept or gap responsibility is inferred.

## Equation L: touchdowns

* The independent product `1 − Π(1 − p_j)` assumes opportunities are independent and ignores that teammates compete for the same
  scoring chances.
* **Here.** Receiving and rushing TDs come from the same drawn plays, so player TDs sum to team offensive TDs by construction
  (receipt invariant). **Limitation:** the spatial method has no drive/possession engine, so team TD counts are not constrained by red-zone
  trips. The sim_v7 `mc` method (TDs allocated from team TDs) is the possession-consistent one; sp TD markets stay EXPERIMENTAL.

## Three methods

`engines/sim_v7/engine.py` runs `mc` (parametric Poisson/Beta/Gamma Monte Carlo), `gr` (drive bootstrap from real drives) and
`bias`. **`bias` is `mc` draws pushed through a monotone PIT recalibration map** (README: "same median and M as `mc`"), so it is a
calibration layer, not an independent method. The spatial play-level sampler (`sp`) is genuinely different from both: target-by-target,
zone-structured, empirical whole-play resampling. Methods now verified independently by `pipeline/execution_evidence.py`: `mc`, `gr`, `sp`.
They still share inputs (same pbp, same active lists), so their errors are correlated; stacking weights must be fitted on walk-forward
output of all three on the same games before averaging (not done yet: sp historical outputs exist, mc/gr per-week historical outputs do not).
