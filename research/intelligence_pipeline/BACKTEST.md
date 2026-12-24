# Backtest of the intelligence chain

Written by `python -m engines.intelligence.backtest run`. Do not edit by hand.

Developed on 2025 weeks 5-18. Scored on 2026 weeks 4-15. Each week is forecast from earlier weeks only.
Assumed known: closing spread and total and starting quarterback and active players known. Brackets are 95% intervals, resampled by game.

## Which parts improve the forecast

| Part | Verdict | Extra error when removed, 2025 | 2026 |
|---|---|---|---|
| script | NOT_PROVEN | -0.05% [-0.35, 0.24] | +0.19% [-0.16, 0.56] |
| coaching | NOT_PROVEN | -0.15% [-0.30, -0.02] | +0.12% [0.00, 0.23] |
| personnel | NOT_PROVEN | -0.09% [-0.32, 0.16] | -0.10% [-0.33, 0.12] |
| opportunity | VALIDATED | +3.36% [1.68, 4.91] | +1.86% [0.12, 3.66] |
| matchup | NOT_PROVEN | +0.15% [-0.04, 0.35] | +0.12% [-0.13, 0.39] |
| weather | NOT_PROVEN | -0.03% [-0.20, 0.14] | -0.02% [-0.23, 0.18] |

Only a VALIDATED part may change a number. The others are shown as context.

## Accuracy on unseen 2026 games

| Market | Forecasts | Average miss | Bias | Inside the 8-in-10 range |
|---|---|---|---|---|
| carries | 745 | 3.68 | -0.22 | 79% |
| pass_att | 348 | 6.41 | +0.72 | 79% |
| pass_yds | 348 | 58.77 | -0.98 | 87% |
| rec_yds | 2040 | 22.08 | -4.06 | 85% |
| receptions | 1635 | 1.71 | -0.43 | 88% |
| rush_rec_yds | 1684 | 27.13 | -5.60 | 81% |
| rush_yds | 819 | 21.72 | +0.58 | 78% |
| targets | 1692 | 2.23 | -0.61 | 86% |

## Decisions at real closing prices

Return per $1 at the best closing price of the approved books, with a 3-point edge required.

| Method | Weeks 4-9 picks | Return % | Weeks 10-15 picks | Return % |
|---|---|---|---|---|
| existing model | 1416 | +0.2 [-5.7, 6.4] | 1658 | -5.9 [-11.6, 0.5] |
| existing slip generator rules | 39 | -34.0 [-64.0, -4.0] | 49 | -4.3 [-29.6, 21.2] |
| new forecast | 1508 | +5.5 [-0.3, 11.3] | 1847 | -6.0 [-12.1, 0.3] |
| new forecast without script | 1486 | +6.2 [0.0, 12.2] | 1860 | -6.6 [-12.3, -0.7] |
| new forecast without coaching | 1509 | +5.7 [-0.1, 11.3] | 1867 | -6.5 [-12.7, -0.2] |
| new forecast without opportunity | 1323 | -0.5 [-6.9, 5.9] | 1669 | -4.5 [-9.7, 0.7] |
| new forecast without matchup | 1487 | +7.2 [1.6, 13.0] | 1862 | -5.7 [-11.8, 0.1] |
| new forecast without personnel | 1507 | +5.4 [-0.4, 11.0] | 1849 | -5.7 [-12.3, 0.8] |
| new forecast without weather | 1490 | +5.8 [0.0, 11.6] | 1851 | -6.6 [-12.8, -0.4] |
| new forecast resilience only | 1497 | +5.7 [-0.1, 11.4] | 1834 | -5.9 [-12.1, 0.4] |
| new forecast exposure only | 372 | +6.1 [-3.1, 14.9] | 409 | -3.5 [-14.5, 7.3] |
| new pipeline all gates | 372 | +6.1 [-3.1, 14.9] | 404 | -3.3 [-14.1, 7.4] |

## Chance estimates against the market

Brier score, model minus market. Above zero means worse than the market.

- Weeks 4-9: existing +0.0226 [0.0142, 0.0315], new +0.0095 [0.0010, 0.0177]
- Weeks 10-15: existing +0.0306 [0.0226, 0.0387], new +0.0225 [0.0146, 0.0301]

## Do the gates help

| Weeks | Accepted: won minus break-even, points | Turned away: won minus break-even, points | Average picks on one team and pool, before and after |
|---|---|---|---|
| 4-9 | +3.4 [-1.4, 8.0] | +2.9 [-0.8, 6.7] | 5.24 to 1.33 |
| 10-15 | -1.2 [-6.7, 4.1] | -3.3 [-6.7, 0.1] | 6.2 to 1.42 |

Share of picks that stay the same when a part is removed (weeks 10-15): script 95%, coaching 98%, opportunity 52%, matchup 95%, personnel 97%, weather 97%.

## Do shared assumptions fail together

How much more often two overs both lose than if they were unrelated, in points.

- same player: +8.4 [6.2, 10.8] (2,294 pairs)
- same team, same opportunity pool, different players: +0.7 [-1.7, 3.0] (17,772 pairs)
- same team, different pool: -1.4 [-3.3, 0.6] (8,913 pairs)
- opposing teams: -0.2 [-2.1, 1.7] (30,537 pairs)

## Decision weights

Fitted on 2026 weeks 4-9, tested on 2026 weeks 10-15. Log loss against the price alone: +0.0066 [0.0029, 0.0104]. Status: NOT_PROMOTED.
The decision score keeps equal weights and is labelled a research baseline.
Not testable on past picks: opportunity sufficiency, opportunity stability, production requirement realism, historical supporting evidence, historical counterevidence, probability calibration, data completeness, portfolio exposure, shared failure mechanisms.
