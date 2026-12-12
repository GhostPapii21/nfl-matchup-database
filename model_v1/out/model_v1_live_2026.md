# Backtest: Model v1 live_2026

- Model v1.0: market-anchored ridge on score_diff, epa_diff, mkt_diff, qb_epa_diff, qb_change_diff, rest_diff (side) and pts_sum, epa_sum, pace_sum, mkt_total_rating, qb_epa_sum, wind_out, cold, dome (total).
- No threshold passed validation; 2% shown.
- Bets are at the nflverse closing consensus price, so CLV is zero by construction; ROI is the test here.
- Market for probability scores = nflverse de-vigged closing consensus (not Pinnacle).

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 172. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 0, 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 172, 'rows_dropped': 0}.
- Log loss: model 0.6923; Brier 0.2496.
- Same 172 rows vs the de-vigged close: log loss model 0.6923 vs market 0.6930; Brier 0.2496 vs 0.2499. Difference -0.0006 (95% CI -0.0100 to +0.0083). **Model beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.4, 0.5] | 96 | 0.474 | 0.479 | 0.38-0.58 |
| (0.5, 0.6] | 76 | 0.520 | 0.395 | 0.28-0.50 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 0, 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 206, 'rows_dropped': 0}.
- 206 bets, 190 graded across 120 games; 80 wins, 2 pushes.
- Flat-stake ROI -0.4% (95% CI -20.0% to +20.6%, bootstrap by game). n=190: under ~1,000 bets; results alone prove very little. Lean on CLV and probability scores.
- CLV: not measurable (no later sharp quote than the bet).
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 99.4 over 59 kickoff slots; max drawdown 16.8%.
- Without the slot cap: bankroll -> 98.3, max drawdown 16.8%; the busiest slot put 12% of the bankroll at risk.
