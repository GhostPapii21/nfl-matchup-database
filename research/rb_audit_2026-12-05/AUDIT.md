# Independent audit of RB-D1 to RB-D8 (NFL-60), 2026-12-05

Research only. `projection_ready` stays **false**. No production path imports anything here, and a test checks that
importing `dashboard/rb_equations.py` pulls in no engine or board module.

## Verdict in one table

| Eq | What it claims | What the data says (out of sample) | Decision |
|---|---|---|---|
| D1 | Player has lane-specific efficiency | Split-half r of lane deviations ≈ 0 (2024 −0.07, 2025 +0.08). Adding lane skill **worsened** carry MSE on dev (+0.27, CI +0.18..+0.35) and eval (+0.18, CI +0.07..+0.28). The repo's `directional()` (k=25) was worst (+0.37 eval). | **Replace** with one overall player effect (k=300) + lane *mix* for description only |
| D2 | Defence has lane-specific vulnerability | Overall defence effect helps a little (eval −0.016 MSE, CI −0.031..−0.001). Lane-specific part hurts (dev +0.17, CI excl 0). | **Modify**: overall, schedule-adjusted, k=1000; drop lane term |
| D3 | Coordinator shifts lanes toward weakness | β selected **0** by lane-choice likelihood; β=0.5 is worse (eval −0.023 nats/carry, CI excl 0). Matches the earlier MAE sweep. | **Remove** β. Keep descriptive lane mix |
| D4 | Contact/YAC interaction | No YAC, broken-tackle or missed-tackle data exists in the repo for any season (nflverse pbp has none; NGS gives season RYOE only). | **Retain disabled** (returns None). Not fitted |
| D5 | Explosive mixture | One 9-bucket multinomial is coherent by construction. Context (field position, box, down/distance) carries most signal; player offset small (+, CI touches 0); defence offset smaller; lane offsets nothing. 53% of 40+ runs are field-capped TDs. | **Modify**: single multinomial + empirical in-bucket draws + goal-line cap |
| D6 | Score-dependent workload | Biggest win. Team RB carries × recency share **renormalised over the active RBs** cut carry MAE by 0.45 (eval, CI −0.59..−0.32) vs W13 average and removed the −3.6 carry bias in role-change games. Spread script added nothing; a market-free power rating did as well as the spread. Share dispersion 3.9× multinomial → Dirichlet κ≈7. | **Retain, simplified** |
| D7 | Early success → more carries | After score/time/down control θ = 0.006 (CI −0.02..0.04); naive θ = 0.074 is the score-differential confound. No log-loss gain in dev or eval. | **Remove** (θ=0) |
| D8 | Joint rush + receiving | Shared-trial identity is correct. Residual corr(rush, rec yds) ≈ 0.04; carry-share vs target-share corr 0.2–0.37 after team volume, but a role-latent copula gave no CRPS gain. | **Retain** shared trial; latent optional (off) |

**Headline:** the compact generative model built from the *surviving* parts (RB-G) beats the current engines on the same
player-games: rushing CRPS 15.40 vs Legacy MC 16.13 (−0.73, CI −1.25..−0.21), vs GR 18.25 (−2.85), vs Spatial 18.14
(−2.65), all on frozen 2026 wk4-12. Almost all of the gain comes from D6 (workload), not from the matchup layers.
**It does not beat FanDuel.** On 2026 wk8-12 rushing ladders FanDuel's implied probability had lower Brier at every rung
(line −20 to +30), and adding RB-G's gap to FanDuel's price made out-of-sample Brier worse (+0.005, CI excl 0).
So RB-G is a better *engine*, not a betting edge on rushing yards.

## Data and protocol

- Carries: nflverse pbp 2024 (repo), 2025 (release download, sha256 in `data_manifest.json`), 2026 wk1-12 (repo,
  pulled 2026-12-01). 31,734 RB designed runs (scrambles, kneels, 2-pt removed), lane missing on 0.06%.
- RB-games: 4,301, built from pbp plus snap counts so **zero-carry appearances are kept** (855 rows) and DNP/inactive
  games are excluded. 2026 snap mapping misses 2.5% of rows with touches.
- FTN charting supplies box count (`n_defense_box`); there is **no** run-concept (zone/gap/power) field, no YBC/YAC, no broken
  or missed tackles, no OL personnel. Those inputs are flagged missing, never imputed.
- Every feature for target week T uses only games with t < T: player = last 13 appearances, defence/offence = last 13
  games, league lane means = current + previous season before T. Defence residuals subtract the opposing rusher's
  prior effect (schedule adjustment).
- **Dev** = 2025 wk10-18 (all selection happens here). **Eval** = 2026 wk4-12, scored once with frozen choices. Note:
  2026 wk4-12 has been looked at by earlier engine work in this project, so it is "previously inspected", not virgin.
  Truly untouched games are 2026 wk13+ (lockbox; nothing here is fit on them).
- CIs are 90% paired bootstraps resampling **games** (`common.boot`).

## Per-equation audit (the 18 items)

### RB-D1 Individual directional rushing efficiency
1. **Intent:** find where a back gains yards and separate his skill from blocking, scheme and opponent.
2. **Correct as written?** No. The formula adds `OL_current(l)` to a residual that already removed `OL_expected`, so the
   OL term enters as level, not as change; and `k(l) ≥ 5` is far below the empirical k.
3. **Math defects:** k=5 floor lets a 6-carry lane move the estimate by half its raw residual. Repo `directional()` shrinks
   lane means to the player's *raw* mean (k=25), never to the league, so small-sample players get no shrinkage at all.
4. **Statistical defects:** lane effects are not identified. Split-half reliability of player lane deviations is
   −0.07 (2024) and +0.08 (2025), CI spanning 0 (`split_half.json`). Variance-component estimates give τ≈0 for lane
   deviations of players, defences and offences alike (`variance_components.json`). The overall player effect has
   τ≈0.27–0.47 yds/carry with k≈170–560 pseudo-carries.
5. **Football assumptions:** "left tackle" in the pbp is the gamebook's landing spot, not the design; a cutback run
   designed inside is charted outside. Lane is partly an *outcome*.
6. **Double counting:** `OL_current` plus a player residual that still contains OL quality (player and OL are confounded:
   most carries come from one line).
7. **Causal/conditioning:** OL and player are not separable without OL personnel or blocking data; offence-level effect
   (τ≈0.27–0.33) absorbs both.
8. **Leakage:** none if computed PIT; the existing ablation's inputs came from board embedding timestamps that were not
   independently verified.
9. **Numerics:** fine once k ≥ 100; division by N+k safe.
10. **Corrected equation:** `Skill_i = Σ_{t∈W13(i)} (y_t − μ_{lane(t)}) / (N_i + k_p)`, `k_p = 300`, with `y` winsorised to
    [−10, 30] for the location estimate (explosiveness is handled in D5). Lane appears only through `μ_lane` and the lane
    mix `w_il` (where he runs).
11. **Variables:** `y_t` carry yards; `μ_l` league mean in lane l from prior games; `N_i` carries in W13 appearances.
12. **Data:** nflverse pbp (`run_location`, `run_gap`), snaps for appearances.
13. **Estimation:** empirical Bayes, k from method of moments, selected on dev MSE (grid 25..1000 → 300).
14. **Missing data:** rookies or <1 appearance → effect 0 (league).
15. **Order:** after workload (D6), inside the carry outcome model (D5) as the player offset.
16. **Regression tests:** `eb_effect` rejects negative exposure / NaN; lane weights must sum to 1.
17. **Acceptance:** carry-level MSE vs league-only, game-clustered CI; done (player effect −0.02 eval, CI touches 0).
18. **Decision: REPLACE** lane-skill with overall skill. Keep lane share as a descriptive board field.

### RB-D2 Defensive directional vulnerability
1. **Intent:** where a defence is truly weak, after schedule.
2. **Correct?** The "don't subtract baseline twice" rule is right; the lane resolution is not supported.
3. **Math defects:** none beyond k; `defensive_residual` uses a free k with no prior.
4. **Statistical:** lane deviation split-half −0.04 / −0.01; adding lane term worsened dev MSE (+0.17, CI +0.03..+0.30).
   Overall defence τ≈0.14–0.25 yds/carry, k≈600–1900. Defence 10+ rate τ≈0.011–0.015; 20+ rate τ≈0–0.004 (barely real).
5. **Football:** a defence "bad at left end" over 13 games is ~25 carries; one 60-yard run moves the lane mean 2.4 yds.
6. **Double counting:** if D1 player lane skill and D2 lane vulnerability both use the same carries (an opponent's
   carries are someone else's player carries), errors correlate.
7. **Conditioning:** schedule handled by subtracting each opposing rusher's prior effect (`r2` in `carry_features.py`).
   Box count and personnel enter D5 as context, not as defence traits.
8. **Leakage:** defence window strictly before T.
9. **Numerics:** fine.
10. **Corrected:** `V_d = Σ_{t∈last13(d)} (y_t − μ_lane − Skill_rusher(t)) / (N_d + 1000)`, additive on the YPC scale,
    and as logit offsets for 10+ and stuff rates in D5 (k=300).
11. **Variables:** `Skill_rusher` = rusher's shrunk effect from all his prior carries (k=300).
12. **Data:** pbp; FTN box count as D5 context.
13. **Estimation:** EB, k selected on dev (100..3000 → 1000).
14. **Missing:** new defence season start → previous season games fill the 13-game window.
15. **Order:** with D1 inside D5.
16. **Tests:** `matchup_ypc` asserts conserved lane weights; prior mean 0.
17. **Acceptance:** eval −0.016 MSE (CI −0.031..−0.001). Small but real.
18. **Decision: MODIFY** to overall, schedule-adjusted defence effect; drop the lane term and "one weak lane" claims.
    "Suppresses overall but weak in one lane" is not detectable with current data.

### RB-D3 Coaching adaptation and directional redistribution
1. **Intent:** does the OC steer runs toward the opponent's weak lane.
2. **Correct?** The softmax and the two Δ formulas are algebraically fine and conserve weights.
3. **Math:** `coaching_shift(static_already_applied=True)` multiplies the *baseline* weights by full matched efficiency,
   which is correct; but it requires a V that has signal.
4. **Statistical:** β fitted by multinomial likelihood on 6,197 dev carries: β=0 best (grid −0.5..1.0). β=0.5 costs
   0.026 nats/carry (dev) and 0.023 (eval), CI excl 0. Fitting β by final-yard MAE (old experiment) is the wrong target and
   reached the same answer by luck. A different signal, the lane mix *opponents* used against this defence (γ=0.25),
   helps lane prediction slightly (eval +0.005 nats, CI +0.003..+0.006) but cannot help yards because lane efficiency
   is not predictive.
5. **Football:** coaches react to fronts and leverage at the snap, not to season lane residuals.
6. **Double count:** "static matchup + coaching shift" both use V.
7. **Conditioning:** no per-OC fits: ~400 carries per team-season cannot support coordinator-specific β.
8. **Leakage:** none.
9. **Numerics:** max-subtraction in softmax present; fine.
10. **Corrected:** `w_il ∝ (n_il + 50·s_ol) · (s_dl^faced / s_l)^γ`, γ ∈ {0, 0.25}; no β.
11–14. Data pbp; estimation multinomial likelihood; missing → offence mix.
15. **Order:** descriptive only; feeds the board, not yards.
16. **Tests:** `lane_mix` sums to 1, rejects negatives.
17. **Acceptance:** lane-choice log loss vs offence-mix baseline (done).
18. **Decision: REMOVE** the vulnerability-chasing β; keep a descriptive lane mix.

### RB-D4 Contact ability × tackling
1. **Intent:** YAC-heavy backs vs poor tackling defences.
2–3. Log-ratio form fails at YAC ≤ 0 (correctly masked to None in `contact_yac`). Positive-part interaction is a hard-coded
   prior that cannot be fitted.
4. **Statistical:** **no data**. nflverse has no YBC/YAC or broken tackles; NGS gives season-level RYOE only; PFF recap
   captures (2026 wk1-8) are text pages, not per-player contact tables. Nothing to fit.
5–7. Contact yardage overlaps explosive yards (most 20+ runs are YAC); adding it to D5 would double count.
8. Leakage risk if anyone back-fills season-end PFF numbers.
10. **Corrected (when data exists):** two-stage, `P(MTF on carry)` logit with player and defence offsets, then
    `E[extra yards | MTF]`, both as *offsets inside the D5 bucket model*, never added to YPC afterwards.
12. Requires licensed PFF/SIS per-carry contact data with timestamps.
14. **Missing:** return None and flag `contact_data_missing`.
18. **Decision: RETAIN DISABLED.** NGS weekly RYOE/att could serve as a skill prior (2022–2026 wk9 available); not yet tested.

### RB-D5 Explosive rushing mixture
1. **Intent:** realistic tails per carry.
2. **Correct?** Monotone exceedance → buckets is right; independently fitted thresholds can cross (current code rejects
   them, which leaves no estimate).
3. **Math:** expected yards from bucket means then "sample bucket means" understates variance; must draw in-bucket values.
4. **Statistical:** fitted one multinomial (9 buckets: <0, 0, 1-3, 4-6, 7-9, 10-14, 15-19, 20-39, 40+). Out of sample
   log loss per carry, eval: marginal 1.695, **context 1.658**, +player 1.657 (Δ −0.0013, CI −0.003..+0.0004),
   +player+defence 1.658, +lane offsets 1.658. Brier(10+) improves 0.0001 with defence (CI just touches 0).
   Player 10+ rate τ≈0.014–0.02 per carry (k≈240–490): real but small; player 20+ τ≈0.006–0.008.
5. **Football:** field position dominates the tail: 53.5% of 40+ runs ended in the end zone (cap binds).
6. **Double count:** an explosive add-on on top of a YPC that already contains explosives; D4 contact inside the tail.
7. **Conditioning:** box count, down/distance, yard line, shotgun, late-game score are context, not ability.
8. **Leakage:** none.
9. **Numerics:** softmax with max-subtraction; in-bucket values empirical, capped at yards to goal.
10. **Corrected:** `P(b | x) = softmax(α_b + γ_b'·context + δ_b·[player 10+, stuff, mean offsets] + η_b·[defence offsets])`;
    yards = empirical draw from bucket b, `min(y, yards_to_goal)`. 40+ bucket keeps the observed tail (mean 54.7).
11–13. Context from pbp/FTN; multinomial logistic, refit each season block; L2 C=1.
14. **Missing box count** → `box_na` indicator.
15. **Order:** per carry, after workload.
16. **Tests:** buckets sum to 1, exceedance monotone, overflow-safe softmax, goal-line cap.
17. **Acceptance:** log loss and Brier(10+/20+) vs context-only; done.
18. **Decision: MODIFY** to the single multinomial. The 1–3 / 4–6 / 7–9 split is kept (it carries stuff/short-yardage signal).

### RB-D6 Score-dependent opportunities
1. **Intent:** carries from team volume, script and teammates.
2. **Correct?** The conservation logic (RB budget after QB/WR runs, Dirichlet-multinomial, inactive = 0) is right.
3. **Math:** `workload()` multiplies state plays × run rate × share without conservation; fine as expectation only.
4. **Statistical (eval 2026 wk4-12, 759 RB-games):** carries MAE: W13 avg 3.48, L5 3.32, team×raw share 3.24,
   **team×active-renormalised share 3.03** (−0.45 vs W13, CI −0.59..−0.32). Role-change games (lead back absent, n=89):
   W13 avg bias −3.6 carries; active renormalisation bias +0.2. Adding script: spread −0.015 MAE, market-free power rating
   −0.028; neither significant. Observed share variance is 3.9× multinomial → κ≈7.
5. **Football:** blowout replacement and four-minute offense exist but are second order next to "who is active".
6. **Double count:** spread-based script plus a team-volume prior that already reflects team quality.
7. **Market dependence:** spread adds nothing over a market-free strength proxy; use the market-free version by default.
8. **Leakage:** the active set must come from the official inactive list. In the backtest it was the set of RBs who
   played (≈ actives); a small optimistic bias from in-game injuries remains.
9. **Numerics:** Dirichlet with κ·s, s≥0.01.
10. **Corrected:** `B ~ NB(mean = μ_team, var/mean = 1.9)`, `s = active_shares(recency_share(W13 shares, half-life 3))`,
    `π ~ Dirichlet(7·s)`, `carries ~ Multinomial(B, π)`. Pass/rush/sack consistency stays with the parent team engine (DOOE).
11–13. μ_team = team's last-13 RB-carry mean (or DOOE team rushes minus QB/WR runs). κ by method of moments on dev.
14. **Missing:** a new back with no history gets share 0.05 before renormalisation; flag `NO_HISTORY`.
15. **Order:** first, before any efficiency.
16. **Tests:** `Σ carries = budget`, inactive = 0, deterministic seed.
17. **Acceptance:** done (above). HMM/role states: not justified yet; κ already absorbs rotation noise.
18. **Decision: RETAIN, simplified.** Highest-value fix in the audit.

### RB-D7 Early-game coaching response
1. **Intent:** feed the hot back.
2. **Correct?** Within-trial mechanics are sound; the coefficient is not supported.
4. **Statistical:** play-level logit of post-Q1 run calls (12.8k dev plays) with score, score², 4th-quarter lead/trail,
   time, down, distance, field position, team pregame run rate and Q1 run rate: θ = 0.006 per SD of Q1 RB efficiency
   (bootstrap CI −0.020..0.040). Without score controls θ = 0.074 → **the original form was measuring the score
   differential that success creates.** Out-of-sample log-loss change: dev +0.00003 (CI −0.00003..+0.00008), eval −0.00004 (CI −0.00008..0.00000): nothing.
   Player level: lead back's post-Q1 share rises 0.014 per SD of his Q1 residual (n=1,137), tiny.
6. **Double count:** with D6 script (score) already in the trial, θ would count success twice.
8. **Leakage:** pregame must use simulated Q1; live use only observed stats timestamped before the trigger (guard exists).
10. **Corrected:** θ = 0, player response 0. Keep `triggered_response` provenance guard for live mode research.
18. **Decision: REMOVE** from pregame. Revisit only with live play-calling data.

### RB-D8 Joint rushing and receiving
1. **Intent:** combined yards from one trajectory.
2. **Correct?** Yes: same-trial identity (`joint_yards` requires the 6-part key) is the right contract.
4. **Statistical:** residual corr(rush yds, rec yds) 0.03–0.04; after team volume and final margin 0.07–0.17;
   carry-share vs target-share 0.20–0.37 → a "role" latent exists. Adding it as a copula (ρ=0.3) gave no CRPS gain on
   rush or combined (dev −0.02, eval −0.04 vs G1, CIs span 0).
5. **Football:** passing-down backs and early-down backs differ; game script effects mostly cancel for a single back.
10. **Corrected:** target budget `T ~ Poisson(μ_RB targets)`, `π_t ~ Dirichlet(7·s_t)` on the same active set,
    yards per target from the league RB distribution scaled by the back's shrunk yds/target (k=60 targets);
    `Combined = Rush + Rec` summed per trial. Optional ρ for role latent, default 0.
16. **Tests:** combined equals rush+rec per trial; target conservation; inactive targets 0; mixed game IDs rejected.
18. **Decision: RETAIN** shared-trial design; skip the latent until a combined-market test shows value.

## A. Revised specification (V3)
For player i on team o vs defence d, trial m:
1. `B_m ~ NB(μ_o, 1.9·μ_o)` team RB carries (μ_o from team last-13 or DOOE).
2. `s_i = active_shares(recency_share(W13 shares, h=3))`; `π_m ~ Dirichlet(7 s)`; `C_im ~ Multinomial(B_m, π_m)`.
3. For each carry: `b ~ softmax(α + γ·context + δ·player offsets(k=300) + η·defence offsets(k=300))`,
   `y ~ Empirical(b)`, `y ← min(y, yards to goal)`.
4. `R_im = Σ y`. Targets: `Tt_m ~ Poisson(μ_o^t)`, `τ_m ~ Dirichlet(7 s^t)`, `T_im ~ Multinomial(Tt_m, τ_m)`, rec yards from
   the per-target distribution × player scale. `Combined_im = R_im + Rec_im`.
5. Lane mix is reported, never used for yards. β=0, θ=0, contact disabled.

## B. Additional equations
- **B1 Team volume** belongs to DOOE (already validated in this project), not to RB code. RB-G should read DOOE team rushes.
- **B2 Role-state detector** (`market_flags`): PROMOTION when active-renormalised share / W13 share ≥ 1.3, DEMOTION ≤ 0.77.
  On wk8-12 FanDuel mains, backups promoted to starter went 5/13 over at the main line (FanDuel already prices it).
- **B3 NGS RYOE prior** for D1/D4 (untested; data 2022–2026 wk9).
- **B4 Game efficiency latent** (σ=0.25 on bucket logits): slightly better tail coverage (80% interval 0.825 vs 0.810),
  CRPS gain not significant. Keep as an option.
- Not supported by data today: OL continuity, concept-level adaptation, fatigue, archetype-specific suppression.
  Archetype × defence for receivers was tested in this project and was weak; nothing suggests RBs differ.

## C. Master generative model (no double counting)
Order: active set → team volume (DOOE) → RB budget → shares → carries → per-carry bucket (context + player + defence,
once) → yards (capped) → targets → receiving → combined. Each football effect enters exactly once:
volume only through B, role only through s, ability only through δ, opponent only through η, field position only through
context and the cap. There is no "historical yards + bonus" stacking anywhere.

## D. Code
`dashboard/rb_equations.py` V3 block: `FITTED`, `PROJECTION_READY=False`, `eb_effect`, `matchup_ypc`, `lane_mix`,
`bucket_probs_from_logits`, `exceedance`, `sample_carry_yards`, `active_shares`, `recency_share`, `simulate_rb_game`,
`threshold_probs` (push-aware, +10/+20/+30), `market_flags`. Tests: `dashboard/tests/test_rb_equations_v3.py`
(11 tests, plus the 14 existing). The backtest implementation is `research/rb_audit_2026-12-05/rbsim.py`.

## E. Chronological validation architecture
Expanding window; feature cutoff = start of target week; dev = 2025 wk10-18; eval = 2026 wk4-12 scored once;
lockbox = 2026 wk13-18 (grade each week as it completes, no refits). Market tests only on archived pregame snapshots
(FanDuel ladders ~3 h pre-KO, multi-book mains). Re-run: `python3 build.py && python3 carry_features.py &&
python3 carry_models.py && python3 game_tests.py && python3 rbsim.py 2000 dev && python3 rbsim.py 2000 eval &&
python3 compare.py` (≈6 min, 4 cores).

## F. Engine integration (not done, by design)
- **Legacy MC (sim_v7 `mc`)**: replace its RB share step with `active_shares` + Dirichlet κ=7 and its per-carry YPC with the
  bucket sampler; keep its team volume. This is where the measured gain lives (MC is −3.2 yds biased on 2026 rushers).
- **GR**: same share fix; GR is 6.5 yds low and has the known absent-player bug. Fix that first.
- **Spatial**: its rushing output is 13.5 yds low on RBs (mean); swap in RB-G rushing rather than tune zones.
- Wire behind a flag, run the walk-forward, compare with `compare.py`, then ask Rico before any default changes.

## G. Acceptance criteria and safeguards
To set `projection_ready=true` for RB rushing, all of:
1. Eval CRPS better than current Legacy MC with CI excluding 0 (**met**: −0.73, CI −1.25..−0.21).
2. Mean bias within ±2 yds (**met** eval +1.5) and 80% interval coverage 0.78–0.82 (**met** 0.81).
3. Threshold Brier at 60/80/100/125/150 not worse than MC with CI (**met**; 40/60 better, others tied).
4. Calibration within 3 points in every probability decile on **lockbox** 2026 wk13+ (not yet: no lockbox games).
5. Ladder Brier not worse than FanDuel implied minus vig (**not met**: FanDuel better at all rungs, CI excl 0).
6. Engine integration walk-forward reproduces 1–3 (not done).
Safeguards are in code: weights sum to 1, buckets sum to 1, Σcarries = budget, Σtargets = budget, inactive = 0,
combined = rush + rec, finite inputs, game-identity check, seeded determinism, push handling, import side-effect test.
**Therefore projection_ready stays false.**

## H. What can be done before Sunday Dec 6
1. **Done:** use RB-G as a read input, not a bet trigger: `week13/rbg_week13_pre_inactives.csv` (pre-inactives).
2. **Sunday ~90 min pre-KO:** `python3 week13.py --inactive <ids>` to renormalise shares on official inactives (≈10 s).
   This is the step with proven value (role changes).
3. Use flags: PROMOTION backs and lead backs whose teammate is out; treat "season average far above line" as a
   question, not an over (it hit 45% on FanDuel mains).
4. Do **not** add lane, coaching, early-response or contact adjustments to any Sunday read.
5. After Sunday: grade `week13/` vs actuals, then start the MC share-step swap behind a flag (F).

## Earlier results this replaces
The 49-observation and Week-12 directional results (`directional_price_ablation.json`, `coaching_direction_ablation.json`)
are superseded. On 6,197 dev and 5,891 eval carries the directional adjustment they used makes carry error **worse**;
their small MAE improvements were noise at n=49 and n=11.

## Metrics not computed
Calibration slope/intercept and breakout precision/recall by archetype/scheme tier were not computed; splits by tier were
not run because the main effects were null. CRPS, MAE, bias, coverage, Brier at seven thresholds and ladder rungs, and
log loss were.

## Addendum: V3 inside Legacy MC behind a flag (Rico approved, 2026-12-05)
`engines/sim_v7/engine.py`: `RB_V3` (env `SIMV7_RB_V3=1`), **default off**. When on, MC only: RB/FB carry shares are
recency-weighted (half-life 3 appearances), renormalised over the rushers in the context, and drawn jointly from
Dirichlet(κ=7); RB/FB yards per carry come from 9 buckets (player counts shrunk to league with k=300, real league
in-bucket yards, so the 40+ pool keeps the real field-capped tail), times the existing defence and game-efficiency
factors. Flag off reproduces the current engine draw for draw (checked against HEAD). Tests:
`engines/sim_v7/tests/test_rb_v3_flag.py`. Backtest: `mc_flag_backtest.py` + `mc_flag_score.py` → `mc_flag_results.json`.

Arms on identical seeds (inactive RBs = modelled backs with no offensive snap, passed via `team_context(exclude=)`):

| Rushing yds, RB-games | base (today) | base + inactives excluded | + RB_V3 flag |
|---|---|---|---|
| Dev 2025 wk10-18 (636) CRPS | 15.76 | 15.51 | 15.53 |
| Eval 2026 wk4-12 (563) CRPS | 16.21 | 16.02 | 15.98 |
| Eval carries bias / MAE | −1.18 / 3.92 | +0.29 / 3.81 | +0.92 / 3.91 |
| Eval P(100+) said vs hit 9.6% | 7.7% | 10.3% | 12.3% |

- **Flag effect** (flag − inactives-excluded): dev CRPS +0.02 (CI −0.15..+0.21), eval −0.05 (CI −0.35..+0.21).
  Carries MAE gets worse (+0.09 dev, +0.10 eval, CIs exclude 0) and 100+ tails become too fat. **No gain.**
- A "keep the engine's RB mass" variant was worse on dev (CRPS +0.15) and is off.
- **What helps MC is passing the inactive list** (`exclude=`): CRPS −0.25 dev / −0.18 eval (CIs touch 0), and it
  removes the carry under-projection (−1.18 → +0.29). The engine already supports this, so Sunday runs should always
  pass inactives.
- Why RB-G still beats MC (−0.73 CRPS) is therefore not the share or bucket step. MC's remaining gap is in team rush
  volume (MC's RA from the market-implied margin) and a ~3% high YPC (4.37–4.39 vs 4.21 actual on eval). That is the
  next thing to test, not this flag.
- Recommendation: leave `RB_V3` off. projection_ready stays false.
