# SIM V7 extension: routes, coverage, defender encounters, QB defensive response (QDRE)

Research only. `projection_ready` stays false. Nothing merged, deployed, purchased; no production weight, frozen file or
existing engine default changed. Every number below came from a command in the "Reproduce" section, run in a cloud
container on 2026-12-02 (UTC). Branch `claude/project-thread-iiusbi`, built on PR #186 (engines drop IR players, add
returning starters) and PR #187 (board marks reserve players out).

## Status by component

| Component | Status | Evidence |
|---|---|---|
| Shared dropback ledger (pbp + FTN + participation, provenance per field) | IMPLEMENTED, EXECUTED, VERIFIED | `engines/spatial/charting.py`; tests `test_outcomes_*`, `test_unknown_charting_stays_unknown` |
| T1 / QDRE-1 QB heatmaps + response profiles, 210 QBs, L3/L5/L6/L7/L10/season/prior season | EXECUTED, VERIFIED | `profiles/qb_response.csv`, full `qb_zone.csv.gz` in project files |
| T2 receiver profiles (targeted routes, zones, NGS separation/cushion/YAC-OE, catchable/contested, RZ/EZ) | PARTIALLY COMPLETE | routes RUN, alignment and motion per player: BLOCKED (no free source) |
| T3 / QDRE-2 defensive zone vulnerability (opponent-adjusted, shrunk) + tendencies, 32 teams | EXECUTED, VERIFIED | `profiles/def_tendency.csv`, full `def_zone.csv.gz`; slot/outside split BLOCKED |
| T4 defender encounter engine (Eq D) | PARTIALLY COMPLETE | INFERRED only: verified share = 0; sums to 1 with explicit unknown (tested) |
| T5 / QDRE-3 equations | see review below | `qdre_tests/*.json` |
| Eq M pressure (QB + defense) | EXECUTED; kept as descriptive | dev gain significant, eval gain not significant |
| Eq N pressure-conditioned dropback mix | REJECTED BY VALIDATION as a replacement | loses to DOOE Eq D on dev (−0.0021 nats, CI below 0); 50/50 blend promising only (see below) |
| Eq S/H pressure and blitz tilts on target zone | REJECTED BY VALIDATION | blitz −0.0013 (CI below 0), pressure+blitz −0.0017 (CI below 0) on eval |
| Coverage (man/zone) zone tilt | REJECTED BY VALIDATION | component +0.0005 nats (CI touches 0); simulation-level CRPS change ≈0 on dev and eval |
| Eq O / I position allocation vs defense allowed share | REJECTED BY VALIDATION | eval −0.00004 nats |
| T6 / QDRE-5 field dashboard, 8 views + QB and defense panels, PNG/SVG export | EXECUTED | https://claude.ai/artifact/GKkt3uk1xqWRJLCdHsvyGb ; `dashboard/` |
| T7 weather and stadium, all Week 13 games | EXECUTED (first pull) | `weather/weather_w13_*.json`; refresh needed T-24h and T-3h |
| T8 KC–LA case study, 3 independent methods + DOOE at 100,000 trials | EXECUTED, VERIFIED (invariants) | `kc_la/2026_13_KC_LA.case_study.json` |
| T9 CAR–TB replay | EXECUTED | `car_tb/car_tb_replay.json` |
| T10 / QDRE-6 validation and ablation | EXECUTED for every new component | rungs 1–3 cite existing walk-forward results (PR #179/#181/#184) |
| T11 regression tests | EXECUTED: 436 passed, 1 skipped | `test_logs/pytest_engines_pipeline_dashboard.log` |
| Sunday slate | 9 of 13 games READY to re-run after inactives; 4 BLOCKED (no engine feed) | `sunday_readiness.json` |

## Data: what exists, what does not

New, free, legitimate source found: **nflverse `pbp_participation` 2023–2025** (GitHub release `pbp_participation`).
Per play: coverage type (Cover 0/1/2/2-Man/3/4/6/9), man/zone, NGS `was_pressure`, `time_to_throw`, defensive
personnel, offensive formation, players on field, and the **targeted receiver's route**. Committed with provenance
under `data/historical/nflverse/charting/` (plus FTN 2023–2024 and NGS passing). `pbp_participation_2026` returns
HTTP 404 (checked 2026-12-02 10:46Z), so 2026 has no play-level coverage, route or measured pressure.

| Field | 2023–2025 | 2026 |
|---|---|---|
| Target location (side × depth) | measured | measured |
| Targeted route | measured (98.6–99.4% of targets) | unavailable |
| Man/zone, coverage type, shell | measured (99.6–99.9%) | team-level only (Sharp Football, through Dec 1) |
| Pressure | measured (NGS) | proxy only: sack or QB hit |
| Blitz / rushers / box / play action / out of pocket | FTN | FTN (94% of dropbacks) |
| Time to throw | play level (NGS) | weekly NGS average |
| Defensive personnel package | measured | unavailable |
| Routes run (untargeted), alignment slot/outside/inline, motion per player, press/off, spy, time to pressure, blocker matchups, coverage assignments | unavailable anywhere free | unavailable |

Sources tried that failed: NGS site's internal stat API (call refused in this session as unauthorized access, so not
used); PFF grades (404/paywall); FTN site (403); Pro Football Reference (403); NextLevelStats (redirect, no data);
NGS route charts in the repo db (images only, checked in PR #179). Sharp Football's public coverage table was
refreshed with the repo's existing `pregame.coverage_rates` tool (one page, owner-approved use).

## Equation review (independent) and verdicts

Chronological throughout. Development block 2025 weeks 10–18 (choose settings only here). Evaluation block 2026
weeks 4–12, looked at once with dev-chosen settings. Coverage features use **prior-season** charting only (2024 for
2025 games, 2025 for 2026 games). Paired game-level bootstrap, 90% intervals. Gains in nats per item (positive =
better than the baseline).

**A – QB spatial preference.** Already implemented and fitted in PR #179 (Dirichlet posterior, κ=400 league prior).
Not refit. Used as the baseline for every zone test.

**B – Receiver opportunity.** The proposed "routes × conditional target rate" form needs routes run, which do not
exist for 2026. Implemented form stays the PR #179 allocation (targets per player-game share with role
concentration). Flaw in the proposal: summing route × alignment × coverage × zone cells double counts when cells are
not mutually exclusive; any future version must use a single partition.

**C – Joint target allocation.** Already correct in the spatial simulator: every target is assigned to exactly one
player or OTHER, so player targets sum to team targets in every trial (tested; also in the case-study invariants).
Team targets come from the validated volume model, and DOOE's team totals are reported alongside.

**D – Encounter probability.** Rewritten so it can be honest: P(unknown | pos, zone) = 1 − c(pos, zone), where c is
the league share of such targets with a credited pass defender; the remaining mass goes to that defense's active
defenders by their credited share for that position and depth band, shrunk toward their snap mix. Sums to one
exactly. Tacklers are never used. Verified share is 0 everywhere because no free source has assignments. Not used to
move any projection (it cannot be validated without assignment labels).

**E / R – Conditional catch probability.** The existing completion model (zone × QB × receiver × defense,
hierarchical) stays. Catchable/contested flags are post-play and cannot be pregame features; adding them would leak.
A coverage term was tested indirectly through the coverage zone tilt and the simulation ablation (no gain).

**F – Yardage.** Already correct: whole completed plays (air + YAC jointly, negative plays and explosives included)
are resampled from the player's own pool blended with the position × zone pool. No average-yards substitution.

**G – Explosives.** Represented inside F's whole-play sampler, so a separate explosive term would double count. Not
added. Reported per player as P(at least one 20+ catch).

**H / S – Pressure- and blitz-conditioned target location.** Implemented as P(z) ∝ P_A(z) · Σ_s w_s r_s(z), with
league ratios r_s and QB-specific ratios shrunk (k=200, chosen on dev); w from Eq M via Bayes on targets, and the
opponent's shrunk blitz rate. Eval: pressure −0.0007 (CI −0.0022 to +0.0002), blitz −0.0013 (−0.0028 to −0.0003),
both −0.0017 (−0.0039 to −0.0002). **Rejected.** The descriptive splits still show on the dashboard.

**Coverage tilt (Eq O/S with man/zone).** Same form with opponent prior-season man rate, centered at the league rate so
only the opponent's deviation tilts the QB. Component eval +0.00053 (−0.000004 to +0.0011). Simulation ablation
(268 games, 4,000 trials, same uniforms): targets CRPS −0.0004 dev / +0.0001 eval, receiving yards −0.003 dev /
+0.0004 eval, all intervals across zero. **Rejected** (kept as the opt-in `V5_coverage_tilt` variant, off by default).
This agrees with `dashboard/coverage_model.py`, which found the same on the 2025 holdout.

**I – Redistribution / bracket.** No charted bracket coverage exists. The tested statistical version (defense's
allowed position share vs expectation, Eq O) gained nothing (−0.00004). Vacated-target handling stays the PR
#179/#186 census + allocation (absent players' mass is redistributed over the active set, never kept in OTHER).

**J – Touchdowns.** Player receiving TDs reconcile to the simulated team total by construction in sp (tested). The
spatial engine has no drive model; DOOE does (red-zone trips, offensive TDs), and both are reported side by side in
the case study. Forcing sp player TDs to DOOE team TDs is not done: DOOE's known off_td bias (−0.25) would be imported.

**K – Weather.** Only the existing validated rule is kept (sustained wind ≥15 mph: −17 team receiving yards, −1.8 pt
catch rate; PR #183 LOSO backtest). Cold, rest, travel and time zone showed no out-of-sample value there. No new
weather adjustment is applied. Week 13 flags: JAX@CHI and WAS@TEN at 15 mph sustained in the current forecast.

**L – Integrated uncertainty.** Three independent simulation methods are reported side by side with full quantiles
rather than stacked: stacking stays BLOCKED (needs stored per-method quantiles on pre-eval weeks; see DOOE RESULTS).
sim_v7 `bias` is a recalibration of `mc` and is not counted.

**M – Pressure probability.** expit(logit p_L + off effect + def effect), shrunk rates (k=50, 365-day half-life,
QB-level offense, chosen on dev). Dev +0.0036 (CI +0.0017 to +0.0054); eval +0.0009 (−0.0008 to +0.0026); the
defense term adds nothing on eval. Kept as a descriptive matchup number only.

**N – Joint dropback outcome.** P(o) = π P(o | hit, QB) + (1 − π) P(o | clean, QB) over {sack, scramble, throwaway,
pass}, QB rates shrunk to league (k=50). Beats a QB-only mix (eval +0.0008, not significant), **but DOOE Eq D already
models these outcomes** with QB, offense and defense effects. Head-to-head on the same dropbacks (3 classes):
QDRE-N alone is worse on dev (−0.0021, CI −0.0041 to −0.0003) and eval (−0.0009, ns). A 50/50 average is +0.0006
dev (ns) and +0.0012 eval (CI +0.0002 to +0.0022). The blend was not chosen on dev, so it needs one more untouched
block before it can be used. **Not integrated**; DOOE stays the dropback model. The case study shows the new ledger
next to DOOE for comparison only.

**O – Coverage- and pressure-conditioned allocation.** See S and coverage tilt: rejected.

**P – Designed QB runs.** Separate from scrambles in every table (designed = rush attempt by a QB that is not a
scramble or kneel). Simulation of designed QB runs stays in sp/DOOE (already validated in PR #181).

**Q – Scrambles.** Pressure-to-scramble and unpressured scramble rates are in `qb_response.csv`. In simulation,
scrambles come from the engines' own scramble draws only; the new ledger never draws a second scramble count.

**T – Scramble / designed-run yards.** Whole-play resampling in sp and DOOE already; no change.

**U – Pressure-induced drive disruption.** DOOE already carries a disruption shock (sack-rate residual) in its latent
covariance; DOOE's ablations showed defensive terms add nothing out of sample. Not re-implemented.

Integration rules checked by tests: dropback outcomes mutually exclusive and reconciled; sacks and throwaways never
create targets; designed runs separate from scrambles; player targets reconcile to team targets; missing charting
stays unknown; no row on or after the cutoff enters a pregame table.

## Ablation ladder (QDRE-6)

| Rung | Result | Source |
|---|---|---|
| 1 sim_v7 | baseline | PR #179 walk-forward (`sim-v7-spatial-2026-11-30/walkforward_report.json`) |
| 2 sim_v7 + spatial | spatial zones give a small, significant targets CRPS gain | PR #179 RESULTS |
| 3 spatial + DOOE | DOOE V4 beats spatial NegBin volume on team targets and rushing (eval) | PR #181 RESULTS |
| 4 + QDRE | pressure/blitz zone tilts hurt; QDRE dropback model loses to DOOE's; receiver projections unchanged | this PR |
| 5 + route + encounter + coverage | routes: no 2026 data to condition on; encounters: unvalidatable; coverage tilt: CRPS change ≈0 | this PR |

## Thursday case study: Chiefs at Rams (cutoff 2026-12-03, 100,000 trials per method)

Rosters: Puka Nacua (IR) and Davante Adams (IR) out, Kenneth Walker III active (PR #186 roster logic). ESPN injury
report (pulled 2026-12-02): Higbee, Kyren Williams, Kam Curl, Myles Garrett questionable; Coleman Shelton out; KC
Royals questionable. SoFi Stadium, fixed roof. Book lines from the stored FanDuel/DraftKings snapshot in the sim_v7
run. Routes run are not published, so "projected routes" are not given; targets are.

| Player | Tm | Tgt sp | Rec sp | Rec yds sp P05/P25/P50/P75/P95 | mc P50 | gr P50 | DOOE P50 | Line | sp over/under/push | mc over | P(20+ catch) | P(TD) sp | Top inferred encounter |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tyler Higbee | LA | 6.0 | 4.0 | 4/21/39/62/103 | 26 | 25 | 39 | – | – | – | 0.42 | 0.34 | Chamarri Conner 2% (unknown 87%) |
| Konata Mumpfield | LA | 4.6 | 2.5 | 0/14/32/57/104 | 23 | 24 | 31 | 50.5 | 0.30/0.70/0.00 | 0.21 | 0.47 | 0.19 | Nohl Williams 7% (unknown 82%) |
| Travis Kelce | KC | 4.7 | 3.2 | 0/16/33/56/99 | 31 | 45 | 36 | 50.5 | 0.30/0.70/0.00 | 0.27 | 0.39 | 0.22 | Quentin Lake 4% (unknown 86%) |
| Rashee Rice | KC | 4.8 | 3.4 | 0/15/31/54/97 | 37 | 28 | 35 | 46.5 | 0.32/0.68/0.00 | 0.39 | 0.36 | 0.25 | Emmanuel Forbes 4% (unknown 85%) |
| Kyren Williams | LA | 6.1 | 4.5 | 3/15/28/44/77 | 19 | 16 | 28 | 18.5 | 0.69/0.31/0.00 | 0.52 | 0.17 | 0.50 | Drue Tranquill 2% (unknown 93%) |
| Colby Parkinson | LA | 5.0 | 3.6 | 0/14/28/46/80 | 18 | 11 | 28 | – | – | – | 0.25 | 0.31 | Nick Bolton 2% (unknown 88%) |
| Xavier Worthy | KC | 3.9 | 2.3 | 0/8/23/44/86 | 18 | 28 | 25 | 18.5 | 0.56/0.44/0.00 | 0.49 | 0.36 | 0.16 | Emmanuel Forbes 4% (unknown 84%) |
| Tutu Atwell | LA | 3.1 | 1.8 | 0/4/20/43/92 | 9 | 8 | 20 | 12.5 | 0.61/0.39/0.00 | 0.45 | 0.40 | 0.14 | Nohl Williams 7% (unknown 82%) |
| Josh Downs | KC | 3.4 | 2.0 | 0/6/20/39/76 | 23 | 13 | 22 | 33.5 | 0.31/0.69/0.00 | 0.35 | 0.29 | 0.14 | Emmanuel Forbes 4% (unknown 83%) |
| Xavier Smith | LA | 2.6 | 1.6 | 0/0/15/36/76 | 6 | 0 | 15 | – | – | – | 0.32 | 0.12 | Nohl Williams 6% (unknown 83%) |
| Kenneth Walker III | KC | 3.3 | 2.5 | 0/4/14/28/59 | 10 | 9 | 15 | 17.5 | 0.42/0.58/0.00 | 0.35 | 0.20 | 0.41 | Wesley Bailey 1% (unknown 93%) |
| Emmett Johnson | KC | 2.4 | 1.9 | 0/2/12/25/55 | 21 | 28 | 13 | 15.5 | 0.41/0.59/0.00 | 0.59 | 0.14 | 0.29 | Wesley Bailey 1% (unknown 93%) |
| Blake Corum | LA | 2.7 | 1.9 | 0/1/10/22/48 | 10 | 14 | 10 | 14.5 | 0.38/0.62/0.00 | 0.40 | 0.09 | 0.40 | Drue Tranquill 2% (unknown 94%) |
| Noah Gray | KC | 2.1 | 1.5 | 0/0/9/21/47 | 14 | 19 | 11 | 12.5 | 0.41/0.59/0.00 | 0.54 | 0.12 | 0.09 | Quentin Lake 4% (unknown 86%) |
| Cyrus Allen | KC | 1.6 | 0.9 | 0/0/5/20/53 | 9 | 16 | 7 | – | – | – | 0.19 | 0.08 | Emmanuel Forbes 4% (unknown 82%) |
| CJ Daniels | LA | 1.0 | 0.6 | 0/0/0/11/39 | 8 | 0 | 0 | 14.5 | 0.21/0.79/0.00 | 0.38 | 0.11 | 0.05 | Nohl Williams 6% (unknown 83%) |

| Back | Tm | Carries sp | Rush yds sp P05/P25/P50/P75/P95 | mc P50 | gr P50 | DOOE P50 | Line | sp over/under/push |
|---|---|---|---|---|---|---|---|---|
| Ronnie Rivers | LA | 6.6 | 4/14/26/40/70 | 22 | 0 | 19 | – | – |
| Kyren Williams | LA | 11.7 | 14/32/49/69/105 | 33 | 50 | 35 | 38.5 | 0.66/0.34/0.00 |
| Blake Corum | LA | 11.5 | 15/34/53/76/119 | 46 | 73 | 38 | 71.5 | 0.29/0.71/0.00 |
| Kenneth Walker III | KC | 12.3 | 15/34/54/79/129 | 41 | 65 | 46 | 67.5 | 0.35/0.65/0.00 |
| Emmett Johnson | KC | 7.0 | 5/16/27/42/69 | 22 | 40 | 24 | 20.5 | 0.65/0.35/0.00 |

LA Matthew Stafford: matchup hit/sack rate 0.130 (league 0.153); ledger dropbacks P50 35, sacks mean 1.55, throwaways 0.68, scrambles 0.47; reconciles=True

KC Patrick Mahomes: matchup hit/sack rate 0.161 (league 0.153); ledger dropbacks P50 35, sacks mean 1.84, throwaways 1.33, scrambles 2.07; reconciles=True
DOOE LA: dropbacks 37.4, sacks 1.80, scrambles 1.33, targets 33.1, rz_poss 3.04, off_td 2.31, points 21.2
DOOE KC: dropbacks 39.9, sacks 1.94, scrambles 2.32, targets 34.2, rz_poss 3.12, off_td 2.43, points 22.0


Quantile columns for every market (targets, receptions, rec/rush yards, TDs, 20+ catches, P05–P95, all four
methods, exact-line over/under/push for every captured line) are in `kc_la/2026_13_KC_LA.case_study.json`; the
air-yard/YAC pools, targeted routes and zone mixes per player are in the dashboard data.

Reads, research only: the spatial engine is the most generous on Rams pass catchers without Nacua and Adams (Higbee
P50 39 vs mc 26); all methods sit under the books on Kelce, Rice and Mumpfield; the one over that both sp (69%) and
mc (52%) agree on is Kyren Williams receiving yards over 18.5, matching the Thursday breakdown thread. Inferred
encounters are mostly unknown (82–94%): the public data cannot say who covers whom.

## Carolina at Tampa Bay replay (not tuned to the game)

| Player | Actual | sp neutral P50 / P(≥actual) | sp matchup | sp + coverage tilt | sim_v7 mc P50 | gr P50 |
|---|---|---|---|---|---|---|
| Jalen Coker rec yds | 162 | 30 / 0.003 | 29 / 0.003 | 29 / 0.003 | 24 | 25 |
| T. McMillan rec yds | 77 | 49 / 0.252 | 49 / 0.246 | 49 / 0.245 | 52 | 70 |
| Emeka Egbuka rec yds | 74 | 36 / 0.162 | 35 / 0.160 | 35 / 0.159 | 22 | 24 |
| Chuba Hubbard rush yds | 198 | 74 / 0.002 | 74 / 0.002 | 74 / 0.002 | 75 | 87 |
| Bucky Irving rush yds | 144 | 71 / 0.070 | 71 / 0.070 | 71 / 0.070 | 90 | 86 |

No rung would have identified Coker's or Hubbard's games. Diagnostic only: Coker drew 3 of 7 targets at 20+ air
yards (pregame 2026 deep share 17%), and TB's last-6 deep-left and deep-middle cells were the only positive
adjusted cells against WRs, but on 2 and 5 targets. That is too thin to act on, and the encounter layer adds nothing
here. Coker's 2025 targeted routes were 35% outs and 14% posts.

## Known limitations

- 2026 coverage, route and pressure are team-level or proxy only; anything per play in 2026 is unknown.
- Encounters are inferred from credited pass defenders, a biased signal (incompletions dominate).
- Defensive opponent adjustment removes passer and receiver effects; it does not yet adjust for game script.
- Slot/outside splits for defense and receiver alignment are not possible with public data.
- Retractable roofs (ATL, ARI) are unconfirmed until the teams announce.
- Dashboard route shapes are schematic glyphs; only their widths (targeted share) are data.

## Exact blockers

1. Routes run, alignment, coverage assignments, press/off, spy, time to pressure: licensed data (PFF/NGS/FTN).
   Needs a paid feed, which the brief rules out.
2. 2026 play-level coverage and measured pressure: nflverse has not published 2026 participation.
3. Sunday: SF@NYG, PHI@ARI, BUF@NE, DAL@SEA have no engine feed on main yet; earlier notes say sim_v7 stops when
   the board's listed starting QB is excluded. Fix the board QB, then run the commands in `sunday_readiness.json`.
4. Eq L stacking: needs stored per-method quantiles on pre-evaluation weeks (unchanged from PR #181).

## Reproduce

```
pip install pyarrow scipy matplotlib
python -m engines.spatial.charting fetch            # optional: pbp 2023 into pregame/.cache (training only)
python -m engines.spatial.profiles --cutoff 2026-12-03 --season 2026 --out runs/ext/profiles_2026-12-03      # ~90 s
python -m engines.spatial.qdre --out runs/ext/qdre_tests                                                    # ~2 min
QDRE_DOOE=1 python -m engines.spatial.qdre runs/ext/qdre_tests/n_vs_dooe.json                               # ~20 min
python -m engines.spatial.validate run --weeks 2025:10-18 2026:4-12 --n 4000 \
    --variants V3_plus_def_completion V5_coverage_tilt --out runs/ext/validate_cov.parquet                  # ~8 min
python research/sim_v7_ext_2026-12-02/paired_cov.py runs/ext/validate_cov.parquet research/sim_v7_ext_2026-12-02/coverage_tilt_paired.json
python -m engines.sim_v7.cli run --game 2026_13_KC_LA --n 100000 --out runs/ext/kc_la/sim_v7 --cutoff 2026-12-03
python -m engines.spatial.slate --frozen runs/ext/kc_la/sim_v7 --cutoff 2026-12-03 --n 100000 --out runs/ext/kc_la/sp --games 2026_13_KC_LA
PYTHONPATH=. python -m engines.dooe.slate --frozen runs/ext/kc_la/sim_v7 --cutoff 2026-12-03 --n 100000 --out runs/ext/kc_la/dooe --games 2026_13_KC_LA
python -m engines.spatial.case_study --game 2026_13_KC_LA --sim-dir runs/ext/kc_la/sim_v7 --dooe-dir runs/ext/kc_la/dooe --cutoff 2026-12-03 --out runs/ext/kc_la/case
python -m engines.spatial.heatmap_page --profiles runs/ext/profiles_2026-12-03 --case runs/ext/kc_la/case/2026_13_KC_LA.case_study.json --teams KC LA --out runs/ext/dashboard
python -m engines.sim_v7.cli run --game 2026_12_CAR_TB --n 100000 --out runs/ext/car_tb/sim_v7 --cutoff 2026-11-30
python research/sim_v7_ext_2026-12-02/car_tb_replay.py --sim-dir runs/ext/car_tb/sim_v7 --out research/sim_v7_ext_2026-12-02/car_tb
python -m engines.spatial.weather_week --season 2026 --week 13 --out runs/ext/weather/weather_w13_<UTC>.json
python research/sim_v7_ext_2026-12-02/sunday_readiness.py <weather json> research/sim_v7_ext_2026-12-02/sunday_readiness.json
python -m pytest -q engines/spatial/tests engines/dooe/tests engines/sim_v7/tests pipeline/tests dashboard/tests
```

Thursday: re-run the case study and dashboard after the official inactives (~6:45 PM ET) with the same commands.
