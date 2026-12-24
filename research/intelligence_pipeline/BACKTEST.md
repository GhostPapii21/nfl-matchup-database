# Backtest of the intelligence chain

Written by `python -m engines.intelligence.backtest run`. Do not edit by hand.

Developed on 2025 weeks 5-18. Scored on 2026 weeks 4-15. Each week is forecast from earlier weeks only.
Assumed known: closing spread and total and starting quarterback and active players known. Brackets are 95% intervals, resampled by game.

## Which parts improve the forecast

| Part | Verdict | Extra error when removed, 2025 | 2026 |
|---|---|---|---|
| script | NOT_PROVEN | -0.06% [-0.35, 0.23] | +0.20% [-0.16, 0.55] |
| coaching | NOT_PROVEN | -0.13% [-0.28, 0.00] | +0.11% [0.00, 0.24] |
| personnel | NOT_PROVEN | -0.10% [-0.32, 0.15] | -0.12% [-0.35, 0.10] |
| opportunity | VALIDATED | +3.41% [1.73, 4.97] | +1.81% [0.07, 3.61] |
| matchup | NOT_PROVEN | +0.18% [-0.01, 0.36] | +0.10% [-0.16, 0.37] |
| weather | NOT_PROVEN | -0.01% [-0.17, 0.16] | -0.07% [-0.29, 0.15] |

Only a VALIDATED part may change a number. The others are shown as context.

**The live forecast** uses only opportunity. Scored as its own forecast, its error is 3.14% [1.50, 4.65] lower than with no parts in 2025 and 1.83% [0.09, 3.63] lower in 2026: VALIDATED.

## Accuracy of the live forecast on unseen 2026 games

| Market | Forecasts | Average miss | Bias | Inside the 8-in-10 range |
|---|---|---|---|---|
| carries | 746 | 3.71 | -0.20 | 79% |
| pass_att | 348 | 6.50 | +0.65 | 79% |
| pass_yds | 348 | 58.73 | +0.44 | 87% |
| rec_yds | 2036 | 22.14 | -4.09 | 85% |
| receptions | 1628 | 1.71 | -0.44 | 88% |
| rush_rec_yds | 1680 | 27.25 | -5.70 | 80% |
| rush_yds | 821 | 21.73 | +0.65 | 78% |
| targets | 1683 | 2.25 | -0.64 | 86% |

## Decisions at real closing prices

Return per $1 at the best closing price of the approved books, with a 3-point edge required.

| Method | Weeks 4-9 picks | Return % | Weeks 10-15 picks | Return % |
|---|---|---|---|---|
| existing model | 1416 | +0.2 [-5.7, 6.4] | 1658 | -5.9 [-11.6, 0.5] |
| existing slip generator rules | 39 | -34.0 [-64.0, -4.0] | 49 | -4.3 [-29.6, 21.2] |
| new forecast | 1511 | +6.4 [0.7, 12.1] | 1859 | -6.0 [-12.1, 0.2] |
| live forecast | 1468 | +7.0 [1.5, 12.6] | 1833 | -5.2 [-11.1, 0.5] |
| new forecast without script | 1483 | +6.5 [0.7, 12.4] | 1857 | -7.1 [-13.1, -1.2] |
| new forecast without coaching | 1509 | +5.9 [0.1, 11.8] | 1871 | -6.4 [-12.6, -0.1] |
| new forecast without opportunity | 1323 | -0.5 [-6.9, 5.9] | 1669 | -4.5 [-9.7, 0.7] |
| new forecast without matchup | 1490 | +7.1 [1.3, 12.8] | 1860 | -5.9 [-12.0, -0.1] |
| new forecast without personnel | 1506 | +6.6 [0.9, 12.1] | 1858 | -5.4 [-11.7, 0.6] |
| new forecast without weather | 1490 | +5.8 [0.0, 11.6] | 1851 | -6.6 [-12.8, -0.4] |
| new forecast resilience only | 1498 | +6.7 [1.0, 12.4] | 1845 | -6.2 [-12.3, -0.0] |
| new forecast exposure only | 368 | +6.3 [-2.8, 15.1] | 410 | -4.9 [-15.3, 5.8] |
| new pipeline all gates | 368 | +6.3 [-2.8, 15.1] | 407 | -5.1 [-15.7, 5.6] |

## Chance estimates against the market

Brier score, model minus market. Above zero means worse than the market.

- Weeks 4-9: existing +0.0226 [0.0142, 0.0315], all parts +0.0095 [0.0010, 0.0178], live +0.0101 [0.0025, 0.0179]
- Weeks 10-15: existing +0.0306 [0.0226, 0.0387], all parts +0.0226 [0.0148, 0.0304], live +0.0220 [0.0142, 0.0298]

## Do the gates help

| Weeks | Accepted: won minus break-even, points | Turned away: won minus break-even, points | Average picks on one team and pool, before and after |
|---|---|---|---|
| 4-9 | +3.4 [-1.4, 7.9] | +3.5 [-0.1, 7.2] | 5.23 to 1.32 |
| 10-15 | -2.3 [-7.5, 3.1] | -3.0 [-6.3, 0.2] | 6.24 to 1.42 |

Share of picks that stay the same when a part is removed (weeks 10-15): script 95%, coaching 98%, opportunity 51%, matchup 95%, personnel 97%, weather 96%.

## Do shared assumptions fail together

How much more often two overs both lose than if they were unrelated, in points.

- same player: +8.4 [6.2, 10.8] (2,294 pairs)
- same team, same opportunity pool, different players: +0.7 [-1.7, 3.0] (17,772 pairs)
- same team, different pool: -1.4 [-3.3, 0.6] (8,913 pairs)
- opposing teams: -0.2 [-2.1, 1.7] (30,537 pairs)

## Decision weights

Fitted on 2026 weeks 4-9, tested on 2026 weeks 10-15. Log loss against the price alone: +0.0060 [0.0021, 0.0097]. Status: NOT_PROMOTED.
The decision score keeps equal weights and is labelled a research baseline.
Not testable on past picks: opportunity sufficiency, opportunity stability, production requirement realism, historical supporting evidence, historical counterevidence, probability calibration, data completeness, portfolio exposure, shared failure mechanisms.
