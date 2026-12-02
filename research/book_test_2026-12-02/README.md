# Real pregame book lines vs the models, 2026 — EXPLORATORY (Rico t565u, 2026-12-02)

**EXPLORATORY.** 2026 weeks 4-12 were already viewed by earlier PRs. ≤ 30 games; every subset is small-n
(tier/position cuts are smaller still). Research only: nothing here changes the board, `projection_ready`, or betting rules.
No Odds API pulls; stored data only.

## 1. Inventory
| Source | Weeks | Games | Props |
|---|---|---|---|
| Main lines (`pregame/direct_lines` + `pregame/grok_lines`, last git commit before kickoff, rows retrieved before kickoff; median-across-books no-vig line; best Over/Under price at that line) | 10–12 (wk10: 1, wk11: 13, wk12: 16) | **30** | rec yds 415, receptions 376, rush yds 193 (984) |
| FanDuel alt-over ladders, T−90 min (`data/odds_history/alt_ladders_wk8_9`) | 8–9 | 29 | 4,686 rungs (rec 3,268 / rush 1,418) |

- All 984 main-line snapshots are before kickoff (lead 35.5 min to 86.7 h; median 6 books per line). Real prices exist
  for every row, so no −110 assumption was needed for the no-vig number (a −110 ROI is shown as a sensitivity check).
- Scored after matching to point-in-time model rows: **rec yds 268, receptions 250, rush yds 97, across 28 games**. Two games
  drop out because the walk-forward engine file has no rows for them: 2026_12_CAR_TB (MNF) and 2026_12_LV_CLE. 197 props had no
  resolvable player id (e.g. "amon", "zonovan knight", or the player was not in the engine's game rows). 172 more had no
  engine row (proxy < 10.5, or non-RB rush). There were 0 pushes.
- **No inputs after kickoff:** sim_v7 mc is walk-forward (`bt26_fresh`, cutoff = first game date of the week).
  W_vol and X_script come from round-1 frozen code/config, rebuilt with `run_wx.py build --block explore`; their state
  uses weeks < week only. Tiers use 2026 weeks < week only. No refit.
- **Frozen blend:** the QDRE-N+DOOE freeze starts at Week 13, so it is **not applicable** to these games. The stored
  spatial `sp` P(over) is shown as a reference instead.

## 2. P(over main line) vs the book's no-vig (Δ = model − book; lower is better; 90% game-bootstrap CI, B=2000, seed 7)
| Market (n / games) | Over hit | Book Brier | mc Brier Δ | W_vol/X_script Brier Δ | sp Brier Δ | mc mean P / hit−pred | eq mean P / hit−pred |
|---|---|---|---|---|---|---|---|
| Rec yds (268/28) | .489 | .2502 | +.0064 [−.006,+.019] | +.0010 [−.009,+.010] | +.0019 [−.009,+.012] | .423 / +.066 [+.009,+.121] | .490 / −.001 [−.061,+.056] |
| Receptions (250/28) | .460 | .2435 | **+.0165 [+.001,+.034]** | +.0078 [−.003,+.019] | – | .395 / +.065 [+.018,+.114] | .469 / −.009 [−.060,+.042] |
| Rush yds (97/28) | .536 | .2501 | +.0119 [−.014,+.039] | +.0125 [−.010,+.034] | +.0073 [−.026,+.041] | .446 / +.091 [+.008,+.171] | .510 / +.026 [−.058,+.106] |

Log-loss Δ has the same sign everywhere (see `results_book_test.json`). **No model beats the book in any market.** W_vol
is closest to the book. mc runs low (over-hit minus predicted is about +7 to +9 pts).

Calibration buckets (predicted → actual): rec yds W_vol .45→.49 (n110), .54→.45 (n89), .64→.69 (n32). mc .26→.50 (n26),
.35→.45 (n80). The book has only 2 buckets (.49→.52, .50→.48). Full tables are in the JSON.

## 3. P(line+10/+20/+30) (no book price at these points: model vs outcome)
| Market | k | Actual | mc pred (hit−pred CI) | eq pred (hit−pred CI) | eq−mc LL Δ |
|---|---|---|---|---|---|
| Rec yds (268) | +10 | .347 | .301 (+.046 [−.003,+.090]) | .354 (−.007 [−.055,+.037]) | −.007 [−.026,+.012] |
| | **+20** | **.243** | .212 (+.030 [−.014,+.072]) | .249 (−.007 [−.048,+.034]) | −.005 [−.025,+.015] |
| | +30 | .164 | .149 | .174 | −.003 [−.018,+.011] |
| Rush yds (97) | +10 | .392 | .320 (+.072 [−.018,+.159]) | .386 (+.006 [−.081,+.089]) | −.007 [−.065,+.046] |
| | **+20** | **.299** | .224 (+.075 [−.012,+.166]) | .287 (+.013 [−.069,+.097]) | −.025 [−.097,+.039] |
| | +30 | .196 | .154 | .211 | −.044 [−.129,+.027] |

Calibration slopes are well below 1 for both models (rec +20: mc .48, eq .55; rush +20: mc .29, eq .33), so the models'
spread across players is too wide.

## 4. By tier (rule-based, pre-game) and position: Brier Δ vs the book, plus line+20 actual vs predicted
| Subset | n/g | mc Δ | eq Δ | L+20 actual / mc / eq |
|---|---|---|---|---|
| Rec A | 26/16 ⚠ | +.039 [−.001,+.078] | −.014 [−.041,+.013] | .42 / .27 / .33 |
| Rec B | 60/26 ⚠ | +.015 [−.012,+.048] | +.009 [−.015,+.029] | .28 / .22 / .27 |
| Rec C | 182/28 | −.001 [−.013,+.010] | +.001 [−.010,+.011] | .20 / .20 / .23 |
| Rush A | 10/10 ⚠ | −.053 [−.100,−.000] | −.035 [−.083,+.013] | .60 / .36 / .40 |
| Rush B | 28/20 ⚠ | +.001 [−.045,+.050] | +.013 [−.025,+.057] | .32 / .23 / .34 |
| Rush C | 59/25 ⚠ | +.028 [−.011,+.064] | +.020 [−.010,+.051] | .24 / .20 / .24 |
| Rec WR | 153/28 | +.010 [−.007,+.028] | −.000 [−.013,+.012] | .29 / .23 / .27 |
| Rec TE | 68/27 | +.002 [−.020,+.024] | +.007 [−.007,+.022] | .19 / .20 / .24 |
| Rec RB | 47/28 ⚠ | +.001 [−.030,+.034] | −.004 [−.019,+.011] | .15 / .17 / .19 |
| Receptions RB | 45/28 ⚠ | **+.058 [+.025,+.089]** | +.024 [−.006,+.052] | – |

⚠ = fewer than 60 props or 30 games. Tier A rush (n=10) is too small to read.

## 5. Flat 1-unit ROI, edge vs no-vig (best available price at the line; −110 sensitivity in JSON)
| Market | Model | ≥3%: bets (O/U), ROI [90% CI] | ≥5%: bets (O/U), ROI [90% CI] |
|---|---|---|---|
| Rec yds | mc | 225 (37/188), +1.1% [−10.1,+11.6] | 187 (25/162), +4.3% [−7.7,+16.2] |
| Rec yds | W_vol | 210 (91/119), +3.0% [−8.3,+15.8] | 164 (72/92), +5.2% [−6.3,+17.2] |
| Receptions | mc | 210 (29/181), +4.0% [−6.2,+14.2] | 186 (18/168), +1.8% [−8.6,+12.8] |
| Receptions | W_vol | 192 (79/113), −3.6% [−15.5,+8.4] | 167 (65/102), −1.2% [−14.5,+12.1] |
| Rush yds | mc | 79 (31/48), +8.9% [−6.7,+25.4] | 69 (24/45), +5.4% [−13.9,+24.7] |
| Rush yds | X_script | 76 (43/33), +5.5% [−8.7,+19.4] | 67 (39/28), +5.4% [−8.3,+18.7] |

Every CI crosses 0. "Best price" is the best book at the line, which flatters ROI. Bets on the same game are correlated
(the game bootstrap accounts for this).

**Alt ladders, wk8-9 (FanDuel; one-sided prices, so the book number is the vig-inclusive break-even, not no-vig):**
| Market | rungs / games | Actual | Book BE | mc Brier Δ | eq Brier Δ | Overs ≥5% edge: bets, ROI [CI] |
|---|---|---|---|---|---|---|
| Rec yds | 2,912 / 29 | .398 | .436 | +.010 [+.002,+.018] | +.003 [−.004,+.009] | mc 105, +15.7% [−55,+84]; W_vol 243, +6.4% [−31,+51] |
| Rush yds | 1,030 / 29 | .399 | .438 | +.014 [−.002,+.031] | **+.023 [+.009,+.038]** | mc 119, **−45.1% [−70,−12]**; X_script 153, −25.2% [−62,+14] |

Rungs of the same player are highly correlated, so these ROI counts overstate the real sample.

## Bottom line
At the book's own main line, **the books are more accurate** than mc, W_vol, X_script and sp in all three markets
(no CI favours a model). W_vol is the closest and is roughly calibrated at the line and at line+20; mc runs low.
No edge filter has an ROI CI that excludes 0. The only "beats the book" cell is rush tier A (n=10), which is noise-sized.

## Reproduce
```
git fetch --shallow-since=2026-11-01 origin main:refs/remotes/origin/main
python3 research/book_test_2026-12-02/rebuild_main_lines_3mk.py
PYTHONPATH=. python3 research/eq_vwx_2026-12-02/run_wx.py build --block explore     # round-1 frozen W_vol/X_script q files (runs/eq_vwx/)
PYTHONPATH=. python3 research/book_test_2026-12-02/score_book_test.py
python3 -m pytest -q research/book_test_2026-12-02/test_book_test.py
```
