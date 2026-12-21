# Defensive zone coverage map

One page per slate: pick a game and a defense, see its lineup on a field, a heat map of the zones where it gives up yards, the
offense's usual personnel, position ranks, and the one or two receivers the soft spots point to.

    python -m engines.coverage_map.build --week 16 --also 2026_15_NE_KC --out runs/coverage_map/index.html

Needs pandas and pyarrow. Pulls fresh nflverse, PFR charting and Sharp Football free tables. Re-run after new injury reports,
which decide who is drawn.

- `model.py`: zones (air yards: behind <0, short 0-14, intermediate 15-24, deep 25+), ranks (1 = fewest allowed), picks.
- `backtest.py`: walk-forward check of the picks, saved as `backtest_<season>.json`.
- `turf.jpg`: background artwork only (Higgsfield). Every number and position is drawn from data.

Backtest, weeks 6 on, 2024 to 2026 pooled. A big game is 1.5 times the player's average and at least 20 yards over it.

| Pick | n | Big game | Other regulars | Difference, 95% CI |
|---|---|---|---|---|
| Breakout candidate | 594 | 24.1% | 19.4% | +1.0 to +8.4 points |
| Edge | 684 | 18.6% | 20.0% | -4.7 to +1.8 points |

The snap-share filter was added after a first look at these same seasons (without it, breakout was 21.5% against 18.0%), so the
breakout result still needs fresh weeks. Neither pick was tested against book prices or closing lines. Not an input to any model
or bet card.

Limits: 2026 snap alignment, slot rate and coverage assignments are not public. Player spots are standard for the formation, the
slot receiver is the one with the shortest average target, and 4-3 teams are fitted into the 3-4 view.
