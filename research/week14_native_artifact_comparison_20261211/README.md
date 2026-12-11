# Week 14 player comparison: recovered from the completed replacement run

[Actions run 48823769967](https://github.com/GhostPapii21/nfl-matchup-database/actions/runs/48823769967) · code `2028a73e94947d980f11f2efe9a9f4f3c6b9aac5` · research only. No new simulations were run.

**26 of 26 player-market rows** have both native methods. All nine ZIP digests and archive contents verified. Per method: 2.7 million primary accepted trials across nine games, plus 900,000 separate residual trials. Hosted Bias refused all 27 primary cells.

MC and GR columns give the **unconditional mean (P90)**. The intake column is the board’s original point estimate, not a price or an independently validated benchmark.

| Game | Player | Market | Intake | MC | GR |
|---|---|---|---:|---:|---:|
| BUF–GB | James Cook (BUF) | Rush yards | 111 | 99.0 (162.0) | 107.6 (163.5) |
| ATL–CLE | Bijan Robinson (ATL) | Rush + rec yards | 129 | 100.3 (162.8) | 128.9 (205.3) |
| IND–PHI | Jonathan Taylor (IND) | Rush yards | 92 | 52.0 (95.4) | 75.6 (135.2) |
| IND–PHI | Jonathan Taylor (IND) | Rush + rec yards | 109 | 77.8 (131.0) | 109.8 (178.0) |
| DEN–NYJ | Jonah Coleman (DEN) | Rush yards | 85 | 55.1 (95.0) | 35.4 (63.3) |
| CHI–MIA | Rome Odunze (CHI) | Rec yards | 82 | 58.1 (109.4) | 61.9 (112.2) |
| CHI–MIA | D'Andre Swift (CHI) | Rush + rec yards | 87 | 64.5 (112.0) | 74.9 (113.2) |
| CHI–MIA | Sam Roush (CHI) | Rec yards | 19 | 18.6 (45.4) | 10.8 (26.0) |
| HOU–WAS | Nico Collins (HOU) | Receptions | 5.9 | 4.2 (8.0) | 4.8 (7.0) |
| TB–BAL | Zay Flowers (BAL) | Rec yards | 82 | 52.3 (106.6) | 66.0 (130.0) |
| TB–BAL | Derrick Henry (BAL) | Rush yards | 76 | 58.1 (96.8) | 68.3 (108.2) |
| TB–BAL | Mark Andrews (BAL) | Receptions | 4.2 | 2.6 (5.0) | 2.8 (5.0) |
| TB–BAL | Bucky Irving (TB) | Rush + rec yards | 108 | 129.6 (209.6) | 110.5 (181.1) |
| TB–BAL | Emeka Egbuka (TB) | Rec yards | 58 | 32.9 (73.5) | 22.6 (44.0) |
| TB–BAL | Cade Otton (TB) | Rec yards | 38 | 23.5 (53.6) | 24.1 (49.0) |
| TEN–DET | Tony Pollard (TEN) | Rush + rec yards | 100 | 97.4 (154.0) | 103.2 (158.6) |
| TEN–DET | Carnell Tate (TEN) | Rec yards | 91 | 67.9 (134.8) | 60.6 (115.7) |
| TEN–DET | Carnell Tate (TEN) | Receptions | 6 | 4.8 (9.0) | 3.9 (7.0) |
| TEN–DET | Amon-Ra St. Brown (DET) | Rec yards | 98 | 78.3 (145.5) | 94.7 (151.7) |
| TEN–DET | Amon-Ra St. Brown (DET) | Receptions | 7 | 6.0 (10.0) | 6.9 (10.0) |
| TEN–DET | Jameson Williams (DET) | Rec yards | 75 | 55.0 (115.7) | 68.6 (127.8) |
| TEN–DET | Jahmyr Gibbs (DET) | Rush + rec yards | 143 | 128.2 (203.2) | 167.2 (236.5) |
| NO–CAR | Chuba Hubbard (CAR) | Rush yards | 101 | 92.5 (159.1) | 95.6 (151.9) |
| NO–CAR | Chuba Hubbard (CAR) | Rush + rec yards | 130 | 119.8 (193.4) | 121.2 (185.9) |
| NO–CAR | Tetairoa McMillan (CAR) | Rec yards | 78 | 64.7 (119.7) | 84.7 (137.9) |
| NO–CAR | Jalen Coker (CAR) | Rec yards | 52 | 45.7 (100.4) | 35.5 (77.0) |

## Coverage and limitations

- No newly run simulations, production locks, held-out validation or aligned joint draws.
- Native full-game summaries weight the separate residual bucket with the three primary scripts. Do not combine MC and GR or interpret the native numbers as explicitly injury-conditioned.
- GR counts may be fractional on this engine family; use reported GR receptions as descriptive only, not integer settlement. A missing player or market is not zero.
- The archived 2026 PBP source and game-board inputs are as-run, not necessarily current. No official Sunday inactives are being asserted.
- The game-level experimental lesson adjustments, where recorded, are not a comparison against an unadjusted baseline or a promotion.
- Line probabilities are archived input-line outputs, not fresh or verified book prices.
- 2026 native play-by-play input: `data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet`.
