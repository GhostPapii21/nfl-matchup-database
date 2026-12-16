# 12-zone ceiling model log (2026)

Written by `python -m engines.matchup12.loop`. Precision@10 = breakouts among the week's top 10 P(breakout).
Static baseline = usage-only model frozen at init. Champion = deployed model with zone/interaction features.

## Versions

| version | tag | created | n_train | features |
|---|---|---|---|---|
| v001 | init fit weeks 3-8 | 2026-12-16T03:54:43Z | 1737 | 25 |
| v002 | static baseline weeks 3-8 | 2026-12-16T03:54:43Z | 1737 | 15 |
| v003 | promoted refit after week 11 | 2026-12-16T03:54:44Z | 2608 | 25 |
| v004 | promoted refit after week 13 | 2026-12-16T03:54:45Z | 3249 | 25 |
| v005 | promoted refit after week 14 | 2026-12-16T03:54:45Z | 3563 | 25 |

## Weekly scores (out of sample)

| week | champion | hits/10 | baseline hits/10 | q90 loss | baseline q90 | RMSE | baseline RMSE | breakouts / players |
|---|---|---|---|---|---|---|---|---|
| 9 | v001 | 4 | 3 | 1.086 | 1.079 | 5.22 | 5.26 | 13 / 305 |
| 10 | v001 | 3 | 4 | 1.270 | 1.312 | 6.24 | 6.30 | 16 / 298 |
| 11 | v001 | 3 | 3 | 1.181 | 1.221 | 5.60 | 5.55 | 14 / 268 |
| 12 | v003 | 6 | 5 | 1.172 | 1.181 | 5.94 | 5.89 | 18 / 340 |
| 13 | v003 | 2 | 2 | 1.123 | 1.106 | 5.38 | 5.40 | 16 / 301 |
| 14 | v004 | 4 | 5 | 1.059 | 1.068 | 5.52 | 5.50 | 17 / 314 |

## Promotions and rollbacks

- week 9: no challenger passed; champion kept
- week 10: no challenger passed; champion kept
- week 11: promoted refit -> v003
- week 12: no challenger passed; champion kept
- week 13: promoted refit -> v004
- week 14: promoted refit -> v005
