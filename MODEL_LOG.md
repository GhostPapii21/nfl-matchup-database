# Model log

Every model version, its features, training window and scores. Champion = production; a challenger replaces it only if
it beats it on out-of-sample CLV and log loss over a meaningful sample (CLAUDE.md).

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

## Scenario layer v1 (GHOST6 V5.1, 2026-12-21), status: validated as a weighting method; does NOT beat the market
- Code: engines/scenarios/ (trials, scenarios, conservation, market, validate, card, status). Results and write-up:
  research/ghost6_v51/README.md, validation.json.
- Engines: DOOE V4_full (champion possession sim, unchanged), spatial sp, blueprint bp. Walk-forward cutoff = first game
  date of each week; dev 2025 wk10-18 (137 games), eval 2026 wk4-12 (131), 2,000 trials per game.
- Mixture of environments vs single script: team points CRPS -0.22 / -0.41, rush yds -0.30 / -0.36 (CIs exclude 0).
- Market-tilted trials vs raw DOOE: team points CRPS -0.45 / -0.56; vs the market itself +0.009 / +0.007 (tie).
- Coaching profiles and production-mechanism features: research_only (no chronological gain over baselines, except
  current-season no-huddle rate and explosive-dependency regression, both production weight 0 pending a market test).
