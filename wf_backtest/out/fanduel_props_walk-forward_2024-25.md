# Backtest: FanDuel props walk-forward 2024-25

- 2024-25 FanDuel receiving yards, receptions and rushing yards, main line ~14 min before kickoff (saved Odds API bodies).
- Market = FanDuel's own no-vig price (multiplicative); no Pinnacle prop history exists for these seasons, so CLV cannot be measured and the market baseline is a soft book.
- Model = per-market logistic on logit(market) + trailing-8 median/mean gap vs line, refit every week on earlier weeks only, shrunk toward the market (L2 to coefficient 1 on the market logit).
- Bets = either side with EV >= 2% at FanDuel's price. Players with no stat line (inactive) are void.

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 11835. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 0, 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 11835, 'rows_dropped': 0}.
- Log loss: model 0.6878; Brier 0.2474.
- Same 11835 rows vs the de-vigged close: log loss model 0.6878 vs market 0.6878; Brier 0.2474 vs 0.2474. Difference +0.0000 (95% CI -0.0008 to +0.0009). **Market beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.1, 0.2] | 1 | 0.186 | 1.000 | 1.00-1.00 |
| (0.2, 0.3] | 14 | 0.283 | 0.357 | 0.11-0.61 |
| (0.3, 0.4] | 674 | 0.374 | 0.364 | 0.33-0.40 |
| (0.4, 0.5] | 6413 | 0.470 | 0.460 | 0.45-0.47 |
| (0.5, 0.6] | 4595 | 0.527 | 0.509 | 0.49-0.52 |
| (0.6, 0.7] | 138 | 0.618 | 0.688 | 0.61-0.77 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 0, 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 1037, 'rows_dropped': 0}.
- 1037 bets, 1037 graded across 320 games; 520 wins, 0 pushes.
- Flat-stake ROI -3.9% (95% CI -9.7% to +2.2%, bootstrap by game). n=1037: large enough for results to start meaning something (still check CLV).
- CLV: not measurable (no later sharp quote than the bet).
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 71.5 over 177 kickoff slots; max drawdown 39.3%.
- Without the slot cap: bankroll -> 60.6, max drawdown 51.9%; the busiest slot put 102% of the bankroll at risk.
