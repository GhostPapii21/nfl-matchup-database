# Slip Construction vs Projection Accuracy Report

**SHADOW / REPORT ONLY** · projection_ready=false · generated 2026-12-11 01:33 PM ET

## Sources
| path | rows | last commit (ET) | sha256 |
|---|---|---|---|
| rico_slips/out/legs_graded.csv | 49 | 2026-12-07 06:59 PM ET | e162f37a3f09 |
| rico_slips/out/history_legs_all.csv | 306 | 2026-12-07 06:59 PM ET | 97cd6655d7da |
| rico_slips/data/history_board_tickets.csv | 32 | 2026-12-07 06:59 PM ET | 849620e9bb91 |
| rico_slips/data/history_tickets.csv | 14 | 2026-12-07 06:59 PM ET | 0a90abf137af |
| grading/results/2026_10_WAS_NYG.research.jsonl | unknown | 2026-11-13 03:29 AM ET | 674e72e2e637 |

## Losses: structure vs projection
- Slips: n=51; by status: {'lost': 38, 'cashed_out': 3, 'won': 9, 'unknown': 1}
- Lost slips: n=38; classified (projection on every missed leg): n=3; insufficient projection data: n=35
- Structure-caused (primary bucket structural): 3/3 = 100.0% (95%: 44%-100%)
- Projection-caused (primary = projection_miss): 0/3 = 0.0% (95%: 0%-56%)
- Leg-bloat candidates (5+ legs lost by 1-2 legs, conviction unknown): n=6

| bucket | primary (n) | any label (n) |
|---|---|---|
| over_reach_vs_projection | 3 | 4 |
| game_script_conflict | 0 | 4 |
| leg_bloat | 0 | 0 |
| redundant_exposure | 0 | 11 |
| projection_miss | 0 | 2 |
| insufficient_projection_data | 35 | - |

## Slip hit rate by leg count
| legs | won/settled |
|---|---|
| 1 | unknown (n=0) |
| 2 | unknown (n=0) |
| 3 | 1/1 = 100.0% (95%: 21%-100%) |
| 4 | 0/1 = 0.0% (95%: 0%-79%) |
| 5+ | 8/43 = 18.6% (95%: 10%-33%) |
| unknown | 0/2 = 0.0% (95%: 0%-66%) |

## Leg hit rate by alt-line cushion
| cushion | hit/graded |
|---|---|
| live_or_unknown_timing:ceiling | 14/17 = 82.4% (95%: 59%-94%) |
| live_or_unknown_timing:floor | 1/1 = 100.0% (95%: 21%-100%) |
| live_or_unknown_timing:median | 3/3 = 100.0% (95%: 44%-100%) |
| live_or_unknown_timing:unknown | 103/172 = 59.9% (95%: 52%-67%) |
| pregame:floor | 3/3 = 100.0% (95%: 44%-100%) |
| pregame:median | 0/1 = 0.0% (95%: 0%-79%) |
| pregame:unknown | 31/37 = 83.8% (95%: 69%-92%) |

## Thresholds
~~~json
{
 "over_reach_ratio": 1.0,
 "over_reach_p": 0.5,
 "cushion_floor_max_ratio": 0.85,
 "cushion_ceiling_min_ratio": 1.1,
 "leg_bloat_min_legs": 5,
 "leg_bloat_max_misses": 2,
 "leg_bloat_low_conviction_p": 0.6,
 "redundant_min_slips": 2,
 "script_big_spread": 7.0
}
~~~

## Notes
- Slip rates are wins / settled slips (won+lost). cashed_out and unknown are excluded and counted in by_status.
- Structure vs projection share uses only lost slips with model projection data; the rest are unclassified.
- Cushion needs a model median (or p25/p75); legs without one are 'unknown'. Live legs are split out because the pregame median does not describe a rung picked mid-game.
- A lost slip gets a structure/projection primary only when every missed leg has a model projection; otherwise primary = insufficient_projection_data and any structural labels stay as evidence.
- The same leg listed on several tickets is counted once per ticket in leg-cushion rates.
- Every bucket is small; read the Wilson 95% range, not the point.
