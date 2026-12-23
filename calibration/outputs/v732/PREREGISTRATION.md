# v7.3.2 calibration and edge filters: pre-registration

Written before any calibrator below was scored on 2026 Weeks 10-15 approved-book lines. Research only.
Its SHA-256 is recorded in `RESULTS.json` and the evaluator refuses to run if the file changed.

**Known contamination, stated up front.** Weeks 10-15 outcomes were read earlier on Dec 23, 2026 by the error audit
(projection accuracy, and hit rates against a small one-sided line sample). They were not used to fit anything here, but
this is a held-out test, not a blind forward test. The simulations are leak-checked replays, not forecasts frozen
before kickoff. Only the locked possession-engine snapshots are true pre-kickoff forecasts.

## Data
- Books: FanDuel, DraftKings, Pinnacle, BetMGM. No others, no consensus, no proxies.
- Model: `sim_v7.3.2` replay. "Ensemble" is the equal mixture of `mc`, `gr` and `bias`.
- Fit (dev): FanDuel two-sided closers from 2025 Weeks 5-18, plus the approved-book two-sided inventory from 2026 Weeks 3-9.
- Test (unseen): 2026 Weeks 10-15, last two-sided quote per book captured before kickoff.
- Alternate rushing yards are one-sided (Over only). They are tested against the quoted price only; no fair price is invented.
- A player must have played. Exact pushes are refunds and are dropped.

## Calibrators, fitted per market on dev only
raw (no change), temperature, Platt, beta, isotonic shrunk toward the market base rate, distribution spread
(location multiplier and spread multiplier fitted by CRPS).
- **Primary calibrator:** the family with the lowest pooled log loss in dev walk-forward (test 2026 Weeks 3-9 one week at a
  time, fitting on earlier dates only). It is chosen before the test weeks are scored. All families are reported.
- Market prices are never an input to a calibrator. A model-plus-market blend is reported only as a diagnostic of whether the
  model holds information the price does not.

## Bets
One bet per player-market. Side and book are the pair with the highest calibrated probability minus quoted break-even.
Edge = hit rate minus the mean break-even of the quoted prices.

| Filter | Rule |
|---|---|
| ALL | every line, best side |
| AGREE | MC and GR both put more than half their probability on the bet side |
| STABLE | coefficient of variation of the player's last-5 usage share is at or below the dev median (4+ games needed) |
| FLOOR3 / FLOOR5 | calibrated probability is at least 3 / 5 points above the quoted break-even |
| AGREE_FLOOR3 | AGREE and FLOOR3 |
| AGREE_STABLE_FLOOR3 | all three |
| AGREE_UNDER | AGREE, and the bet is an under (suggested by dev Weeks 3-9) |

Scopes: pooled props, receiving yards, receptions, rushing yards, alternate rushing yards, spread, first-half winner.
STABLE and AGREE_UNDER do not apply to game markets; AGREE_UNDER does not apply to one-sided alternates.
Alternate rungs are limited to quoted break-evens of 20%-80%.

- **Primary test:** pooled props, primary calibrator, FLOOR3. Everything else is exploratory.
- Intervals: 10,000 whole-game bootstrap draws, 90% and 95%.
- Multiplicity: one-sided game-clustered t-test p-values, Bonferroni and Benjamini-Hochberg over every filter-by-scope cell with
  at least 30 bets.
- **Full Live** needs 95% CI lower bound above 0. **Pilot** needs 90% lower bound above 0. Both also need 30+ bets over 4+ weeks,
  and survival of Benjamini-Hochberg at 10%, unless it is the primary test.
