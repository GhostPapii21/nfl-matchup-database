# Daily parlay reads with alt lines (2026-12-05)

Rico's reframe: stop trying to beat every closing line. For each player, the model should pick an **action**:
agree with FanDuel, step down to a safer alt rung, step up to a higher alt over, or take the under. Then measure how
often each action and each slip type actually hits. Research only. No engine defaults changed, and `projection_ready` is untouched.
2026 weeks 13-16 stay lockbox: nothing here is fitted on them.

## Data
- **FanDuel alt-over ladders, 2026 wk8-12: 56 games, 9,082 rungs, 940 player-markets** (receiving + rushing yards).
  - wk8-9: Odds API historical at T-90 min (`data/odds_history/alt_ladders_wk8_9`).
  - **wk10-12 (new): 29 games already sitting in `pregame/direct_lines` git history.** The Actions pull of FanDuel's public
    JSON has saved `alt_receiving_yards` / `alt_rushing_yards` ladders since week 10, on average 2.9 h before kickoff
    (`extract_fd_ladders.py`). **Weekly ladder capture already happens and costs nothing.** Re-run the extractor after each week.
    `MAX_WEEK=16` captures the lockbox weeks for later grading. Do not fit on them.
- Engine chances: walk-forward rows only (sim_v7 mc `runs/simv7_wf/bt26_fresh.parquet`, spatial `runs/spatial_wf/rows_hinge.parquet`).
- Main lines with best over/under prices, wk10-12 (multi-book, `research/book_edge_backtest_2026-12-01`), used for the under check.

## 1. The read (chance a rung clears)
`logit P = a + b*logit(FanDuel break-even) + c*gap`, where gap = (engine median - FanDuel main line) / max(line, 10), capped at ±1.
It is fitted on wk8-9 and scored on wk10-12, then the reverse, so every graded number is out of sample.
Final fit (`read_model.json`, all wk8-12): a = -0.16, b = 0.97, c = 0.47.

| Out-of-sample log loss | |
|---|---|
| FanDuel price as-is | 0.5061 |
| FanDuel minus a flat vig | 0.5021 |
| **Read (FanDuel + our gap)** | **0.5009** |
| Engines alone | 0.5705 |

- **FanDuel overprices every alt-over rung by 3-7 points.** The 30-40% bucket hit 33%, the 70-80% bucket hit 70%, and the
  80-90% bucket hit 79%. This includes the heavy alt-down "safe" rungs.
- **The read is calibrated within about 2 points in every bucket.** A 75% read hits about 74%, a 25% read about 27%
  (`results.json` → `leg_calibration`).
- **Our engines on their own are much worse than FanDuel.** They add a little only when combined with FanDuel's price.

## 2. Actions and how often each one won (`actions.py` → `actions_results.json`)
Rule: **STEP UP** when the engine median is 15%+ above FanDuel's line, **FADE** when it is 15%+ below, otherwise **AGREE**.
Every rung band is graded under every action. "Step down" means taking the line-10 or line-20 alt rung. CIs are 90% game bootstraps.

| Action (player-games) | line-20 | line-10 | main | line+10 | line+20 |
|---|---|---|---|---|---|
| AGREE (~300) | 79% vs 83% priced, −4% | 65% vs 70%, −7% | 52% vs 54%, −3% | 34% vs 37%, −6% | 22% vs 25%, −11% |
| FADE (~490) | 76% vs 83%, **−8%** (CI excl. 0) | 58% vs 70%, **−17%** (CI excl. 0) | 44% vs 52%, **−16%** (CI excl. 0) | 33% vs 36%, −6% | 20% vs 23%, −9% |
| STEP UP (~137) | 86% vs 86%, 0% | 75% vs 73%, +2% | 63% vs 55%, +15% (CI −1..+29%) | 39% vs 35%, +8% | **27% vs 21%, +29%** (CI −5..+66%) |

What this means:
- **AGREE: FanDuel has it right.** Every rung lost a little. Stepping down to a "safe" alt rung does **not** help: those rungs are the most overpriced.
- **FADE: don't play the over, at any rung.** This is the one result with CIs clear of zero. **Unders are not an edge, though.**
  On wk10-12 multi-book main lines, FADE unders went 50%, which is −4 to −5% at the best price (n = 236). FanDuel ladders offer no alt unders.
- **STEP UP: the only action that beat FanDuel's price.** It was positive in both halves (line+20: wk8-9 30% vs 20%, wk10-12 24% vs 21%).
  **But it is almost all small-line players** (main line ≤ 20: backup RBs, TE2s, QB rushing).
  Those 58 player-games hit 29% at line+20 vs 18% priced. For lines 20-50 (28 player-games), step-up **lost**.
  Lines 50+ ("book 60, model 80") had only 9 player-games, too few to say anything. The engines rarely sit 15% over a starter's line, because they run low.
- A tail filter (engine P(line+20) ≥ 30%) was tried first and dropped. It made the step-up results worse. The grid is in `step_up_sensitivity.csv`.

### Which layers moved the STEP UP action (same rule, gap taken from each engine)
| Gap from | line+20 hit vs priced | ROI | main hit vs priced |
|---|---|---|---|
| sim_v7 mc (defense, scramble/blitz, coverage allocation, opportunity) | 24% vs 20% | +19% | 58% vs 55% |
| spatial (zones, coverage tilt, QB direction) | 25% vs 22% | +23% | 51% vs 55% |
| sim_v7 gr (drive resampling) | 23% vs 22% | +13% | 54% vs 54% |
| **mc + spatial blend (board default)** | **27% vs 21%** | **+29%** | **63% vs 55%** |
| mc + spatial + gr | 26% vs 22% | +27% | 60% vs 55% |

Game-context gates on top of the rule were mixed and too small to trust. Implied team total < 24 looked better than ≥ 24, underdog
roughly matched favorite, and dome games looked best (49 player-games, line+20 41% vs 20%), but these are noise-sized splits.
2026 wind/temperature is not in `games.csv`, so weather could not be tested here.
Earlier held-out tests (see memory/RESULTS_EXT) already rejected pressure/blitz tilts and position-vs-defense tilts, and found the
coverage tilt, defensive direction and QB-vs-blitz layers neutral. Nothing in this test changes that. **The blend of the two engines is
what carries the signal. No single matchup layer moved accuracy on its own.**

## 3. Same-game correlation
Residual correlations (actual vs engine PIT, normal scores, 2025 wk10-18 + 2026 wk4-12) are about 0. Two receivers on the same team:
+0.015 / −0.003. Same-team receiver + rusher: −0.04. Opposing rushers: −0.05 to −0.17. Same player rec + rush: +0.06 to +0.16.
Over 10,000 random same-game slips, the copula did not beat independence (Brier 0.2121 vs 0.2119).
**Same-game legs behave like separate games.** FanDuel's SGP pricing assumes correlation and cuts the payout, so an SGP of
these legs usually pays less than the same legs as a normal parlay. QB + his receivers was not testable (no QB ladders here).

## 4. Slip hit rates (`backtest.py` → `results.json`, `slips_graded.csv`)
Six non-overlapping slips per week per strategy, picked by read × payout, graded at FanDuel's prices (parlay = product of legs).

| Strategy | Slips | Read said | FanDuel said | **Hit** | Avg payout | ROI (90% CI) |
|---|---|---|---|---|---|---|
| Anchor 3-leg, STEP UP players' alt-down rungs (read ≥ .75) | 22 | 58% | 58% | **77%** (17) | 1.82x | +33% (+4..+60%) |
| Anchor 3-leg, any player (read ≥ .75) | 24 | 63% | 63% | 71% (17) | 1.71x | +15% (−13..+44%) |
| Same-game 2-leg (read ≥ .60) | 25 | 57% | 55% | 60% (15) | 2.04x | +15% (−19..+51%) |
| Read 2-leg (read ≥ .50) | 24 | 44% | 42% | 46% (11) | 3.08x | 0% |
| Read 3-leg (read ≥ .50) | 24 | 37% | 37% | 38% (9) | 4.99x | −5% |
| STEP UP 2-leg, main lines | 18 | 31% | 30% | 22% (4) | 3.4x | −24% |
| STEP UP 2-leg, line+10 | 24 | 12% | 10% | **0%** (0) | 11.2x | −100% |
| STEP UP 2-leg, line+20 | 24 | 4% | 3% | 4% (1) | 44x | −25% |
| CONTROL: FanDuel's heaviest favorites, 3-leg | 24 | 79% | 84% | 75% (18) | 1.19x | −11% |
| CONTROL: random legs read ≥ .75, 3-leg | 2,400 | 60% | | 56% | | −17% |

- Across 17,000 random slips, joint read probabilities were calibrated: 2-leg said 34% and hit 34-35%; 3-leg said 19% and hit 21%.
- Slip samples are small (18-25 per strategy), so read the CIs. Only the STEP UP-player anchor slip has a CI above zero, and it
  rides on the small-line players. Stacking two longshot step-ups (line+10/+20) multiplies the variance. Singles were the better way to play them.
- Picking FanDuel's heaviest favorites hits 75% but loses 11%. That's the trap the read is meant to avoid.

## Run it on a slate
```
python -m engines.board_feed run --games <G...> --cutoff <game date> --n 50000 --work <w> --out <feed> --skip-dooe   # ~4-5 min/game
python3 research/parlay_reads_2026-12-05/reads.py --feed-dir <feed> --games <G...> --out <dir>                        # reads.csv / reads.json
```
Re-grade weekly: `extract_fd_ladders.py` (bump MAX_WEEK only after the lockbox is opened), `build_legs.py`, `backtest.py`, `actions.py`.
