# Slip Construction vs Projection Accuracy Report

**SHADOW / REPORT ONLY** · projection_ready=false · generated 2026-12-11 01:35 PM ET

## Sources
| path | rows | last commit (ET) | sha256 |
|---|---|---|---|
| rico_slips/out/legs_graded.csv | 49 | 2026-12-07 06:59 PM ET | e162f37a3f09 |
| rico_slips/out/history_legs_all.csv | 306 | 2026-12-07 06:59 PM ET | 97cd6655d7da |
| rico_slips/data/history_board_tickets.csv | 32 | 2026-12-07 06:59 PM ET | 849620e9bb91 |
| rico_slips/data/history_tickets.csv | 14 | 2026-12-07 06:59 PM ET | 0a90abf137af |
| grading/results/2026_10_WAS_NYG.research.jsonl | unknown | 2026-11-13 03:29 AM ET | 674e72e2e637 |
| slip_construction/data/settled_fd_20261210_min_ne.json | 6 | 2026-12-11 01:35 PM ET | 1651607d7d3f |

## Losses: structure vs projection
- Slips: n=57; by status: {'lost': 44, 'cashed_out': 3, 'won': 9, 'unknown': 1}
- Lost slips: n=44; classified (projection on every missed leg): n=4; insufficient projection data: n=40
- Structure-caused (primary bucket structural): 4/4 = 100.0% (95%: 51%-100%)
- Projection-caused (primary = projection_miss): 0/4 = 0.0% (95%: 0%-49%)
- Leg-bloat candidates (5+ legs lost by 1-2 legs, conviction unknown): n=8

| bucket | primary (n) | any label (n) |
|---|---|---|
| over_reach_vs_projection | 3 | 7 |
| game_script_conflict | 0 | 4 |
| leg_bloat | 0 | 0 |
| redundant_exposure | 1 | 17 |
| projection_miss | 0 | 6 |
| insufficient_projection_data | 40 | - |

## Redundant exposure (missed legs repeated across slips)
- Derrick Henry 2+ TDs td_2plus 2.0: same rung on 5 slips; player+market missed on 3 lost slips
- Jahmyr Gibbs 2+ TDs td_2plus 2.0: same rung on 7 slips; player+market missed on 4 lost slips
- Jahmyr Gibbs td_1h 1.0: same rung on 2 slips; player+market missed on 2 lost slips
- Jaxon Smith-Njigba anytime TD td_anytime 1.0: same rung on 3 slips; player+market missed on 2 lost slips
- Jaxon Smith-Njigba over 18.5 fantasy pts fantasy 19.0: same rung on 2 slips; player+market missed on 1 lost slips
- Jaylen Waddle receptions 6.0: same rung on 2 slips; player+market missed on 2 lost slips
- Josh Allen or James Cook 2+ TDs td_2plus 2.0: same rung on 2 slips; player+market missed on 1 lost slips
- Lamar Jackson or Derrick Henry 2+ TDs td_2plus 2.0: same rung on 2 slips; player+market missed on 1 lost slips
- Mack Hollins rec_yds 15: same rung on 1 slips; player+market missed on 4 lost slips
- Mack Hollins rec_yds 20: same rung on 1 slips; player+market missed on 4 lost slips
- Mack Hollins rec_yds 25: same rung on 2 slips; player+market missed on 4 lost slips
- Matthew Golden over 39.5 rec yds rec_yds 40.0: same rung on 2 slips; player+market missed on 1 lost slips
- Nabers 60+ yds unknown None: same rung on 2 slips; player+market missed on 2 lost slips
- Rhamondre Stevenson rush_rec_yds 50: same rung on 2 slips; player+market missed on 3 lost slips
- Rhamondre Stevenson rush_rec_yds 60: same rung on 1 slips; player+market missed on 3 lost slips
- T.J. Hockenson rec_yds 50: same rung on 2 slips; player+market missed on 2 lost slips

## Slip-rule violations
- 2026-12-10:fd-5: passing_yards_leg_violates_slip_rule

## Slip hit rate by leg count
| legs | won/settled |
|---|---|
| 1 | unknown (n=0) |
| 2 | unknown (n=0) |
| 3 | 1/1 = 100.0% (95%: 21%-100%) |
| 4 | 0/1 = 0.0% (95%: 0%-79%) |
| 5+ | 8/49 = 16.3% (95%: 8%-29%) |
| unknown | 0/2 = 0.0% (95%: 0%-66%) |

## Leg hit rate by alt-line cushion
| cushion | hit/graded |
|---|---|
| live_or_unknown_timing:ceiling | 15/18 = 83.3% (95%: 61%-94%) |
| live_or_unknown_timing:floor | 8/10 = 80.0% (95%: 49%-94%) |
| live_or_unknown_timing:median | 3/4 = 75.0% (95%: 30%-95%) |
| live_or_unknown_timing:unknown | 109/181 = 60.2% (95%: 53%-67%) |
| pregame:ceiling | 0/3 = 0.0% (95%: 0%-56%) |
| pregame:floor | 7/9 = 77.8% (95%: 45%-94%) |
| pregame:median | 1/2 = 50.0% (95%: 10%-90%) |
| pregame:unknown | 39/49 = 79.6% (95%: 66%-88%) |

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
 "script_big_spread": 7.0,
 "under_cushion_vs_total": 7.0,
 "player_market_min_slips": 3
}
~~~

## Notes
- Slip rates are wins / settled slips (won+lost). cashed_out and unknown are excluded and counted in by_status.
- Structure vs projection share uses only lost slips with model projection data; the rest are unclassified.
- Cushion needs a model median (or p25/p75); legs without one are 'unknown'. Live legs are split out because the pregame median does not describe a rung picked mid-game.
- A lost slip gets a structure/projection primary only when every missed leg has a model projection; otherwise primary = insufficient_projection_data and any structural labels stay as evidence.
- The same leg listed on several tickets is counted once per ticket in leg-cushion rates.
- Every bucket is small; read the Wilson 95% range, not the point.
