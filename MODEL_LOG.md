# Model log

Every model version, its features, training window and scores. Champion = production; a challenger replaces it only if
it beats it on out-of-sample CLV and log loss over a meaningful sample (CLAUDE.md).

## Learner 1, rushing lean (2026-12-26), status: champion of the player forecast, research only; no bets recommended
- Change: the whole rushing-yards range moves a quarter of the way to the book's line. Nothing else changed. Setting `lean` in `engines/intelligence/learner.py`.
- Same window and method as Learner 1. Rushing error 0.7% lower in 2025 (0.2 to 1.2), 1.1% lower in 2026 (99% interval 0.4 to 1.7). 2026 average miss 20.29 yards, was 20.51.
- Three sizes were tried (a quarter, half, three quarters); only the quarter passed both seasons, so expect less than the test shows.
- Return on a 2% edge +2.8% (-1.8 to 7.5), 1,838 picks at closing prices: not proven. Nearly every pick is an under.
- projection_ready stays false.

## Learner 1 (2026-12-24), status: best player forecast so far, research only; no bets recommended
- Code: `engines/intelligence/learner.py`, run daily by `brain.py`. Average of boosted trees and a ridge regression, with the range learned from earlier misses. Inputs: usage, recent form, snaps, teammates in or out, game script, team and defense volume, quarterback, book line.
- Window: 2025 weeks 5 to 18 and 2026 weeks 4 to 15, each block of three weeks from earlier weeks, data from 2023 on. Who played and which quarterback threw first are taken as known.
- Corrected the same day: the first version took the passer who threw most as the starter, which is only known after the game. All numbers here are from the corrected version.
- Against analyst 1 on the same player games: error lower by 4.5% (3.3 to 5.8) in 2025 and 5.5% (4.2 to 6.9) in 2026.
- 2026 average miss: targets 2.04, receptions 1.57, receiving yards 21.5, carries 3.44, rushing yards 20.5, passing yards 56.5. The 80% range held 83% and 81%.
- Against the market: level, not better. Brier -0.0006 (-0.0015 to 0.0003). Return on a 2% edge +2.3% (-2.4 to 6.8), 1,906 picks at closing prices, so CLV is not measured.
- 2026 was looked at many times while building, so the clean test is the frozen projections from week 16 on (`research/learning_state/brain/frozen/`).
- Decision: leads the player forecast inside the daily loop. The 23-step run and sim_v7 keep their own numbers. projection_ready stays false.

## Intelligence analyst 1 (2026-12-24), status: challenger, research only; market beats it
- Code: `engines/intelligence/model.py`. Team volume first, then player shares that add up to the team, then efficiency from past games. Input: pinned play-by-play through 2026 week 15.
- In use: the opportunity part only. Script, coaching, personnel, matchup and weather were tested and are switched off for numbers (HYPOTHESES.md H6 to H11).
- Window: every week forecast from earlier weeks. Developed on 2025 weeks 5-18, scored on 2026 weeks 4-15. Closing spread, starting quarterback and active players are assumed known.
- 2026 error (average miss): carries 3.7, targets 2.2, receptions 1.7, receiving yards 22.1, rushing yards 21.7, passing yards 58.7. The version in use was scored as its own forecast: error 1.8% lower than with no parts (0.1 to 3.6).
- Against sim_v7.3.2 on the same games: better on rushing yards (CRPS lower by 1.22, interval 0.85 to 1.59). No clear difference on receiving yards, receptions or passing yards.
- Against the market: worse. Brier +0.0101 in weeks 4-9 and +0.0220 in weeks 10-15, both intervals above zero. Return at closing prices +7.0% (1.5 to 12.6) in weeks 4-9, then -5.2% (-11.1 to 0.5) in weeks 10-15: no lasting edge. CLV is not measured because picks were priced at the close.
- Decision: not promoted. sim_v7 stays as it is; this forecast is shown beside it.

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
