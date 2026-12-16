# 12-zone ceiling model log (2025)

Written by `python -m engines.matchup12.loop`. Precision@10 = breakouts among the week's top 10 P(breakout).
Static baseline = usage-only model frozen at init. Champion = deployed model with zone/interaction features.

## Versions

| version | tag | created | n_train | features |
|---|---|---|---|---|
| v001 | init fit weeks 3-8 | 2026-12-16T03:40:08Z | 1736 | 21 |
| v002 | static baseline weeks 3-8 | 2026-12-16T03:40:08Z | 1736 | 15 |
| v003 | promoted refit after week 11 | 2026-12-16T03:40:08Z | 2603 | 21 |
| v004 | promoted refit after week 13 | 2026-12-16T03:40:09Z | 3220 | 21 |
| v005 | promoted refit after week 18 | 2026-12-16T03:40:10Z | 4855 | 21 |

## Weekly scores (out of sample)

| week | champion | hits/10 | baseline hits/10 | q90 loss | baseline q90 | RMSE | baseline RMSE | breakouts / players |
|---|---|---|---|---|---|---|---|---|
| 9 | v001 | 4 | 4 | 1.239 | 1.241 | 5.84 | 5.82 | 15 / 273 |
| 10 | v001 | 3 | 3 | 1.134 | 1.128 | 5.73 | 5.73 | 12 / 289 |
| 11 | v001 | 4 | 2 | 1.212 | 1.212 | 5.78 | 5.78 | 13 / 305 |
| 12 | v003 | 3 | 5 | 1.155 | 1.150 | 5.75 | 5.70 | 15 / 287 |
| 13 | v003 | 1 | 1 | 1.115 | 1.113 | 5.35 | 5.34 | 14 / 330 |
| 14 | v004 | 2 | 2 | 1.171 | 1.185 | 5.59 | 5.62 | 14 / 300 |
| 15 | v004 | 3 | 3 | 1.227 | 1.211 | 6.09 | 6.08 | 23 / 335 |
| 16 | v004 | 5 | 5 | 1.083 | 1.072 | 5.59 | 5.49 | 20 / 341 |
| 17 | v004 | 5 | 4 | 1.243 | 1.235 | 5.64 | 5.65 | 17 / 332 |
| 18 | v004 | 2 | 3 | 1.215 | 1.190 | 5.49 | 5.53 | 10 / 327 |

## Promotions and rollbacks

- week 9: no challenger passed; champion kept
- week 10: no challenger passed; champion kept
- week 11: promoted refit -> v003
- week 12: no challenger passed; champion kept
- week 13: promoted refit -> v004
- week 14: no challenger passed; champion kept
- week 15: no challenger passed; champion kept
- week 16: no challenger passed; champion kept
- week 17: no challenger passed; champion kept
- week 18: promoted refit -> v005
