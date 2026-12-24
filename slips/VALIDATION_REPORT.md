# Validation Report: 2-Legs-Per-Game Correlated Pod Architecture (Draft PR #357)

> **Research only. Not validated. Not betting advice.** `projection_ready = False`. No production weights touched. Approved books only (FanDuel, DraftKings, Pinnacle, BetMGM). 0 Odds API calls, no network calls.

Branch `research/correlated-2leg-pods-20261221`. This pass also applies Ghost6's vet of commit `3c01d164f`.

## 1. Pass/fail summary

| # | Item | Result |
|---|---|---|
| 1 | Unit & integration tests (`slips/tests`, `betmath/tests`, `tests/test_slip_construction_audit.py`) | PASS: 117 passed, 0 failed (includes 29 new Ghost6 regression tests) |
| 2 | End-to-end Week 14 & Week 15 runs on real approved-book repo lines | RAN, with caveats: no SGP prices exist in the repo (straight-price product proxy); ranking is EV-driven and surfaces longshot/low-line legs |
| 3 | Joint vs independent on sample 5/6/7/8-leg slips | PRODUCED (tables below); all labeled `UNCALIBRATED_PRIOR_ESTIMATE` |
| 4 | Edge-case stress tests | PASS: 37/37 behaved as expected |
| 5 | Walk-forward / held-out check | RAN, leakage-free; samples small |
| 6 | Calibration / empirical metrics | REPORTED with limitations; joint prior did not consistently beat independence on Brier |

## 2. Ghost6 vet fixes (before / after)

| Item | Before (`3c01d164f`) | After |
|---|---|---|
| B1 Passing-yards ban | QB pass yards + WR1 rec yds only got a caution | Any `pass_yards`/`passing_yards`/`alt_passing_yards` leg is rejected with `banned_passing_yards_leg`, in Layer 1 and Layer 2, even with a manual rho |
| B2 Sim spread/ML grading | Spread legs errored (`KeyError 'spread'`) or, with `sim_key=home_margin`, graded home -3.5 as margin >= -3.5 (0.6345 vs true 0.373 on a 2,000-trial synthetic sim); ML used >= so ties counted; away spreads unhandled | New `sim_leg_hits`: home/away perspective, strict cover, pushes and ties not hits, side must be home/away. Exact synthetic checks: home -3.5 = 3/10, away +3.5 = 7/10, home ML 4/10, away ML 4/10, 2 ties to neither |
| B3 5-leg +1 slot | Game line accepted silently | New flag `five_leg_plus_one` (`any` default / `player_prop` / `game_line`); every 5-leg slip carries `OPEN_QUESTION_FOR_RICO`; example now uses a distinct-game single player prop. **Needs Rico's call.** |
| B4 Unsourced rho priors | Bivariate outputs unlabeled | `estimate_label` = `UNCALIBRATED_PRIOR_ESTIMATE` (copula) vs `EMPIRICAL_SIM_TRIALS`; caution notes zone_beater_duo is not in CORRELATED_LEG_RULES.md; empirical phi/lift measured walk-forward below |
| S1 8-leg extras same game | Both extras could share a game and be multiplied as independent | Extras must be in distinct games and not share a pod game; example 8-leg uses SF@LAC total + SEA ML |
| S2 Manual rho override | Conflicts were checked before rho, but untested | Confirmed conflicts always run; regression tests for stack, team-total under, total under, opposing RBs, RB+pass volume, passing-yards ban |
| S3 Favorite + RB label | Any same-team spread/ML + RB rush labeled favorite | Only if spread < 0 (or ML odds < 0); otherwise caution `favorite_rb_not_confirmed` |
| S4 game_id case | `G1` and `g1` treated as different games | `strip().upper()` on PodLeg, MatchupContext, assembler comparisons |
| S5 SGP quote book | SGP price had no book | `sgp_book` required on pricers; `SGPQuote`/tuple/dict with book for candidate builder; missing/unapproved book rejected |

Also fixed during validation: repo market names `receiving_yards`/`rushing_yards` were not recognized by the conflict rules (e.g. same-player stacks). They are now normalized to `rec_yards`/`rush_yards`.

## 3. Week 14 / Week 15 end-to-end

Sources (read-only): Week 14 `research/slip_practice/week14_2026-12-13/prices.json.gz` (captured 2026-12-12 03:11 UTC); Week 15 `pregame/direct_lines/2026_15_*.json` props plus `pregame/packets/2026_15_*/packet.json` game lines. Marginal probabilities are approved-book no-vig prices, not model projections.

**Price limitation:** the repo has no sportsbook SGP prices. Pods are priced at the product of the two straight decimal prices (`PROXY_STRAIGHT_PRODUCT_NOT_SGP_QUOTE`), so correlation-tax ratio = 1.0 by construction. Real SGP prices are usually lower, so EVs below are optimistic.

| Slate | Legs built | Games | Valid pods | Rejected pairs | Archetypes |
|---|---|---|---|---|---|
| Week 14 | 429 | 13 | 351 | 6,643 | shootout_pass_stack 305, favorite_rb_script 46 |
| Week 15 | 584 | 16 | 496 | 9,967 | shootout_pass_stack 418, favorite_rb_script 78 |

Rejection reasons (Week 14): insufficient_positive_correlation 6,643; total under + player over 351; same-player stack 227; opposing game sides 52; opposing RB rush overs 43; opposite sides 13. Week 15: insufficient 9,967; total under + player over 488; same-player stack 314; opposing RB 77; opposing sides 64; opposite sides 16; duplicate 1.

The Zone-Beater Duo cannot be built from repo lines: no QB completions market exists in the Week 14/15 captures.

Top slip per size (price = straight-product proxy; Pj = joint, Pi = independent comparison only):

| Slate | Slip | Pods / extra | Odds | Pj | Pi | Lift | EV joint | EV indep |
|---|---|---|---|---|---|---|---|---|
| W14 | 5 (2+2+1) | Kupp rec o + NYG@SEA total o; Andrews rec o + TB@BAL total o; +1 Saquon Barkley rec o 0.5 | +3114 | 0.04248 | 0.02758 | 1.540 | +0.3650 | -0.1138 |
| W14 | 6 (2+2+2) | Croskey-Merritt rec o + HOU@WAS total o; Kupp pod; Andrews pod | +8459 | 0.01994 | 0.01061 | 1.879 | +0.7063 | -0.0918 |
| W14 | 7 | same 3 pods + BUF ML | +14529 | 0.01133 | 0.00603 | 1.879 | +0.6574 | -0.1178 |
| W14 | 8 | same 3 pods + CLE ML + BUF ML | +23342 | 0.00686 | 0.00365 | 1.879 | +0.6082 | -0.1440 |
| W15 | 5 (2+2+1) | Zavion Thomas rec o + CHI@BUF total o; CJ Daniels rec o + DAL@LA total o; +1 Emmett Johnson rec o 1.5 | +4989 | 0.02834 | 0.01836 | 1.544 | +0.4425 | -0.0658 |
| W15 | 6 (2+2+2) | Zavion Thomas pod; CJ Daniels pod; Oronde Gadsden rec o + SF@LAC total o | +13877 | 0.01275 | 0.00696 | 1.831 | +0.7822 | -0.0268 |
| W15 | 7 | same 3 pods + PIT -2.5 | +26584 | 0.00652 | 0.00356 | 1.831 | +0.7407 | -0.0495 |
| W15 | 8 | Thomas pod; Daniels pod; Hutchinson rec o + JAX@HOU total o; + PIT -2.5 + LAC +9.5 | +48609 | 0.00349 | 0.00175 | 1.997 | +0.6983 | -0.1496 |

Full lists: `slips/validation/W1{4,5}_assembled_slips.csv`, `W1{4,5}_valid_pods.csv`.

**Caveats found in the E2E output (not fixed in this pass):**
- EV ranking favors longshot receptions overs (plus-money) and very low lines (e.g. Barkley receptions over 0.5 at -239). There is no minimum-probability or role filter, so top-ranked pods include backup/low-usage receivers and RB receptions labeled `shootout_pass_stack`.
- `shootout_pass_stack` counts game-total over + any receptions over. Walk-forward evidence below does not support a positive correlation for total over + top pass-catcher receptions over (lift 0.976).
- RB1 role is inferred from the highest rushing-yards line among roster RBs; e.g. Ty Johnson rush over 2.5 was paired as BUF RB1.

## 4. Edge cases

`python3 -m slips.validation_edge_cases`: 37/37 as expected (`slips/validation/edge_case_results.csv`). Covered: 3rd player prop in same game; 7-leg extras spread/ML/total allowed vs player prop rejected; extra total under on pod game; total under + player over; team-total under + same-team player over; opposing RB rush overs; RB rush + own pass volume; same-player stack; passing-yards ban (with and without manual rho); unapproved leg books and SGP books (BetRivers, Circa, bet365, Kalshi, Polymarket); overlapping pod games with different case; negative and insufficient correlation; 5-leg +1 modes.

## 5. Walk-forward empirical check

Script: `python3 -m slips.validation_walkforward`. Prop lines: saved pregame main-line approved-book quotes (`data/odds_history/clean/quotes_props.csv.gz`, 2026 weeks 3-13; week 10 has 1 game, week 14 has 2 games). Outcomes: nflverse pbp 2025 + 2026 weeks 1-14. Roles (team QB, RB1, top pass-catcher) use only prior games. For held-out week W, phi/lift come only from weeks < W. Predicted marginals are prior-week hit rates. Copula trials 2,000. Peak memory 455 MB.

| Pair | Full-sample n | Full lift | Full phi | Held-out n | Brier joint | Brier indep |
|---|---|---|---|---|---|---|
| Zone-Beater proxy: QB completions over (synthetic prior-median line) + top pass-catcher receptions over | 126 | 1.448 | 0.293 | 88 | 0.14973 | 0.13859 |
| Shootout: game total over + top pass-catcher receptions over | 173 | 0.976 | -0.017 | 120 | 0.12226 | 0.12360 |
| Favorite spread cover + RB1 rush yards over | 114 | 1.137 | 0.124 | 77 | 0.19641 | 0.19799 |
| Conflict: total under + top pass-catcher rec yards over | 246 | 0.906 | -0.099 | 193 | 0.18285 | 0.18169 |
| Conflict: RB1 rush over + opposing RB1 rush over | 168 | 0.780 | -0.215 | 128 | 0.17493 | 0.17085 |

Readings:
- The Zone-Beater proxy shows positive correlation in the full sample (lift 1.45), but it uses the top pass-catcher, not a confirmed slot WR, and a synthetic completions line. Walk-forward Brier for the joint prior was worse than independence, driven by held-out weeks 11-13 where the joint hit rate was 0.06, 0.00, 0.00.
- Favorite + RB1 lift 1.137 matches the CORRELATED_LEG_RULES reference (1.117); Brier essentially tied.
- Shootout total-over + receptions shows no positive correlation here, unlike the passing-yards reference (1.235).
- Conflict pairs are negative, supporting their rejection.
- Opposing-RB observations count each game twice (once per team perspective).

**Limitations:** 653 quote player-name rows did not match roster names and were dropped. No historical SGP prices, so no SGP EV or correlation-tax check. No graded historical SGP slips with joint prices exist in `rico_slips/` (leg results exist, but not SGP prices), so slip-level hit rates were not computed. Held-out samples are 77-193 team-games. Nothing here validates the hand-set rho priors.

## 6. Commands

```
python3 -m pytest slips/tests betmath/tests tests/test_slip_construction_audit.py -v
python3 -m slips.validation_e2e_run
python3 -m slips.validation_edge_cases
python3 -m slips.validation_walkforward
python3 -m slips.example_2leg_pods
```
