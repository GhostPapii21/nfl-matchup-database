# MNF CAR 38 – TB 20 graded, ceiling rule v2, engines vs the board (2026-12-01)

Research only. Nothing here sets `projection_ready`.

## 1. What each engine said before the game (`grade.py` → `grade.json`, box score `espn_box.json`, ESPN event 401873094)

| Player | Actual | Book line | sim_v7 mc median / P(ceiling) | spatial median | DOOE median | Board 80-yd watch |
|---|---|---|---|---|---|---|
| Chuba Hubbard rush | 198 (25 car, long 71) | 63.5 | 75 / 28% at 100+ | 61 | 56 | ★★ (42% at 80+) |
| Bucky Irving rush | 144 (15 car, long 69) | 81.5 | 90 / 42% at 100+ | 71 | 55 | ★★★ (52% at 80+) |
| Jalen Coker rec | 162 (7 tgt, long 60) | 44.5 | 24 / 6% at 90+ | 29 | 28 | none |
| Tetairoa McMillan rec | 77 | 54.5 | 52 / 20% at 90+ | 48 | 46 | none (29% at 80+, 1 pt short of ★) |
| Emeka Egbuka rec | 74 (9 tgt) | 34.5 | 22 / 4% at 90+ | 36 | 41 | none |

Why no "strong lean" showed:
- The old ceiling rule (engines/spatial/edges.py) covered **receiving only** and used **spatial only**. It never
  looked at a back, so sim_v7's fat rushing tails for Irving and Hubbard never became a flag.
- The live board's 80-yard watch **did** star Irving ★★★ and Hubbard ★★. Those flags existed, just not under the
  name "strong lean".
- McMillan was at 16% under the old cut of 18%.
- Coker and Egbuka were about 5% in **every** engine and the board. Coker's 162 came on 7 targets with a 60-yard
  catch. Egbuka's 74 came from TB throwing 46 times while trailing by 18. Every engine had TB's targets at or under
  35 at the 90th percentile. No rule built on these engines would have flagged either one.

## 2. Ceiling rule v2 (`ceiling_v2_backtest.py` → `ceiling_v2_backtest.json`, rows `ceiling_rows.parquet`)

- **Receiving:** P(rec yds ≥ 90) is the mean of sim_v7 mc and spatial. Flag at ≥ 0.12.
- **Rushing:** P(rush yds ≥ 100) comes from sim_v7 mc. Flag at ≥ 0.18. In these rows spatial is only priced up to
  80 yards.
- **Strong tier:** twice the cut.

The cut is the smallest one with at least 20 flags whose hit rate is at least 4x the base rate. It was chosen on
**2025 weeks 10–18** only and checked on **2026 weeks 4–12**.

2026 check, all walk-forward:

| | Flags a week | Hit the ceiling | Base rate | Share of all ceiling games flagged |
|---|---|---|---|---|
| Receiving, old rule (spatial, median ≤ 70, P > .18) | 13.8 | 32.3% | 6.5% | 35.1% |
| **Receiving, v2** | 27.6 | **31.0%** | 6.5% | **67.5%** |
| Rushing, old rule | 0 | – | 7.1% | 0% |
| **Rushing, v2** | 8.1 | **35.6%** | 7.1% | **49.1%** |

- The flags catch about twice as many ceiling games at the same hit rate, and backs are now covered.
- About 3 in 10 flags get there, so a flag means "can get there", not "will".
- Calibration on 2026 is reasonable. Receiving 0.2–0.3 said 25%, hit 32%; 0.4+ said 48%, hit 54%.
- 32 of 114 receiving ceiling games and 18 of 53 rushing ones came from players every engine had under 10%. That is the
  Coker case, and no cut reaches it.

Applied to MNF, v2 flags Irving (strong, 42%), Hubbard (28%) and McMillan (19%). Irving and Hubbard got there;
McMillan cleared his line but stopped at 77. Coker and Egbuka stay unflagged.

## 3. Engines vs the live board (`engines_vs_board.py` → `engines_vs_board.json`)

These are the same player-games, walk-forward. Board rows come from `python -m dashboard.backtest_opportunity --seasons 2025 2026`
(`board_backtest_rows.parquet`). Lower Brier is better. The CI is a paired game bootstrap of the best engine minus the board.

| 2026 | Board | sim_v7 | spatial | Blend | Best − board, 90% CI |
|---|---|---|---|---|---|
| Rec yds 70+ (1,256) | 0.0983 | 0.0993 | **0.0965** | 0.0969 | −0.0045 to +0.0011 |
| Rec yds 90+ | 0.0598 | 0.0592 | 0.0586 | **0.0583** | **−0.0028 to −0.0001** |
| Rush yds 80+ (363) | 0.1328 | 0.1364 | **0.1284** | 0.1288 | −0.0149 to +0.0065 |
| Rush yds 100+ | 0.0984 | 0.0988 | – | – | −0.0052 to +0.0058 |

Equal-count ceiling test: each week, flag as many players as v2 does, ranked by each model's own ceiling chance.
- **Receiving 2026:** the engines caught 66 of 94 90-yard games, the board 59.
- **Rushing 2026:** tied, 24 and 24.
- **2025:** receiving tied, 66 vs 67. Rushing went to the engines, 24 vs 18.

Verdict: the engine blend is a small, real improvement on receiving ceilings and no worse elsewhere. It is not a
different picture of the game. Most of the MNF miss was the flag rule, not the models.

## Reproduce

```
PYTHONPATH=. python -m engines.spatial.validate run --weeks 2025:10-18 2026:4-12 --n 4000 \
    --variants V3_plus_def_completion --out runs/spatial_wf/rows_hinge.parquet
PYTHONPATH=. python -m engines.sim_v7.calibration backtest --season 2025 --weeks 10-18 --n 4000 --out bt25.csv   # saved as runs/simv7_wf/bt25.parquet
PYTHONPATH=. python research/mnf_grade_2026-12-01/simv7_bt26_fresh.py      # 2026 wk4-12, w1_12 pbp, fresh games.csv
python research/mnf_grade_2026-12-01/ceiling_v2_backtest.py
python research/mnf_grade_2026-12-01/engines_vs_board.py
python research/mnf_grade_2026-12-01/grade.py
```

Data notes:
- sim_v7's pinned 2026 pbp file (`pbp_2026_w1_11_...`) ends at week 11.
- The committed `data/historical/nflverse/games.csv` has 2026 spreads only through week 6.
- The 2026 sim_v7 rows here use the w1_12 file and a fresh nflverse games.csv (`runs/simv7_wf/games_fresh_20261201.csv`).
  Both pins need refreshing before sim_v7 runs live for week 13.
