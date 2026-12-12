# Key-number distribution, walk-forward check (2026-12-05)

`python3 research/keynumber_walkforward_2026-12-05/backtest.py` -> `results.json` (about 3 s).

For each season 2016-2025 the distributions are built only from games before that season's first game (prior 10
seasons) and every game is scored at its nflverse closing spread / total. 2,761 games.

| Mean log loss (lower is better) | key-number (default) | local kernel | smooth normal |
| --- | ---: | ---: | ---: |
| Exact margin | **3.838** | 3.878 | 3.964 |
| Favourite win / push / lose | **0.7656** | 0.7691 | 0.7735 |
| Exact total points | **3.975** | 4.031 | 4.001 |
| Over / push / under | 0.7309 | 0.7359 | 0.7309 |

| Calibration | actual | key-number | kernel | normal |
| --- | ---: | ---: | ---: | ---: |
| Push when the spread is 3 (n=390) | 9.7% | 7.9% | 8.2% | 3.0% |
| Push when the spread is 7 (n=153) | 5.2% | 5.5% | 6.3% | 3.0% |
| Push on totals 41/43/44/47/51 (n=482) | 2.5% | 3.9% | 3.4% | 3.1% |
| 6-pt teaser, favourites -7.5..-8.5 (n=236) | 72.5% | 68.7% | 71.6% | 67.0% |
| 6-pt teaser, dogs +1.5..+2.5 (n=451) | 77.4% | 71.6% | 73.1% | 67.0% |

Verdict: the key-number model is the default for sides and totals. It is not yet good enough for teasers (it
under-states leg win rates by 4 to 6 points); teasers get scored on raw walk-forward counts. This checks the shape
of outcomes given a line, not a betting edge: nflverse lines are one pre-game snapshot.
