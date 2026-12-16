# 12-zone ceiling model log (2025)

Written by `python -m engines.matchup12.loop`. Precision@10 = breakouts among the week's top 10 P(breakout).
Static baseline = usage-only model frozen at init. Champion = deployed model with zone/interaction features.

## Versions

| version | tag | created | n_train | features |
|---|---|---|---|---|
| v001 | init fit weeks 3-8 | 2026-12-16T03:54:46Z | 1736 | 25 |
| v002 | static baseline weeks 3-8 | 2026-12-16T03:54:46Z | 1736 | 15 |
| v003 | promoted refit after week 10 | 2026-12-16T03:54:47Z | 2298 | 25 |
| v004 | promoted scheme after week 11 | 2026-12-16T03:54:47Z | 2298 | 25 |
| v005 | promoted refit after week 13 | 2026-12-16T03:54:47Z | 3220 | 25 |
| v006 | promoted refit after week 17 | 2026-12-16T03:54:49Z | 4528 | 25 |

## Weekly scores (out of sample)

| week | champion | hits/10 | baseline hits/10 | q90 loss | baseline q90 | RMSE | baseline RMSE | breakouts / players |
|---|---|---|---|---|---|---|---|---|
| 9 | v001 | 4 | 4 | 1.204 | 1.241 | 5.75 | 5.82 | 15 / 273 |
| 10 | v001 | 3 | 3 | 1.142 | 1.128 | 5.79 | 5.73 | 12 / 289 |
| 11 | v003 | 3 | 2 | 1.147 | 1.212 | 5.71 | 5.78 | 13 / 305 |
| 12 | v004 | 3 | 5 | 1.132 | 1.150 | 5.64 | 5.70 | 15 / 287 |
| 13 | v004 | 1 | 1 | 1.108 | 1.113 | 5.27 | 5.34 | 14 / 330 |
| 14 | v005 | 2 | 2 | 1.149 | 1.185 | 5.56 | 5.62 | 14 / 300 |
| 15 | v005 | 3 | 3 | 1.197 | 1.211 | 6.05 | 6.08 | 23 / 335 |
| 16 | v005 | 7 | 5 | 1.061 | 1.072 | 5.52 | 5.49 | 20 / 341 |
| 17 | v005 | 5 | 4 | 1.199 | 1.235 | 5.57 | 5.65 | 17 / 332 |
| 18 | v006 | 2 | 3 | 1.160 | 1.190 | 5.46 | 5.53 | 10 / 327 |

## Promotions and rollbacks

- week 9: no challenger passed; champion kept
- week 10: promoted refit -> v003
- week 11: promoted scheme -> v004
- week 12: no challenger passed; champion kept
- week 13: promoted refit -> v005
- week 14: no challenger passed; champion kept
- week 15: no challenger passed; champion kept
- week 16: no challenger passed; champion kept
- week 17: promoted refit -> v006
- week 18: no challenger passed; champion kept
