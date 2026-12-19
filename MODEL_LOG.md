# Model log

Every model version, its features, training window and scores. Champion = production; a challenger replaces it only if
it beats it on out-of-sample CLV and log loss over a meaningful sample (CLAUDE.md).

## Game model v1.0 (2026-12-06), status: NOT champion (market beats it); no bets recommended
- Code: model_v1/ (PR #214 branch). Features: data/model_v1/features/game_features.csv (nflverse schedules +
  play-by-play 2015-2026, hashes in team_epa_provenance.json).
- Side: home margin ~ closing spread + score rating diff, EPA net rating diff, market-implied rating diff (earlier
  closes), starter QB EPA/dropback diff, QB-change diff, rest diff. Total: closing total + points, EPA, pace and
  market-implied total ratings, QB EPA sum, wind, cold, dome. Ridge on standardised features shrunk to "line is right"
  (lambda 200, anchor 50x). Probabilities via the betmath key-number ratio pmf.
- Training: walk-forward by week from 2015 week 4; refit weekly on every earlier game.
- Scores (log loss model vs de-vigged close, model minus market):
  - 2021-25 hold-out: spread +0.0016, total +0.0018, moneyline +0.0019 (all CIs include 0).
  - 2026 vs the Pinnacle close: spread +0.0001 (n=57), moneyline -0.0010 (n=45).
- Bets: no validated EV threshold (all lost in 2017-20). At 2% in the hold-out: 1,896 bets, ROI -3.2% (CI -9.5 to +3.0).
- CLV: zero by construction at the close. 2026 open-line test (n=58): lean vs line move r = 0.37. Bets at the open beat
  the close 46% (n=24).
- Champion remains: the market (no game-side model bets).

## 12-zone ceiling model (2026-12-16), research only
- Code engines/matchup12/, per-version log runs/matchup12/loop_<season>/MODEL_LOG.md, write-up research/matchup12_2026-12-16/README.md.
- Champion (12-16 night) = usage + opportunity model (lines team total, win prob, expected opps, inherit) + efficiency model (dampened rate, def_fit, opp PPR, pressure x deep). Loop 2026 wk9-14 top-10 29/60 vs usage-only 22/60, RMSE 5.594 vs 5.651; 2025 31/100 vs 32. research/matchup12_volume_efficiency/.
