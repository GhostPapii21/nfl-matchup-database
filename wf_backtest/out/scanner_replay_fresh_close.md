# Backtest: Scanner replay fresh close

- Bets = every first flag in the 2026 replay (EV >= 2% under multiplicative, power and Shin de-vig of Pinnacle).
- p_model is Pinnacle's own fair price at bet time, so the probability section asks: was the bet-time Pinnacle number as good as the closing one? It is not a separate model.
- Close = last Pinnacle quote saved before kickoff; often 1-3 hours before kickoff, so 'close' is often stale.

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 39. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 39, 'rows_dropped': 0}.
- Log loss: model 0.7305; Brier 0.2687.
- Same 39 rows vs the de-vigged close: log loss model 0.7305 vs market 0.7428; Brier 0.2687 vs 0.2742. Difference -0.0123 (95% CI -0.0380 to +0.0171). **Model beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.2, 0.3] | 2 | 0.265 | 0.000 | 0.00-0.00 |
| (0.3, 0.4] | 5 | 0.368 | 1.000 | 1.00-1.00 |
| (0.4, 0.5] | 7 | 0.461 | 0.429 | 0.06-0.80 |
| (0.5, 0.6] | 24 | 0.535 | 0.375 | 0.18-0.57 |
| (0.6, 0.7] | 1 | 0.612 | 0.000 | 0.00-0.00 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 0, 'rows_in': 40, 'rows_dropped': 0}.
- 40 bets, 39 graded across 11 games; 17 wins, 0 pushes.
- Flat-stake ROI -1.7% (95% CI -65.2% to +43.2%, bootstrap by game). n=39: far too small to conclude anything.
- CLV on 40 bets: +1.31 prob points, +3.8%; beat the close 72%.
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 98.1 over 9 kickoff slots; max drawdown 6.4%.
- Without the slot cap: bankroll -> 98.1, max drawdown 6.4%; the busiest slot put 6% of the bankroll at risk.
