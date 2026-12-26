# GHOST6 V5.1: drive-level scenarios, conservation, coaching and mechanism intelligence (2026-12-21)

Football forecasting and market-data research only. Nothing here places or sizes a bet.

## What already existed and was kept

| V5.1 requirement | Existing component (unchanged) |
|---|---|
| P0 possession model, both offenses, clock, 4th downs, specials | `engines/dooe` (snap-by-snap joint sim: field position from fitted kickoff/punt/turnover pools, drive survival from play outcomes, 3rd-down distance, turnovers, coach tempo, fitted 4th-down/FG/punt choice, PAT/2pt, OT). Walk-forward ablations in `runs/dooe_wf/report.json` (latent, defense, personnel, tempo, team vs coach effects). |
| Opportunity allocation | DOOE credits every target/carry to one active player or the OTHER bucket; vacated-share features for injuries/substitutions. |
| Three native methods | `dooe`, spatial `sp` (`engines/spatial/sim.py`), blueprint drive sim `bp` (`sim/pbp_sim.py`). |

What was missing: DOOE kept only summaries, so no scenario could be read from shared realizations, nothing audited
conservation trial by trial, and nothing joined the three methods on the same games with receipts.

## What was built

| Module | What it does |
|---|---|
| `engines/scenarios/trials.py` | Walk-forward trial store: re-uses DOOE walk-forward inputs exactly and keeps every trial of all three methods per game, with an execution receipt per method (code sha256, git head, seed, n, output sha256). `verify_receipts` recomputes hashes from the stored trials. |
| `engines/scenarios/scenarios.py` | Game environments from each shared realization (5 scripts x 3 scoring levels, half-time flip), market tilting (minimum-KL re-weighting of whole trials to a line), sensitivity of any outcome across environments, narrow-assumption flag. |
| `engines/scenarios/conservation.py` | Per-trial identities (targets, carries, attempts, dropbacks, red zone, TDs, 3rd downs) and clock/possession bounds. Routes are stated as not modeled. |
| `engines/scenarios/market.py` | Timestamped sharp line before a given time (Pinnacle first) from `data/odds_history`, with asserts that the snapshot is before both the forecast time and kickoff. |
| `engines/scenarios/validate.py` | Historical replay: calibration, environment log loss, joint outcomes, method disagreement, single-script ablation, market-tilt ablation, conservation, receipts, market timestamp integrity. |
| `engines/scenarios/card.py` | Scenario card for a live game from kept DOOE slate trials (`engines.dooe.slate --keep`). Example: `example_card_2026_12_GB_LA.md`. |
| `engines/scenarios/status.py` | Status register computed from the stored results with a rule fixed in advance; `--persist` appends verdicts to the Ghost6 journal. |
| `engines/coaching/profiles.py` | Documented coaching tendencies as of a date (opening drive, score state, Q3 adjustment, 4th-down go rate, no-huddle, Q4 clock use, rematch, QB change), with n and league baseline. `speculative_intent` is always empty. |
| `engines/coaching/mechanisms.py` | Competitive vs garbage-time target share, explosive dependency, YAC share, red-zone share. Catchable targets, routes, first reads: returned as not measurable. |

## Results (development 2025 wk10-18, 137 games; evaluation 2026 wk4-12, 131 games; 2,000 trials per game)

Paired differences are per game, negative = first method better, 90% bootstrap CI. Market = nflverse near-close.

**Scenario mixture vs a single script (P0):** validated in both blocks.
Team points CRPS: dev -0.22 (CI -0.41 to -0.01), eval -0.41 (-0.59 to -0.24). Players: rush yds -0.30 / -0.36,
carries -0.05 / -0.04, targets -0.008 / -0.006 (all CIs exclude 0); rec yds -0.03 / -0.02 (not proven).

**Market anchoring (tilting whole trials to the line) vs the raw engine:** validated.
Team points CRPS dev -0.45, eval -0.56; raw DOOE projects teams 2.2 to 2.8 points low. Environment log loss dev
-0.078, eval -0.075. Player rec yds CRPS dev -0.036, eval -0.079 (timestamped Pinnacle-first line at kickoff-90 min:
-0.067). Targets, carries, rush yds: no change.

**Against the market itself:** no edge. Tilted DOOE vs a normal around the line: team points +0.009 / +0.007 (CI
spans 0); environments -0.021 (dev, CI excludes 0) and -0.013 (eval, CI spans 0). Raw DOOE, spatial and blueprint
all lose to the market on team points.

**Three native methods, same rows (2026 wk6-12):** rec yds CRPS dooe 13.31, sp 13.38, bp 14.47; rush yds dooe 15.53,
sp 15.78, bp 15.81. Blueprint beats raw DOOE on team points (-0.28) because it reads the spread; it loses on players.
All 268 dooe and sp receipts and all 100 bp receipts verify.

**Method disagreement as an uncertainty signal:** for rush yds the high-disagreement third has larger error in both
blocks (median MAE 24.4 vs 20.5; 24.7 vs 18.1). For rec yds and targets it does not separate.

**Joint outcomes:** shared realizations beat independence for lead-RB yards x team win (Brier 0.2163 vs 0.2218;
0.2113 vs 0.2173). WR1 yards x team targets: worse in 2025 (0.1813 vs 0.1791), better in 2026. Real home and away
scores are slightly positively related after anchoring (PIT rank corr 0.08 / 0.13) while the sim has -0.03 / -0.02:
the engine misses a shared scoring shock. Not fixed here.

**Narrow-assumption flag:** with the a-priori cut (event mostly inside an environment the engine gives under 25%)
it fired once in 8,000+ player events, so it is diagnostic only. The sensitivity span itself is informative: rushing
outcomes swing about 0.35 in probability across scripts, receiving about 0.09.

**Conservation (536,000 trials):** every identity holds in every trial. Realism bounds: possession gap above 3 in 44
trials (0.008%), team plays outside 25-100 in 20 trials. The sim makes uneven possession games (gap 2+) 4.8% of the
time vs 9.3% in real 2024-26 games.

**Market data integrity:** 725,389 pregame prop quotes, 0 stamped at or after kickoff, 0 missing timestamps.

**Coaching profiles (2026 wk4-14 holdout, each week from strictly earlier data):** documented, not predictive. No
coach profile beats the league situational baseline on play-level log loss (opening drive, neutral, trailing,
leading, Q3, 4th-down go, Q4 tempo). Current-season team no-huddle rate does beat it (-0.014 per play, CI excludes 0).
DOOE already carries coach effects in play selection and 4th downs; its own ablation showed coach vs team effects tie.

**Production mechanisms (2026 wk4-14):** competitive-only target share predicts next-game share worse than all-snap
share (+0.001 MAE, CI excludes 0): not promoted. Explosive dependency predicts receiving yards below the trailing mean
(-11.6 yds per unit share controlling for the trailing mean, CI -18.3 to -4.5): a signal over trailing means, not yet
tested against FanDuel lines, so research_only.

## Status (from `python -m engines.scenarios.status`)

validated: scenario mixture + market anchoring (does not beat the market), conservation identities, receipts.
research_only (production weight 0): narrow flag, coaching profiles, production mechanisms, trench/protection
(no 2026 OL participation or pressure by alignment), contextual (rest, travel, officiating, fatigue, injury return
untested here; wind and active sets were validated earlier). Routes: not modeled, no data.

## Leakage and data notes

* Fits use game_date < cutoff (first game date of the week); asserted per week. Blueprint uses avail_ts < kickoff-1 min.
* Active sets come from offensive snaps in the game and the starter is the passer with most attempts, so a mid-game
  QB injury is "known". Same rule as the existing DOOE walk-forward.
* The nflverse line is near-closing. It is a benchmark and the tilt input in the replay; live cards use only lines
  timestamped before the forecast time.

## Reproduce

```bash
python -m engines.scenarios.trials run --weeks 2025:10-18 2026:4-12 --n 2000 --bp-n 400 --out runs/scenarios_wf --procs 3   # ~25 min
python -m engines.scenarios.validate --dir runs/scenarios_wf --out research/ghost6_v51/validation.json            # ~20 s
python -m engines.coaching.profiles holdout --start 2026-09-24 --out research/ghost6_v51/coaching_holdout.json
python -m engines.coaching.mechanisms holdout --out research/ghost6_v51/mechanism_holdout.json
python -m engines.scenarios.status --persist
python -m engines.scenarios.card --trials <keep_dir>/<GAME>.V4_full.npz --game <GAME> --as-of <ISO> --out runs/scenario_cards
python -m pytest engines/scenarios/tests engines/coaching/tests
```
The 105 MB trial store is not committed; its per-week manifests are in `trial_manifests/`.

## Follow-up 2026-12-21: breakout 31/60 test and slip legs

**Breakout** (`engines/scenarios/breakout.py`; same breakout rule and top-10 per week as the 31/60 scoreboard; P(breakout)
counted inside each DOOE trial from that player's catches, yards and TDs; trials tilted to the Pinnacle/FanDuel line
quoted >= 90 min before kickoff in 2026, nflverse near-close in 2025 because no timestamped 2025 game lines exist).
Rule fixed before scoring 2026: the best 2025 config other than the champion is the challenger.

| Config | 2025 wk9-18 /100 | 2026 wk9-14 /60 |
|---|---|---|
| A champion (31/60, reproduced) | 29 | 31 |
| V V5.1 alone (rule's challenger) | **39** | **32** |
| avg(A, V) | 37 | **35** |
| A + V5.1 as a feature | 28 | 30 |

The rule's pick (V5.1 alone) beats 31 by one hit, inside the noise (SD ~3.9). The champion/V5.1 average is ahead
in both seasons (+8/100, +4/60) but was not the pre-registered pick, so weeks 15-18 decide it. Same caveat as
before: active sets come from game snaps (inactives-level knowledge).

**Slip legs** (`engines/scenarios/slips_v51.py`; parlay_reads FanDuel alt ladders 2026 wk8-12, 8,876 rungs, reads
fitted two ways out of sample). Log loss: FanDuel 0.5064, current read 0.5006, V5.1-probability read 0.5002
(diff -0.0004, CI -0.0028 to +0.0019: a tie). The V5.1 read is calibrated within ~2 points. Slips (24 per strategy,
too few to separate): anchor 3-leg 15/24 both; anchor step-up 14/21 current vs 13/24 V5.1; value 2-leg 10/24 vs
13/24; value 3-leg 7/24 vs 12/24. Not proven either way.
