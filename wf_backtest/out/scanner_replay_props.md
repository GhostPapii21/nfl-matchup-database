# Backtest: Scanner replay props

- Bets = every first flag in the 2026 replay (EV >= 2% under multiplicative, power and Shin de-vig of Pinnacle).
- p_model is Pinnacle's own fair price at bet time, so the probability section asks: was the bet-time Pinnacle number as good as the closing one? It is not a separate model.
- Close = last Pinnacle quote saved before kickoff; often 1-3 hours before kickoff, so 'close' is often stale.

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 343. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 343, 'rows_dropped': 0}.
- Log loss: model 0.6847; Brier 0.2458.
- Same 199 rows vs the de-vigged close: log loss model 0.6759 vs market 0.6757; Brier 0.2415 vs 0.2414. Difference +0.0002 (95% CI -0.0124 to +0.0139). **Market beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.3, 0.4] | 9 | 0.373 | 0.778 | 0.51-1.00 |
| (0.4, 0.5] | 103 | 0.462 | 0.369 | 0.28-0.46 |
| (0.5, 0.6] | 211 | 0.547 | 0.526 | 0.46-0.59 |
| (0.6, 0.7] | 20 | 0.629 | 0.850 | 0.69-1.00 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 'not checked (columns missing)', 'close_not_after_bet': 0, 'rows_in': 466, 'rows_dropped': 0}.
- 466 bets, 343 graded across 42 games; 173 wins, 0 pushes.
- Flat-stake ROI +0.3% (95% CI -17.1% to +19.0%, bootstrap by game). n=343: under ~1,000 bets; results alone prove very little. Lean on CLV and probability scores.
- CLV on 220 bets: +1.30 prob points, +2.7%; beat the close 76%.
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 96.1 over 23 kickoff slots; max drawdown 10.6%.
- Without the slot cap: bankroll -> 81.0, max drawdown 26.7%; the busiest slot put 78% of the bankroll at risk.
