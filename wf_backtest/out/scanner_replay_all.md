# Backtest: Scanner replay all

- Bets = every first flag in the 2026 replay (EV >= 2% under multiplicative, power and Shin de-vig of Pinnacle).
- p_model is Pinnacle's own fair price at bet time, so the probability section asks: was the bet-time Pinnacle number as good as the closing one? It is not a separate model.
- Close = last Pinnacle quote saved before kickoff; often 1-3 hours before kickoff, so 'close' is often stale.

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 394. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 394, 'rows_dropped': 0}.
- Log loss: model 0.6843; Brier 0.2457.
- Same 229 rows vs the de-vigged close: log loss model 0.6798 vs market 0.6803; Brier 0.2436 vs 0.2436. Difference -0.0005 (95% CI -0.0126 to +0.0124). **Model beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.2, 0.3] | 4 | 0.249 | 0.000 | 0.00-0.00 |
| (0.3, 0.4] | 11 | 0.364 | 0.818 | 0.59-1.00 |
| (0.4, 0.5] | 115 | 0.461 | 0.365 | 0.28-0.45 |
| (0.5, 0.6] | 243 | 0.546 | 0.506 | 0.44-0.57 |
| (0.6, 0.7] | 21 | 0.627 | 0.857 | 0.71-1.00 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 0, 'rows_in': 538, 'rows_dropped': 0}.
- 538 bets, 394 graded across 45 games; 192 wins, 0 pushes.
- Flat-stake ROI -2.4% (95% CI -19.4% to +15.2%, bootstrap by game). n=394: under ~1,000 bets; results alone prove very little. Lean on CLV and probability scores.
- CLV on 250 bets: +1.40 prob points, +3.1%; beat the close 77%.
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 92.5 over 25 kickoff slots; max drawdown 12.1%.
- Without the slot cap: bankroll -> 76.8, max drawdown 27.6%; the busiest slot put 95% of the bankroll at risk.
