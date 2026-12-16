# 12-zone ceiling model log (2026)

Written by `python -m engines.matchup12.loop`. Precision@10 = breakouts among the week's top 10 P(breakout).
Static baseline = usage-only model frozen at init. Champion = deployed model with zone/interaction features.

## Versions

| version | tag | created | n_train | features |
|---|---|---|---|---|
| v001 | init fit weeks 3-8 | 2026-12-16T03:40:05Z | 1737 | 21 |
| v002 | static baseline weeks 3-8 | 2026-12-16T03:40:05Z | 1737 | 15 |
| v003 | promoted refit after week 10 | 2026-12-16T03:40:06Z | 2340 | 21 |
| v004 | promoted refit after week 11 | 2026-12-16T03:40:06Z | 2608 | 21 |

## Weekly scores (out of sample)

| week | champion | hits/10 | baseline hits/10 | q90 loss | baseline q90 | RMSE | baseline RMSE | breakouts / players |
|---|---|---|---|---|---|---|---|---|
| 9 | v001 | 4 | 3 | 1.069 | 1.079 | 5.20 | 5.26 | 13 / 305 |
| 10 | v001 | 3 | 4 | 1.307 | 1.312 | 6.33 | 6.30 | 16 / 298 |
| 11 | v003 | 4 | 3 | 1.191 | 1.221 | 5.62 | 5.55 | 14 / 268 |
| 12 | v004 | 6 | 5 | 1.171 | 1.181 | 5.94 | 5.89 | 18 / 340 |
| 13 | v004 | 2 | 2 | 1.123 | 1.106 | 5.37 | 5.40 | 16 / 301 |
| 14 | v004 | 4 | 5 | 1.044 | 1.068 | 5.54 | 5.50 | 17 / 314 |

## Promotions and rollbacks

- week 9: no challenger passed; champion kept
- week 10: promoted refit -> v003
- week 11: promoted refit -> v004
- week 12: no challenger passed; champion kept
- week 13: no challenger passed; champion kept
- week 14: no challenger passed; champion kept
