# Backtest: Scanner replay spread

- Bets = every first flag in the 2026 replay (EV >= 2% under multiplicative, power and Shin de-vig of Pinnacle).
- p_model is Pinnacle's own fair price at bet time, so the probability section asks: was the bet-time Pinnacle number as good as the closing one? It is not a separate model.
- Close = last Pinnacle quote saved before kickoff; often 1-3 hours before kickoff, so 'close' is often stale.

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 42. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 42, 'rows_dropped': 0}.
- Log loss: model 0.6942; Brier 0.2505.
- Same 24 rows vs the de-vigged close: log loss model 0.7309 vs market 0.7204; Brier 0.2688 vs 0.2635. Difference +0.0105 (95% CI -0.0172 to +0.0445). **Market beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.4, 0.5] | 12 | 0.454 | 0.333 | 0.07-0.60 |
| (0.5, 0.6] | 29 | 0.543 | 0.379 | 0.20-0.56 |
| (0.6, 0.7] | 1 | 0.605 | 1.000 | 1.00-1.00 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 0, 'rows_in': 58, 'rows_dropped': 0}.
- 58 bets, 42 graded across 18 games; 16 wins, 0 pushes.
- Flat-stake ROI -24.2% (95% CI -72.1% to +19.9%, bootstrap by game). n=42: far too small to conclude anything.
- CLV on 24 bets: +1.51 prob points, +3.2%; beat the close 83%.
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 93.3 over 14 kickoff slots; max drawdown 7.6%.
- Without the slot cap: bankroll -> 94.3, max drawdown 7.1%; the busiest slot put 17% of the bankroll at risk.
