# Backtest: Model v1 holdout_2021_2025

- Model v1.0: market-anchored ridge on score_diff, epa_diff, mkt_diff, qb_epa_diff, qb_change_diff, rest_diff (side) and pts_sum, epa_sum, pace_sum, mkt_total_rating, qb_epa_sum, wind_out, cold, dome (total).
- No threshold passed validation; 2% shown.
- Bets are at the nflverse closing consensus price, so CLV is zero by construction; ROI is the test here.
- Market for probability scores = nflverse de-vigged closing consensus (not Pinnacle).

## Probability accuracy (all predictions, pushes dropped)

- Predictions scored: 1391. Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 0, 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 1391, 'rows_dropped': 0}.
- Log loss: model 0.6943; Brier 0.2506.
- Same 1391 rows vs the de-vigged close: log loss model 0.6943 vs market 0.6927; Brier 0.2506 vs 0.2498. Difference +0.0016 (95% CI -0.0017 to +0.0051). **Market beats the close.**

Calibration (model):

| bucket | n | predicted | actual | 95% range |
|---|---:|---:|---:|---|
| (0.3, 0.4] | 1 | 0.398 | 1.000 | 1.00-1.00 |
| (0.4, 0.5] | 889 | 0.472 | 0.501 | 0.47-0.53 |
| (0.5, 0.6] | 501 | 0.521 | 0.499 | 0.46-0.54 |

## Bets

- Leakage checks: {'bet_after_kickoff': 0, 'model_after_bet': 'not checked (columns missing)', 'feature_after_bet': 0, 'trained_on_future': 0, 'close_not_after_bet': 'not checked (columns missing)', 'rows_in': 1896, 'rows_dropped': 0}.
- 1896 bets, 1896 graded across 1080 games; 809 wins, 16 pushes.
- Flat-stake ROI -3.2% (95% CI -9.5% to +3.0%, bootstrap by game). n=1896: large enough for results to start meaning something (still check CLV).
- CLV: not measurable (no later sharp quote than the bet).
- 0.25 Kelly, 2% per-bet cap, 10% per kickoff slot: bankroll 100 -> 66.3 over 545 kickoff slots; max drawdown 61.1%.
- Without the slot cap: bankroll -> 62.7, max drawdown 69.7%; the busiest slot put 29% of the bankroll at risk.
