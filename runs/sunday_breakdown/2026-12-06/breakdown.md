# Sunday full-game breakdown, 2026-12-06 (Week 13) - DRY RUN
Status: SHADOW_RESEARCH_ONLY_NOT_PROJECTION_READY_NOT_BETTING_ADVICE. Generated 2026-12-11 03:59 PM ET. No picks, no bets, nothing promoted.

## Layers
| layer | status | pulled | note |
|---|---|---|---|
| play_by_play | LIVE | 20261208T1827ET | pbp_2026_w1_13_pulled_20261208T1827ET.parquet; filtered to game_date < slate date for walk-forward |
| sim_v7_pbp_pin | STALE | 2026-12-01 10:07 AM ET | sim_v7 data.py pins 2026 pbp to w1-12; changing the pin is a model-input change (needs Rico's OK) |
| sharp_coverage | LIVE | 2026-12-08_wk13 | Sharp Football Analysis (public table) (updated December 1) |
| nextgen_stats | LIVE | 2026-12-06 06:35 PM ET | NGS via nflverse (receiving/rushing/passing); url https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/ngs_receiving.pa |
| pro_football_reference | LIVE | 2026-12-06 06:35 PM ET | PFR advanced stats via nflverse; url https://github.com/nflverse/nflverse-data/releases/download/pfr_advstats/advstats_week_rec_2026.parquet |
| injuries_nflverse | LIVE | 2026-12-06 06:35 PM ET | nflverse injuries; url https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_2026.parquet |
| injuries_espn | LIVE | 2026-12-06 06:35 PM ET | ESPN injury API; url https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries |
| snap_counts | LIVE | 2026-12-06 06:35 PM ET | nflverse snap counts; url https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_2026.parquet |
| ftn_charting | LIVE | 2026-12-06 06:35 PM ET | FTN charting via nflverse; url https://github.com/nflverse/nflverse-data/releases/download/ftn_charting/ftn_charting_2026.parquet |
| nfl_gamebooks | LIVE | 2026-12-11 03:49 PM ET | 13 week folders (postgame books; context only) |
| film_highlights | LIVE | 2026-12-10 12:46 PM ET | film index + film mechanisms (shadow_quarantined; context only, never shifts numbers) |
| defense_allowed_by_position | LIVE | 2026-12-06 06:37 PM ET | board sides.defense_allowed (pbp-derived) |
| coverage_defenders | LIVE | 2026-12-06 06:37 PM ET | board sides.defenders (PFR coverage) + coverage_profile |
| head_to_head | LIVE | 2026-12-06 06:37 PM ET | board h2h (nflverse schedules) |
| weather | STALE | 2026-12-06 06:36 PM ET | NWS forecast on 10/12 boards; FLAG ONLY, never changes numbers |
| recent_production | LIVE | 2026-12-06 06:37 PM ET | board sides.roles game logs |
| game_script_market | LIVE | 2026-12-06 06:37 PM ET | consensus spread/total (nflverse schedule; not a timestamped book quote) |
| book_prop_lines | LIVE | 2026-12-06 06:31 PM ET | direct free pulls; Odds API not used (paid) |
| lesson_registry | LIVE | 2026-12-10 12:46 PM ET |  |
| lessons_v3_1_weekly | LIVE | 2026-12-10 12:46 PM ET |  |
| structured_player_lessons | LIVE | 2026-12-10 12:46 PM ET |  |

## Lessons loaded (walk-forward, before slate)
- persistent store loaded via /workspace/wt-learning-fix-20261211/learning/lessons_loader.py (53 lessons before 2026-12-06)
- Projection lane: 12 group lessons QUALIFIED/HURT at ord 202613; 489 players with structured lessons; registry lessons 64; film observations 214 (context only).
- Slip lane (slip suggestions only, never projections): rules loaded, 0 slip lessons.

## Dry-run grading (baseline vs overlay vs actual)
~~~
{
 "status": "graded",
 "actuals": "data/historical/nflverse/pbp_2026_w1_13_pulled_20261208T1827ET.parquet (game_date == 2026-12-06)",
 "by_market": {
  "rec_yds": {
   "n": 121,
   "changed": 0,
   "mae_baseline": 22.75,
   "mae_overlay": 22.75
  },
  "receptions": {
   "n": 121,
   "changed": 0,
   "mae_baseline": 1.31,
   "mae_overlay": 1.31
  },
  "rush_yds": {
   "n": 56,
   "changed": 0,
   "mae_baseline": 19.56,
   "mae_overlay": 19.56
  }
 },
 "note": "players with no recorded play are skipped (unknown, not zero); one week is not evidence of skill"
}
~~~

## Slip guardrails (slip lane; analysis only)
- Passing yards never go on a slip.
- RB with carry share under 50% = don't play.
- Weather is a flag only; it never changes a number.
- Max pairwise lift 1.6, max slip lift vs independent 2; max legs {'singles_pairs': 2, 'sgp3': 3, 'ceiling': 4}; min leg probability {'floor_leg': 0.6, 'sgp3_leg': 0.55, 'ceiling_leg': 0.3}.
- Conflict C1_rb_over_vs_pass_volume: RB1 rush over x own pass attempts over lift 0.79 [0.76,0.83], n=3448, 8/8 seasons <1
- Conflict C2_rb_over_vs_qb_over: QB1 pass yds x RB1 rush yds lift 0.91 [0.87,0.95], n=2957 (QB leg banned anyway)
- Conflict C4_two_opp_rb_overs: RB1 x opposing RB1 lift 0.91 [0.85,0.96], n=3110, 7/8 seasons <1
- Conflict C5_wr_over_vs_total_under: R1 rec yds x total under lift 0.88 [0.84,0.91], n=3573, 8/8 seasons <1
- Conflict C6_rb_over_vs_total_over_weak: near independent (lift 1.05 [1.01,1.08]); do not use total over as the script story for an RB leg
- Source: /workspace/sgp-correlation-20261211/research/sgp_correlation/generator_rules.json (file 2026-12-11 01:38 PM ET); proposed rules, NOT adopted (needs Rico's OK).

## BUF @ NE - 2026-12-06 04:25 PM ET
Market: home spread 8.5, total 44.5, implied {'NE': 28.5, 'BUF': 25.5} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 06:37 PM ET).
**Baseline sim: unknown (no sim_v7 output for this game).**
### Expected script
- BUF avg pts by quarter for [4.4, 8.9, 5.0, 9.5] / against [2.6, 5.1, 4.1, 5.6] over 8 games (board, pbp-derived).
- BUF scores most in Q4: late volume, often trailing-script passing.
- NE avg pts by quarter for [4.2, 9.1, 7.0, 7.1] / against [6.4, 7.6, 6.0, 5.1] over 8 games (board, pbp-derived).
- NE scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
### Where the edge comes from (board matchup ranks; not a pick)
- BUF offense vs NE D: wide receiver yards: NE DEFENCE WEAK SPOT (BUF offence ranks 21 of 32, NE defence ranks 30 of 32 (1 = best at its own job))
- BUF offense vs NE D: running back receiving yards: BUF OFFENCE ADVANTAGE (BUF offence ranks 5 of 32, NE defence ranks 24 of 32 (1 = best at its own job))
- BUF offense vs NE D: explosive passes (20+): BUF OFFENCE ADVANTAGE (BUF offence ranks 8 of 32, NE defence ranks 31 of 32 (1 = best at its own job))
- NE offense vs BUF D: tight end yards: NE OFFENCE ADVANTAGE (NE offence ranks 5 of 32, BUF defence ranks 31 of 32 (1 = best at its own job))
- NE offense vs BUF D: explosive runs (15+): BUF DEFENCE STRENGTH (NE offence ranks 12 of 32, BUF defence ranks 2 of 32 (1 = best at its own job))
- NE offense vs BUF D: points: BUF DEFENCE STRENGTH (NE offence ranks 8 of 32, BUF defence ranks 4 of 32 (1 = best at its own job))
### Coverage and key matchups
- NE D: man 0.26, zone 0.678, 2-high 0.481; shells Cover 3 30%, Cover 2 26%, Cover 1 26%; pressure 0.276 [Sharp Football Analysis (public table), updated December 1]
- BUF D: man 0.194, zone 0.736, 2-high 0.489; shells Cover 2 26%, Cover 3 22%, Cover 1 17%; pressure 0.336 [Sharp Football Analysis (public table), updated December 1]
- BUF can target NE CB Christian Gonzalez: 12.9 yds/target (league 7.2); 73% completions allowed; 3 TDs allowed
- BUF can target NE CB Charles Woods: 9.0 yds/target (league 7.2); 3 TDs allowed
- NE can target BUF S Damar Hamlin: 9.3 yds/target (league 7.2)
### Who is likely limited
- BUF RB R.Davis carry share 8% (<50%) -> don't play (Rico's rule)
- NE RB R.Stevenson carry share 49% (<50%) -> don't play (Rico's rule)
- NE RB C.Kiner carry share 28% (<50%) -> don't play (Rico's rule)
- NE RB T.Henderson carry share 15% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- BUF DE T.J. Sanders: Out (Limited Participation in Practice), snap share 0.405, next up Landon Jackson
- BUF CB Christian Benford: Active (Limited Participation in Practice), snap share 0.824, next up Dorian Strong
- BUF WR Keon Coleman: Out (practice unknown), snap share 0.693, next up None
- NE CB Carlton Davis III: Out (Limited Participation in Practice), snap share 0.833, next up Charles Woods
- NE DT Christian Barmore: Out (Did Not Participate In Practice), snap share 0.421, next up DaQuan Jones
- NE C Jared Wilson: Active (Limited Participation in Practice), snap share 0.988, next up Ben Brown
- NE LB Christian Elliss: Active (Limited Participation in Practice), snap share 0.939, next up Darius Muasau
- NE T Will Campbell: Active (Limited Participation in Practice), snap share 0.873, next up Caleb Lomu
- NE G Alijah Vera-Tucker: Active (Limited Participation in Practice), snap share 0.807, next up Walter Rouse
- NE WR Romeo Doubs: Active (Full Participation in Practice), snap share 0.5, next up Mack Hollins
- NE QB Drake Maye: Out (Did Not Participate In Practice), snap share 0.854, next up None
- NE WR A.J. Brown: Injured Reserve (practice unknown), snap share 0.713, next up None
- NE CB Charles Woods: Active (Limited Participation in Practice), snap share 0.5, next up None
### Weather (flag only)
- good: Clean conditions: 1% rain, wind up to 3 mph. (US National Weather Service hourly forecast, 2026-12-06 06:36 PM ET)
### Head to head
- record {'BUF': 3, 'NE': 3} last 6 meetings; last: NE 29, BUF 26
### Film context
- BUF: 12 film observations (b_rb_production 4, d_defense_scheme 2, e_qb_mechanisms 2); shadow_quarantined, context only
- NE: 8 film observations (d_defense_scheme 4, b_rb_production 1, e_qb_mechanisms 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
### What would make this wrong
- Injury: BUF DE T.J. Sanders: Out (Limited Participation in Practice), snap share 0.405, next up Landon Jackson
- Injury: BUF CB Christian Benford: Active (Limited Participation in Practice), snap share 0.824, next up Dorian Strong
- Injury: BUF WR Keon Coleman: Out (practice unknown), snap share 0.693, next up None
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 06:36 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_BUF_NE.json (built 2026-12-06 06:37 PM ET); baseline unknown.

## CAR @ MIN - unknown
Market: home spread -6.5, total 44.5, implied {'MIN': 25.5, 'CAR': 19.0} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 06:37 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 30% (favorite MIN); underdog-chases 0.102; residual (mixed) 0.409.
- sim_v7 median points (mc/bias/gr): MIN_points {'mc': 24.0, 'bias': 24.0, 'gr': 20.195}; CAR_points {'mc': 17.0, 'bias': 17.0, 'gr': 25.835}; total_points {'mc': 43.0, 'bias': 43.0, 'gr': 47.008}
- CAR avg pts by quarter for [2.9, 9.0, 6.6, 6.9] / against [4.8, 10.5, 4.1, 6.4] over 8 games (board, pbp-derived).
- CAR scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- MIN avg pts by quarter for [4.6, 4.8, 1.6, 6.9] / against [2.5, 6.0, 5.2, 3.0] over 8 games (board, pbp-derived).
- MIN scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- CAR offense vs MIN D: wide receiver yards: MIN DEFENCE STRENGTH (CAR offence ranks 13 of 32, MIN defence ranks 5 of 32 (1 = best at its own job))
- CAR offense vs MIN D: tight end yards: MIN DEFENCE STRENGTH (CAR offence ranks 6 of 32, MIN defence ranks 2 of 32 (1 = best at its own job))
- CAR offense vs MIN D: running back receiving yards: MIN DEFENCE STRENGTH (CAR offence ranks 21 of 32, MIN defence ranks 1 of 32 (1 = best at its own job))
- MIN offense vs CAR D: wide receiver yards: CAR DEFENCE WEAK SPOT (MIN offence ranks 25 of 32, CAR defence ranks 26 of 32 (1 = best at its own job))
- MIN offense vs CAR D: running back receiving yards: MIN OFFENCE WEAK SPOT (MIN offence ranks 31 of 32, CAR defence ranks 12 of 32 (1 = best at its own job))
- MIN offense vs CAR D: explosive passes (20+): CAR DEFENCE STRENGTH (MIN offence ranks 21 of 32, CAR defence ranks 3 of 32 (1 = best at its own job))
### Coverage and key matchups
- MIN D: man 0.049, zone 0.861, 2-high 0.666; shells Cover 2 37%, Cover 3 24%, Cover 4 12%; pressure 0.335 [Sharp Football Analysis (public table), updated December 1]
- CAR D: man 0.09, zone 0.86, 2-high 0.428; shells Cover 3 33%, Cover 2 22%, Cover 1 18%; pressure 0.215 [Sharp Football Analysis (public table), updated December 1]
- CAR can target MIN S Josh Metellus: 72% completions allowed; 7 missed tackles
- MIN can target CAR CB Akayleb Evans: 9.9 yds/target (league 7.2)
### Who is likely limited
- CAR RB T.Etienne carry share 10% (<50%) -> don't play (Rico's rule)
- MIN RB J.Mason carry share 38% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- CAR DB Akayleb Evans: Injured Reserve (practice unknown), snap share 0.993, next up None
- CAR T Rasheed Walker: Active (Limited Participation in Practice), snap share 0.989, next up Stone Forsythe
- CAR LB Bobby Okereke: Active (Full Participation in Practice), snap share 0.907, next up Tyrel Dodson
- CAR T Monroe Freeling: Active (Limited Participation in Practice), snap share 0.89, next up Stone Forsythe
- CAR OL Taylor Moton: Injured Reserve (practice unknown), snap share 0.705, next up None
- MIN LB Blake Cashman: Out (Did Not Participate In Practice), snap share 0.95, next up Ivan Pace Jr.
- MIN CB Isaiah Rodgers: Out (Did Not Participate In Practice), snap share 0.763, next up Charles Demmings
- MIN WR Jordan Addison: Active (Limited Participation in Practice), snap share 0.932, next up None
- MIN T Christian Darrisaw: Active (Did Not Participate In Practice), snap share 0.867, next up Ryan Van Demark
- MIN LB Andrew Van Ginkel: Questionable (practice unknown), snap share 0.792, next up Kyle Van Noy
- MIN WR Myles Price: Out (Limited Participation in Practice), snap share 0.232, next up Demond Claiborne
### Weather (flag only)
- good: Indoors: weather is not a factor (unknown, unknown)
### Head to head
- record {'CAR': 1, 'MIN': 5} last 6 meetings; last: MIN 21, CAR 13
### Film context
- CAR: 4 film observations (b_rb_production 1, c_strengths_weaknesses 1, d_defense_scheme 1); shadow_quarantined, context only
- MIN: 7 film observations (d_defense_scheme 3, g_coverage_vs_team_type 2, e_qb_mechanisms 2); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Bryce Young | CAR | pass_yds (never on slips) | 230.823 | 229.931 | 251.33 | 230.823 | 230.82 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tetairoa McMillan | CAR | rec_yds | 55.339 | 54.688 | 81.459 | 55.339 | 55.34 | +0.0% | 34.5 | no lesson for this player/market |
| Jalen Coker | CAR | rec_yds | 34.531 | 34.08 | 31.789 | 34.08 | 34.08 | +0.0% | 23.5 | no lesson for this player/market |
| Darren Waller | CAR | rec_yds | 18.903 | 18.741 | 22.848 | 18.903 | 18.9 | +0.0% | 22.5 | no lesson for this player/market |
| Chuba Hubbard | CAR | rec_yds | 18.679 | 18.485 | 19.868 | 18.679 | 18.68 | +0.0% | 15.5 | no lesson for this player/market |
| Tommy Tremble | CAR | rec_yds | 14.033 | 13.933 | 19.868 | 14.033 | 14.03 | +0.0% | 13.5 | no lesson for this player/market |
| Mitchell Evans | CAR | rec_yds | 11.773 | 11.85 | 10.927 | 11.773 | 11.77 | +0.0% | 28.5 | no lesson for this player/market |
| John Metchie III | CAR | rec_yds | 9.474 | 9.418 | 18.875 | 9.474 | 9.47 | +0.0% | unknown | no lesson for this player/market |
| Trevor Etienne | CAR | rec_yds | 1.876 | 1.905 | 0 | 1.876 | 1.88 | +0.0% | unknown | no lesson for this player/market |
| Tetairoa McMillan | CAR | receptions | 5 | 5 | 5.96 | 5 | 5 | +0.0% | 2.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jalen Coker | CAR | receptions | 3 | 3 | 1.987 | 3 | 3 | +0.0% | 2.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chuba Hubbard | CAR | receptions | 3 | 3 | 3.974 | 3 | 3 | +0.0% | 3.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Darren Waller | CAR | receptions | 2 | 2 | 1.987 | 2 | 2 | +0.0% | 1.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tommy Tremble | CAR | receptions | 2 | 2 | 2.98 | 2 | 2 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Mitchell Evans | CAR | receptions | 1 | 1 | 0.993 | 1 | 1 | +0.0% | 2.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| John Metchie III | CAR | receptions | 1 | 1 | 1.987 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Trevor Etienne | CAR | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chuba Hubbard | CAR | rush_yds | 86.267 | 86.272 | 86.426 | 86.272 | 86.27 | +0.0% | 51.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Trevor Etienne | CAR | rush_yds | 3.967 | 3.999 | 0.993 | 3.967 | 3.97 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Bryce Young | CAR | rush_yds | 0 | 0 | 4.967 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tetairoa McMillan | CAR | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jalen Coker | CAR | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Darren Waller | CAR | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Mitchell Evans | CAR | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tommy Tremble | CAR | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| John Metchie III | CAR | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kirk Cousins | MIN | pass_yds (never on slips) | 219.32 | 218.879 | 210.63 | 218.879 | 218.88 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Justin Jefferson | MIN | rec_yds | 62.538 | 61.997 | 54.421 | 61.997 | 62 | +0.0% | 197.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| T.J. Hockenson | MIN | rec_yds | 38.658 | 38.189 | 48.374 | 38.658 | 38.66 | +0.0% | 72.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Tai Felton | MIN | rec_yds | 12.973 | 12.726 | 9.07 | 12.726 | 12.73 | +0.0% | 29.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Myles Price | MIN | rec_yds | 9.724 | 9.642 | 6.047 | 9.642 | 9.64 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Gavin Bartholomew | MIN | rec_yds | 9.332 | 9.159 | 10.078 | 9.332 | 9.33 | +0.0% | unknown | no lesson for this player/market |
| Jauan Jennings | MIN | rec_yds | 8.448 | 8.187 | 9.07 | 8.448 | 8.45 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Aaron Jones | MIN | rec_yds | 1.759 | 1.667 | 12.094 | 1.759 | 1.76 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jordan Mason | MIN | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Justin Jefferson | MIN | receptions | 6 | 6 | 5.039 | 6 | 6 | +0.0% | 10.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| T.J. Hockenson | MIN | receptions | 4 | 4 | 4.031 | 4 | 4 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tai Felton | MIN | receptions | 1 | 1 | 1.008 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Myles Price | MIN | receptions | 1 | 1 | 1.008 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Gavin Bartholomew | MIN | receptions | 1 | 1 | 1.008 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jauan Jennings | MIN | receptions | 1 | 1 | 1.008 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Aaron Jones | MIN | receptions | 1 | 1 | 2.016 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jordan Mason | MIN | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jordan Mason | MIN | rush_yds | 45.75 | 45.675 | 34.265 | 45.675 | 45.67 | +0.0% | 34.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Aaron Jones | MIN | rush_yds | 35.218 | 35.136 | 52.406 | 35.218 | 35.22 | +0.0% | 66.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kirk Cousins | MIN | rush_yds | 0 | 0 | 17.133 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Justin Jefferson | MIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tai Felton | MIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| T.J. Hockenson | MIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Myles Price | MIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Gavin Bartholomew | MIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jauan Jennings | MIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.102 and residual 0.409; if MIN trails early, RB volume and favorite-side reads invert.
- Injury: CAR DB Akayleb Evans: Injured Reserve (practice unknown), snap share 0.993, next up None
- Injury: CAR T Rasheed Walker: Active (Limited Participation in Practice), snap share 0.989, next up Stone Forsythe
- Injury: CAR LB Bobby Okereke: Active (Full Participation in Practice), snap share 0.907, next up Tyrel Dodson
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_CAR_MIN.json (built 2026-12-06 06:37 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_CAR_MIN.sim_v7.json (file 2026-12-11 03:57 PM ET).

## CIN @ CLE - 2026-12-06 01:00 PM ET
Market: home spread 7, total 39.5, implied {'CLE': 21.5, 'CIN': 22.5} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:36 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 42% (favorite CIN); underdog-chases 0.084; residual (mixed) 0.325.
- sim_v7 median points (mc/bias/gr): CLE_points {'mc': 17.0, 'bias': 17.0, 'gr': 15.954}; CIN_points {'mc': 24.0, 'bias': 24.0, 'gr': 30.679}; total_points {'mc': 43.0, 'bias': 43.0, 'gr': 46.664}
- CIN avg pts by quarter for [2.9, 10.2, 7.6, 8.0] / against [5.0, 3.2, 3.8, 8.1] over 8 games (board, pbp-derived).
- CIN scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- CLE avg pts by quarter for [1.2, 7.9, 2.4, 6.1] / against [7.2, 3.2, 2.1, 7.1] over 8 games (board, pbp-derived).
- CLE scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
### Where the edge comes from (board matchup ranks; not a pick)
- CIN offense vs CLE D: wide receiver yards: CIN OFFENCE STRENGTH (CIN offence ranks 3 of 32, CLE defence ranks 10 of 32 (1 = best at its own job))
- CIN offense vs CLE D: running back rushing yards: CLE DEFENCE WEAK SPOT (CIN offence ranks 27 of 32, CLE defence ranks 23 of 32 (1 = best at its own job))
- CIN offense vs CLE D: explosive runs (15+): CLE DEFENCE WEAK SPOT (CIN offence ranks 28 of 32, CLE defence ranks 25 of 32 (1 = best at its own job))
- CLE offense vs CIN D: tight end yards: CIN DEFENCE WEAK SPOT (CLE offence ranks 11 of 32, CIN defence ranks 23 of 32 (1 = best at its own job))
- CLE offense vs CIN D: running back rushing yards: CLE OFFENCE WEAK SPOT (CLE offence ranks 28 of 32, CIN defence ranks 16 of 32 (1 = best at its own job))
- CLE offense vs CIN D: explosive passes (20+): CLE OFFENCE ADVANTAGE (CLE offence ranks 7 of 32, CIN defence ranks 23 of 32 (1 = best at its own job))
### Coverage and key matchups
- CLE D: man 0.427, zone 0.53, 2-high 0.24; shells Cover 1 35%, Cover 3 27%, Cover 2 20%; pressure 0.349 [Sharp Football Analysis (public table), updated December 1]
- CIN D: man 0.271, zone 0.66, 2-high 0.433; shells Cover 3 32%, Cover 1 25%, Cover 2 20%; pressure 0.299 [Sharp Football Analysis (public table), updated December 1]
- CIN can target CLE CB Myles Harden: 9.3 yds/target (league 7.2)
- CIN can target CLE LB Carson Schwesinger: 8.9 yds/target (league 7.2)
- CLE can target CIN ? DJ Turner: 8.6 yds/target (league 7.2)
- CLE can target CIN ? DJ Ivey: 3 TDs allowed
### Who is likely limited
- CIN RB S.Perine carry share 39% (<50%) -> don't play (Rico's rule)
- CLE RB D.Sampson carry share 13% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- CIN LB Demetrius Knight Jr.: Out (Limited Participation in Practice), snap share 0.786, next up Jack Kiser
- CIN QB Joe Burrow: Active (Limited Participation in Practice), snap share 0.986, next up Joe Flacco
- CIN WR Tee Higgins: Out (Full Participation in Practice), snap share 0.807, next up None
- CLE QB Deshaun Watson: Injured Reserve (practice unknown), snap share 0.99, next up None
- CLE WR Denzel Boston: Active (Did Not Participate In Practice), snap share 0.894, next up KC Concepcion
### Weather (flag only)
- bad: Weather game: 100% rain and wind up to 21 mph. Passing and kicking take a hit; be careful with passing props. (US National Weather Service hourly forecast, 2026-12-06 02:35 PM ET)
### Head to head
- record {'CIN': 4, 'CLE': 2} last 6 meetings; last: CLE 20, CIN 18
### Film context
- CIN: 9 film observations (d_defense_scheme 3, g_coverage_vs_team_type 2, f_receiving_te 2); shadow_quarantined, context only
- CLE: 5 film observations (d_defense_scheme 2, e_qb_mechanisms 1, g_coverage_vs_team_type 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Joe Burrow | CIN | pass_yds (never on slips) | 249.7 | 248.347 | 302.475 | 249.7 | 249.7 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Ja'Marr Chase | CIN | rec_yds | 81.387 | 80.034 | 93.222 | 81.387 | 81.39 | +0.0% | 167.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Andrei Iosivas | CIN | rec_yds | 24.119 | 23.716 | 0 | 23.716 | 23.72 | +0.0% | 53.5 | no lesson for this player/market |
| Chase Brown | CIN | rec_yds | 22.673 | 22.528 | 24.793 | 22.673 | 22.67 | +0.0% | 34.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Mike Gesicki | CIN | rec_yds | 20.213 | 20.195 | 20.826 | 20.213 | 20.21 | +0.0% | 10.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Dohnte Meyers | CIN | rec_yds | 13.82 | 13.568 | 17.851 | 13.82 | 13.82 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jack Endries | CIN | rec_yds | 11.554 | 11.425 | 3.967 | 11.425 | 11.43 | +0.0% | 7.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Drew Sample | CIN | rec_yds | 5.525 | 5.351 | 5.95 | 5.525 | 5.53 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Samaje Perine | CIN | rec_yds | 5.353 | 5.352 | 11.901 | 5.353 | 5.35 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Tahj Brooks | CIN | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Ja'Marr Chase | CIN | receptions | 6 | 6 | 6.942 | 6 | 6 | +0.0% | 11.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chase Brown | CIN | receptions | 4 | 4 | 4.959 | 4 | 4 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Mike Gesicki | CIN | receptions | 2 | 2 | 1.983 | 2 | 2 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Andrei Iosivas | CIN | receptions | 2 | 2 | 0 | 2 | 2 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jack Endries | CIN | receptions | 1 | 1 | 0.992 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Samaje Perine | CIN | receptions | 1 | 1 | 1.983 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Drew Sample | CIN | receptions | 1 | 1 | 0.992 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Dohnte Meyers | CIN | receptions | 1 | 1 | 1.983 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tahj Brooks | CIN | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias) but none QUALIFIED walk-forward -> no shift |
| Chase Brown | CIN | rush_yds | 30.907 | 30.974 | 32.727 | 30.974 | 30.97 | +0.0% | 29.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Samaje Perine | CIN | rush_yds | 26.498 | 26.567 | 38.677 | 26.567 | 26.57 | +0.0% | 32.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tahj Brooks | CIN | rush_yds | 6.768 | 6.737 | 0 | 6.737 | 6.74 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Joe Burrow | CIN | rush_yds | 0.466 | 0.488 | 11.901 | 0.488 | 0.49 | +0.0% | 1.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Ja'Marr Chase | CIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Mike Gesicki | CIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jack Endries | CIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Drew Sample | CIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Dohnte Meyers | CIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Andrei Iosivas | CIN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Shedeur Sanders | CLE | pass_yds (never on slips) | 255.97 | 255.075 | 264.396 | 255.97 | 255.97 | +0.0% | unknown | no lesson for this player/market |
| Harold Fannin Jr. | CLE | rec_yds | 50.973 | 50.288 | 64.852 | 50.973 | 50.97 | +0.0% | 31.5 | no lesson for this player/market |
| KC Concepcion | CLE | rec_yds | 50.212 | 49.464 | 52.879 | 50.212 | 50.21 | +0.0% | 80.5 | no lesson for this player/market |
| Jerry Jeudy | CLE | rec_yds | 32.057 | 31.758 | 30.929 | 31.758 | 31.76 | +0.0% | 4.5 | no lesson for this player/market |
| Dylan Sampson | CLE | rec_yds | 24.897 | 24.798 | 19.954 | 24.798 | 24.8 | +0.0% | 13.5 | no lesson for this player/market |
| Tylan Wallace | CLE | rec_yds | 8.259 | 8.271 | 0 | 8.259 | 8.26 | +0.0% | unknown | no lesson for this player/market |
| Quinshon Judkins | CLE | rec_yds | 7.981 | 7.834 | 12.97 | 7.981 | 7.98 | +0.0% | 7.5 | no lesson for this player/market |
| Malachi Corley | CLE | rec_yds | 3.114 | 2.846 | 0 | 2.846 | 2.85 | +0.0% | unknown | no lesson for this player/market |
| Blake Whiteheart | CLE | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| KC Concepcion | CLE | receptions | 4 | 4 | 3.991 | 4 | 4 | +0.0% | 2.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Harold Fannin Jr. | CLE | receptions | 4 | 4 | 4.989 | 4 | 4 | +0.0% | 4.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Dylan Sampson | CLE | receptions | 3 | 3 | 1.995 | 3 | 3 | +0.0% | 2.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jerry Jeudy | CLE | receptions | 3 | 3 | 1.995 | 3 | 3 | +0.0% | 0.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tylan Wallace | CLE | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Quinshon Judkins | CLE | receptions | 1 | 1 | 1.995 | 1 | 1 | +0.0% | 1.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Malachi Corley | CLE | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Blake Whiteheart | CLE | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Quinshon Judkins | CLE | rush_yds | 54.334 | 54.314 | 35.918 | 54.314 | 54.31 | +0.0% | 30.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Dylan Sampson | CLE | rush_yds | 18.422 | 18.242 | 6.984 | 18.242 | 18.24 | +0.0% | 29.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Shedeur Sanders | CLE | rush_yds | 9.496 | 9.452 | 24.943 | 9.496 | 9.5 | +0.0% | 60.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| KC Concepcion | CLE | rush_yds | 1.771 | 1.728 | 1.995 | 1.771 | 1.77 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Harold Fannin Jr. | CLE | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jerry Jeudy | CLE | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tylan Wallace | CLE | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Malachi Corley | CLE | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Blake Whiteheart | CLE | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.084 and residual 0.325; if CIN trails early, RB volume and favorite-side reads invert.
- Injury: CIN LB Demetrius Knight Jr.: Out (Limited Participation in Practice), snap share 0.786, next up Jack Kiser
- Injury: CIN QB Joe Burrow: Active (Limited Participation in Practice), snap share 0.986, next up Joe Flacco
- Injury: CIN WR Tee Higgins: Out (Full Participation in Practice), snap share 0.807, next up None
- Weather: Weather game: 100% rain and wind up to 21 mph. Passing and kicking take a hit; be careful with passing props. (flag only).
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 02:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_CIN_CLE.json (built 2026-12-06 02:36 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_CIN_CLE.sim_v7.json (file 2026-12-11 03:57 PM ET).

## DET @ ATL - 2026-12-06 01:00 PM ET
Market: home spread 6.5, total 54.5, implied {'ATL': 13.5, 'DET': 24.0} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:36 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 40% (favorite DET); underdog-chases 0.095; residual (mixed) 0.332.
- sim_v7 median points (mc/bias/gr): ATL_points {'mc': 23.0, 'bias': 23.0, 'gr': 17.938}; DET_points {'mc': 27.0, 'bias': 27.0, 'gr': 30.847}; total_points {'mc': 51.0, 'bias': 51.0, 'gr': 49.793}
- DET avg pts by quarter for [3.2, 10.8, 7.6, 7.1] / against [3.4, 4.1, 6.4, 6.6] over 8 games (board, pbp-derived).
- DET scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- ATL avg pts by quarter for [4.2, 5.4, 3.9, 7.0] / against [7.2, 6.8, 4.6, 7.8] over 8 games (board, pbp-derived).
- ATL scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- DET offense vs ATL D: running back receiving yards: DET OFFENCE ADVANTAGE (DET offence ranks 8 of 32, ATL defence ranks 23 of 32 (1 = best at its own job))
- DET offense vs ATL D: running back rushing yards: DET OFFENCE ADVANTAGE (DET offence ranks 2 of 32, ATL defence ranks 31 of 32 (1 = best at its own job))
- DET offense vs ATL D: explosive runs (15+): DET OFFENCE ADVANTAGE (DET offence ranks 2 of 32, ATL defence ranks 25 of 32 (1 = best at its own job))
- ATL offense vs DET D: running back receiving yards: DET DEFENCE WEAK SPOT (ATL offence ranks 24 of 32, DET defence ranks 32 of 32 (1 = best at its own job))
- ATL offense vs DET D: explosive runs (15+): ATL OFFENCE STRENGTH (ATL offence ranks 4 of 32, DET defence ranks 13 of 32 (1 = best at its own job))
- ATL offense vs DET D: points: DET DEFENCE ADVANTAGE (ATL offence ranks 23 of 32, DET defence ranks 10 of 32 (1 = best at its own job))
### Coverage and key matchups
- ATL D: man 0.217, zone 0.703, 2-high 0.333; shells Cover 1 28%, Cover 3 25%, Cover 2 16%; pressure 0.313 [Sharp Football Analysis (public table), updated December 1]
- DET D: man 0.221, zone 0.73, 2-high 0.486; shells Cover 1 28%, Cover 3 28%, Cover 2 17%; pressure 0.303 [Sharp Football Analysis (public table), updated December 1]
- DET can target ATL ? AJ Terrell: 10.0 yds/target (league 7.2); 4 TDs allowed
- DET can target ATL S Xavier Watts: 8.3 yds/target (league 7.2); 75% completions allowed; 7 missed tackles
- ATL can target DET CB Roger McCreary: 3 TDs allowed
- ATL can target DET LB Jack Campbell: 8.3 yds/target (league 7.2); 81% completions allowed
### Who is likely limited
- DET RB S.Vaki carry share 15% (<50%) -> don't play (Rico's rule)
- ATL RB Br.Robinson carry share 12% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- DET LB Jack Campbell: Injured Reserve (practice unknown), snap share 0.943, next up None
- DET DE Derrick Moore: Out (Did Not Participate In Practice), snap share 0.505, next up Eric O'Neill
- DET OT Penei Sewell: Questionable (practice unknown), snap share 0.974, next up Larry Borom
- DET G Tate Ratledge: Active (Limited Participation in Practice), snap share 0.96, next up Miles Frazier
- DET S Brian Branch: Active (Limited Participation in Practice), snap share 0.843, next up Keith Abney II
- DET DL Aidan Hutchinson: Injured Reserve (practice unknown), snap share 0.78, next up None
- DET OL Cade Mays: Injured Reserve (practice unknown), snap share 0.655, next up None
- DET LB Malcolm Rodriguez: Injured Reserve (Did Not Participate In Practice), snap share 0.594, next up None
- DET DE DJ Wonnum: Active (Limited Participation in Practice), snap share None, next up Tyler Lacy
- ATL QB Michael Penix Jr.: Out (Did Not Participate In Practice), snap share 0.994, next up Andy Dalton
- ATL G Matthew Bergeron: Active (Limited Participation in Practice), snap share 1.0, next up Kyle Hinton
- ATL DE Cameron Thomas: Active (Limited Participation in Practice), snap share 0.672, next up Za'Darius Smith
- ATL WR Jahan Dotson: Out (Did Not Participate In Practice), snap share 0.711, next up None
- ATL LB Divine Deablo: Injured Reserve (Limited Participation in Practice), snap share 0.65, next up None
- ATL S Sydney Brown: Questionable (practice unknown), snap share 0.355, next up Billy Bowman Jr.
- ATL S DeMarcco Hellams: Active (Limited Participation in Practice), snap share 0.307, next up Jammie Robinson
- ATL WR Zachariah Branch: Active (Limited Participation in Practice), snap share 0.24, next up Olamide Zaccheaus
### Weather (flag only)
- bad: Weather game: 70% rain and wind up to 15 mph. Passing and kicking take a hit; be careful with passing props. (US National Weather Service hourly forecast, 2026-12-06 02:35 PM ET)
### Head to head
- record {'DET': 3, 'ATL': 3} last 6 meetings; last: ATL 6, DET 20
### Film context
- DET: 6 film observations (b_rb_production 2, f_receiving_te 1, j_team_quality 1); shadow_quarantined, context only
- ATL: 6 film observations (j_team_quality 2, b_rb_production 1, d_defense_scheme 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Michael Penix Jr. | ATL | pass_yds (never on slips) | 205.578 | 204.631 | 208.423 | 205.578 | 205.58 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Drake London | ATL | rec_yds | 72.953 | 72.2 | 71.801 | 72.2 | 72.2 | +0.0% | 59.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Kyle Pitts | ATL | rec_yds | 35.19 | 34.512 | 31.912 | 34.512 | 34.51 | +0.0% | 58.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Bijan Robinson | ATL | rec_yds | 15.959 | 15.85 | 14.959 | 15.85 | 15.85 | +0.0% | 15.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Olamide Zaccheaus | ATL | rec_yds | 7.235 | 7.048 | 0 | 7.048 | 7.05 | +0.0% | 1.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Khalil Herbert | ATL | rec_yds | 5.395 | 5.273 | 0.997 | 5.273 | 5.27 | +0.0% | unknown | no lesson for this player/market |
| Charlie Woerner | ATL | rec_yds | 4.769 | 4.831 | 0 | 4.769 | 4.77 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Chris Blair | ATL | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Beaux Collins | ATL | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Jam Miller | ATL | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Drake London | ATL | receptions | 5 | 5 | 4.986 | 5 | 5 | +0.0% | 4.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kyle Pitts | ATL | receptions | 4 | 4 | 3.989 | 4 | 4 | +0.0% | 3.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Bijan Robinson | ATL | receptions | 3 | 3 | 2.992 | 3 | 3 | +0.0% | 2.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Olamide Zaccheaus | ATL | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 0.5 | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Khalil Herbert | ATL | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Charlie Woerner | ATL | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Blair | ATL | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Beaux Collins | ATL | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jam Miller | ATL | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Bijan Robinson | ATL | rush_yds | 93.545 | 93.33 | 78.782 | 93.33 | 93.33 | +0.0% | 60.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jam Miller | ATL | rush_yds | 7.09 | 7.072 | 0 | 7.072 | 7.07 | +0.0% | unknown | no lesson for this player/market |
| Khalil Herbert | ATL | rush_yds | 2.617 | 2.557 | 0.997 | 2.557 | 2.56 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Michael Penix Jr. | ATL | rush_yds | 0 | 0 | 12.964 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Drake London | ATL | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kyle Pitts | ATL | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Olamide Zaccheaus | ATL | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Blair | ATL | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Charlie Woerner | ATL | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Beaux Collins | ATL | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Jared Goff | DET | pass_yds (never on slips) | 232.221 | 231.474 | 273.911 | 232.221 | 232.22 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Amon-Ra St. Brown | DET | rec_yds | 61.089 | 60.408 | 90.64 | 61.089 | 61.09 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jameson Williams | DET | rec_yds | 43.563 | 43.266 | 63.747 | 43.563 | 43.56 | +0.0% | 20.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Sam LaPorta | DET | rec_yds | 29.892 | 29.586 | 40.838 | 29.892 | 29.89 | +0.0% | 38.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jahmyr Gibbs | DET | rec_yds | 19.805 | 19.585 | 25.897 | 19.805 | 19.8 | +0.0% | 31.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Isaac TeSlaa | DET | rec_yds | 6.062 | 6.053 | 6.972 | 6.062 | 6.06 | +0.0% | 38.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Brock Wright | DET | rec_yds | 4.018 | 4.048 | 3.984 | 4.018 | 4.02 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Sione Vaki | DET | rec_yds | 1.768 | 1.751 | 0 | 1.751 | 1.75 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Tyler Conklin | DET | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jacob Saylors | DET | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Amon-Ra St. Brown | DET | receptions | 5 | 5 | 6.972 | 5 | 5 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jameson Williams | DET | receptions | 3 | 3 | 3.984 | 3 | 3 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jahmyr Gibbs | DET | receptions | 3 | 3 | 3.984 | 3 | 3 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Sam LaPorta | DET | receptions | 3 | 3 | 2.988 | 3 | 3 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Isaac TeSlaa | DET | receptions | 1 | 1 | 0.996 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Sione Vaki | DET | receptions | 1 | 1 | 0.996 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Brock Wright | DET | receptions | 1 | 1 | 0.996 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tyler Conklin | DET | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jacob Saylors | DET | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias) but none QUALIFIED walk-forward -> no shift |
| Jahmyr Gibbs | DET | rush_yds | 99.953 | 99.8 | 139.446 | 99.953 | 99.95 | +0.0% | 80.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Sione Vaki | DET | rush_yds | 13.187 | 13.06 | 17.929 | 13.187 | 13.19 | +0.0% | 35.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jacob Saylors | DET | rush_yds | 1.558 | 1.55 | 0 | 1.55 | 1.55 | +0.0% | unknown | no lesson for this player/market |
| Jared Goff | DET | rush_yds | 0 | 0 | 0.996 | 0 | 0 | +0.0% | 7.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Amon-Ra St. Brown | DET | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jameson Williams | DET | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Sam LaPorta | DET | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Isaac TeSlaa | DET | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Brock Wright | DET | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tyler Conklin | DET | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.095 and residual 0.332; if DET trails early, RB volume and favorite-side reads invert.
- Injury: DET LB Jack Campbell: Injured Reserve (practice unknown), snap share 0.943, next up None
- Injury: DET DE Derrick Moore: Out (Did Not Participate In Practice), snap share 0.505, next up Eric O'Neill
- Injury: DET OT Penei Sewell: Questionable (practice unknown), snap share 0.974, next up Larry Borom
- Weather: Weather game: 70% rain and wind up to 15 mph. Passing and kicking take a hit; be careful with passing props. (flag only).
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 02:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_DET_ATL.json (built 2026-12-06 02:36 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_DET_ATL.sim_v7.json (file 2026-12-11 03:57 PM ET).

## GB @ NO - unknown
Market: home spread 6.5, total 44.5, implied {'NO': 19.0, 'GB': 25.0} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:36 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 41% (favorite GB); underdog-chases 0.194; residual (mixed) 0.235.
- sim_v7 median points (mc/bias/gr): NO_points {'mc': 17.0, 'bias': 17.0, 'gr': 16.931}; GB_points {'mc': 24.0, 'bias': 24.0, 'gr': 23.989}; total_points {'mc': 43.0, 'bias': 43.0, 'gr': 40.92}
- GB avg pts by quarter for [5.5, 7.6, 7.6, 2.1] / against [3.2, 6.5, 4.2, 5.5] over 8 games (board, pbp-derived).
- GB scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- NO avg pts by quarter for [0.4, 5.5, 4.9, 6.2] / against [4.5, 6.5, 3.6, 8.8] over 8 games (board, pbp-derived).
- NO scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- GB offense vs NO D: wide receiver yards: GB OFFENCE STRENGTH (GB offence ranks 4 of 32, NO defence ranks 18 of 32 (1 = best at its own job))
- GB offense vs NO D: running back rushing yards: GB OFFENCE WEAK SPOT (GB offence ranks 32 of 32, NO defence ranks 22 of 32 (1 = best at its own job))
- GB offense vs NO D: explosive passes (20+): GB OFFENCE ADVANTAGE (GB offence ranks 2 of 32, NO defence ranks 26 of 32 (1 = best at its own job))
- NO offense vs GB D: tight end yards: GB DEFENCE ADVANTAGE (NO offence ranks 31 of 32, GB defence ranks 5 of 32 (1 = best at its own job))
- NO offense vs GB D: running back rushing yards: NO OFFENCE WEAK SPOT (NO offence ranks 28 of 32, GB defence ranks 20 of 32 (1 = best at its own job))
- NO offense vs GB D: explosive passes (20+): NO OFFENCE WEAK SPOT (NO offence ranks 28 of 32, GB defence ranks 12 of 32 (1 = best at its own job))
### Coverage and key matchups
- NO D: man 0.17, zone 0.74, 2-high 0.321; shells Cover 3 40%, Cover 1 16%, Cover 2 15%; pressure 0.283 [Sharp Football Analysis (public table), updated December 1]
- GB D: man 0.135, zone 0.784, 2-high 0.602; shells Cover 3 34%, Cover 2 28%, Cover 1 17%; pressure 0.307 [Sharp Football Analysis (public table), updated December 1]
- GB can target NO CB Martin Emerson: 8.8 yds/target (league 7.2); 7 missed tackles
- GB can target NO CB Quincy Riley: 9.5 yds/target (league 7.2)
- GB can target NO S Justin Reid: 11.5 yds/target (league 7.2)
### Who is likely limited
- GB RB K.Johnson carry share 27% (<50%) -> don't play (Rico's rule)
- GB RB M.Lloyd carry share 22% (<50%) -> don't play (Rico's rule)
- GB RB J.Jacobs carry share 21% (<50%) -> don't play (Rico's rule)
- GB RB P.Strong carry share 14% (<50%) -> don't play (Rico's rule)
- NO RB K.Miller carry share 26% (<50%) -> don't play (Rico's rule)
- NO RB T.Etienne carry share 22% (<50%) -> don't play (Rico's rule)
- NO RB A.Kamara carry share 19% (<50%) -> don't play (Rico's rule)
- NO RB A.Estime carry share 16% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- GB G Kevin Zeitler: Out (Limited Participation in Practice), snap share 0.41, next up Aaron Banks
- GB LB Zaire Franklin: Active (Full Participation in Practice), snap share 0.977, next up Nick Niemann
- GB CB Keisean Nixon: Active (Limited Participation in Practice), snap share 0.959, next up Benjamin St-Juste
- GB WR Christian Watson: Active (Limited Participation in Practice), snap share 0.731, next up Matthew Golden
- GB S Javon Bullard: Active (Limited Participation in Practice), snap share 0.679, next up Kamal Hadden
- GB LB Lukas Van Ness: Active (Limited Participation in Practice), snap share 0.599, next up Brenton Cox Jr.
- GB RB Josh Jacobs: Active (Limited Participation in Practice), snap share 0.46, next up Kaleb Johnson
- GB LB Edgerrin Cooper: Injured Reserve (practice unknown), snap share 0.54, next up None
- GB WR Matthew Golden: Active (Limited Participation in Practice), snap share 0.826, next up None
- NO QB Tyler Shough: Out (Did Not Participate In Practice), snap share 0.984, next up Spencer Rattler
- NO T Asim Richards: Out (Full Participation in Practice), snap share 0.942, next up None
- NO DT Nathan Shepherd: Out (practice unknown), snap share 0.453, next up Khristian Boyd
- NO CB Quincy Riley: Out (Limited Participation in Practice), snap share 0.526, next up None
- NO CB Martin Emerson Jr.: Out (practice unknown), snap share None, next up Quincy Riley
- NO CB Martin Emerson: Questionable (Did Not Participate In Practice), snap share 0.72, next up None
- NO WR Barion Brown: Questionable (practice unknown), snap share None, next up Bryce Lance
### Weather (flag only)
- good: Indoors: weather is not a factor (unknown, unknown)
### Head to head
- record {'GB': 3, 'NO': 3} last 6 meetings; last: NO 0, GB 34
### Film context
- GB: 10 film observations (d_defense_scheme 5, g_coverage_vs_team_type 2, f_receiving_te 1); shadow_quarantined, context only
- NO: 3 film observations (b_rb_production 1, f_receiving_te 1, d_defense_scheme 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Jordan Love | GB | pass_yds (never on slips) | 245.86 | 244.211 | 270.902 | 245.86 | 245.86 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Matthew Golden | GB | rec_yds | 53.746 | 53.304 | 53.981 | 53.746 | 53.75 | +0.0% | 51.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Christian Watson | GB | rec_yds | 50.381 | 49.715 | 86.969 | 50.381 | 50.38 | +0.0% | 55.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Tucker Kraft | GB | rec_yds | 22.55 | 22.28 | 31.988 | 22.55 | 22.55 | +0.0% | 29.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Savion Williams | GB | rec_yds | 12.581 | 12.423 | 14.995 | 12.581 | 12.58 | +0.0% | 26.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Pierre Strong | GB | rec_yds | 7.362 | 7.341 | 3.999 | 7.341 | 7.34 | +0.0% | unknown | no lesson for this player/market |
| Bo Melton | GB | rec_yds | 3.022 | 2.944 | 0 | 2.944 | 2.94 | +0.0% | unknown | no lesson for this player/market |
| Kaleb Johnson | GB | rec_yds | 2.707 | 2.689 | 0 | 2.689 | 2.69 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| MarShawn Lloyd | GB | rec_yds | 1.49 | 1.591 | 9.996 | 1.591 | 1.59 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Chris Brooks | GB | rec_yds | 0.734 | 0.698 | 0 | 0.698 | 0.7 | +0.0% | unknown | no lesson for this player/market |
| J. Michael Sturdivant | GB | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Matthew Golden | GB | receptions | 4 | 4 | 4.998 | 4 | 4 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Christian Watson | GB | receptions | 3 | 3 | 4.998 | 3 | 3 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tucker Kraft | GB | receptions | 3 | 3 | 3.999 | 3 | 3 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Savion Williams | GB | receptions | 1 | 1 | 1.999 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Brooks | GB | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| MarShawn Lloyd | GB | receptions | 1 | 1 | 1.999 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Bo Melton | GB | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kaleb Johnson | GB | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Pierre Strong | GB | receptions | 1 | 1 | 1 | 1 | 1 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| J. Michael Sturdivant | GB | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kaleb Johnson | GB | rush_yds | 22.71 | 22.83 | 15.994 | 22.71 | 22.71 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| MarShawn Lloyd | GB | rush_yds | 8.256 | 8.24 | 12.995 | 8.256 | 8.26 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Pierre Strong | GB | rush_yds | 6.712 | 6.67 | 1.999 | 6.67 | 6.67 | +0.0% | unknown | no lesson for this player/market |
| Savion Williams | GB | rush_yds | 3.33 | 3.404 | 4.998 | 3.404 | 3.4 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Brooks | GB | rush_yds | 1.517 | 1.554 | 0 | 1.517 | 1.52 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jordan Love | GB | rush_yds | 0.337 | 0.321 | 0 | 0.321 | 0.32 | +0.0% | 0.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Matthew Golden | GB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Christian Watson | GB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tucker Kraft | GB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| J. Michael Sturdivant | GB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Bo Melton | GB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tyler Shough | NO | pass_yds (never on slips) | 213.623 | 213.015 | 255.171 | 213.623 | 213.62 | +0.0% | unknown | no lesson for this player/market |
| Chris Olave | NO | rec_yds | 55.183 | 54.53 | 90.705 | 55.183 | 55.18 | +0.0% | 35.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Devaughn Vele | NO | rec_yds | 27.573 | 27.249 | 46.848 | 27.573 | 27.57 | +0.0% | 30.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jordyn Tyson | NO | rec_yds | 23.294 | 23.044 | 14.951 | 23.044 | 23.04 | +0.0% | 52.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Alvin Kamara | NO | rec_yds | 9.589 | 9.593 | 16.945 | 9.593 | 9.59 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Noah Fant | NO | rec_yds | 7.603 | 7.552 | 6.977 | 7.552 | 7.55 | +0.0% | 10.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Travis Etienne | NO | rec_yds | 6.595 | 6.65 | 1.994 | 6.595 | 6.59 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| CJ Donaldson | NO | rec_yds | 3.037 | 2.993 | 2.99 | 2.993 | 2.99 | +0.0% | unknown | no lesson for this player/market |
| Oscar Delp | NO | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Audric Estimé | NO | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Barion Brown | NO | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Chris Olave | NO | receptions | 5 | 5 | 6.977 | 5 | 5 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Devaughn Vele | NO | receptions | 3 | 3 | 4.984 | 3 | 3 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jordyn Tyson | NO | receptions | 2 | 2 | 1.994 | 2 | 2 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Alvin Kamara | NO | receptions | 2 | 2 | 2.99 | 2 | 2 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Travis Etienne | NO | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Noah Fant | NO | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| CJ Donaldson | NO | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Oscar Delp | NO | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Audric Estimé | NO | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Barion Brown | NO | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Travis Etienne | NO | rush_yds | 28.181 | 28.412 | 12.958 | 28.181 | 28.18 | +0.0% | 88.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Audric Estimé | NO | rush_yds | 17.469 | 17.448 | 7.974 | 17.448 | 17.45 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tyler Shough | NO | rush_yds | 4.433 | 4.431 | 17.942 | 4.433 | 4.43 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Alvin Kamara | NO | rush_yds | 4.273 | 4.285 | 9.968 | 4.285 | 4.29 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| CJ Donaldson | NO | rush_yds | 0.835 | 0.78 | 8.971 | 0.835 | 0.83 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Olave | NO | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jordyn Tyson | NO | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Devaughn Vele | NO | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Noah Fant | NO | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Oscar Delp | NO | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Barion Brown | NO | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.194 and residual 0.235; if GB trails early, RB volume and favorite-side reads invert.
- Injury: GB G Kevin Zeitler: Out (Limited Participation in Practice), snap share 0.41, next up Aaron Banks
- Injury: GB LB Zaire Franklin: Active (Full Participation in Practice), snap share 0.977, next up Nick Niemann
- Injury: GB CB Keisean Nixon: Active (Limited Participation in Practice), snap share 0.959, next up Benjamin St-Juste
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_GB_NO.json (built 2026-12-06 02:36 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_GB_NO.sim_v7.json (file 2026-12-11 03:57 PM ET).

## HOU @ PIT - 2026-12-06 08:20 PM ET
Market: home spread 2.5, total 36.5, implied {'PIT': 17.0, 'HOU': 19.5} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 08:27 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 26% (favorite HOU); underdog-chases 0.12; residual (mixed) 0.377.
- sim_v7 median points (mc/bias/gr): PIT_points {'mc': 17.0, 'bias': 17.0, 'gr': 24.925}; HOU_points {'mc': 20.0, 'bias': 20.0, 'gr': 26.939}; total_points {'mc': 40.0, 'bias': 40.0, 'gr': 51.86}
- HOU avg pts by quarter for [6.6, 8.8, 6.4, 6.8] / against [3.2, 5.8, 4.8, 6.8] over 8 games (board, pbp-derived).
- HOU scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- PIT avg pts by quarter for [4.8, 6.9, 2.9, 8.1] / against [3.1, 10.0, 2.4, 2.8] over 8 games (board, pbp-derived).
- PIT scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- HOU offense vs PIT D: wide receiver yards: HOU OFFENCE STRENGTH (HOU offence ranks 2 of 32, PIT defence ranks 20 of 32 (1 = best at its own job))
- HOU offense vs PIT D: running back receiving yards: PIT DEFENCE WEAK SPOT (HOU offence ranks 27 of 32, PIT defence ranks 31 of 32 (1 = best at its own job))
- HOU offense vs PIT D: running back rushing yards: PIT DEFENCE ADVANTAGE (HOU offence ranks 24 of 32, PIT defence ranks 1 of 32 (1 = best at its own job))
- PIT offense vs HOU D: wide receiver yards: HOU DEFENCE WEAK SPOT (PIT offence ranks 24 of 32, HOU defence ranks 28 of 32 (1 = best at its own job))
- PIT offense vs HOU D: tight end yards: HOU DEFENCE STRENGTH (PIT offence ranks 18 of 32, HOU defence ranks 3 of 32 (1 = best at its own job))
- PIT offense vs HOU D: explosive passes (20+): HOU DEFENCE WEAK SPOT (PIT offence ranks 18 of 32, HOU defence ranks 25 of 32 (1 = best at its own job))
### Coverage and key matchups
- PIT D: man 0.142, zone 0.797, 2-high 0.507; shells Cover 3 29%, Cover 1 24%, Cover 2 21%; pressure 0.295 [Sharp Football Analysis (public table), updated December 1]
- HOU D: man 0.139, zone 0.817, 2-high 0.429; shells Cover 1 29%, Cover 2 23%, Cover 3 22%; pressure 0.3 [Sharp Football Analysis (public table), updated December 1]
- PIT can target HOU CB Derek Stingley Jr.: 9.9 yds/target (league 7.2); 7 missed tackles
- PIT can target HOU S Calen Bullock: 12.0 yds/target (league 7.2)
### Who is likely limited
- HOU RB W.Marks carry share 48% (<50%) -> don't play (Rico's rule)
- HOU RB D.Montgomery carry share 28% (<50%) -> don't play (Rico's rule)
- PIT RB R.Dowdle carry share 28% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- HOU LB Azeez Al-Shaair: Injured Reserve (practice unknown), snap share 0.948, next up None
- HOU OT Braden Smith: Out (practice unknown), snap share 0.767, next up Trent Brown
- HOU DE Danielle Hunter: Out (Did Not Participate In Practice), snap share 0.73, next up Jadeveon Clowney
- HOU LB Jake Hansen: Out (Did Not Participate In Practice), snap share 0.604, next up Caleb Johnson
- HOU LB Jacob Hummel: Out (Did Not Participate In Practice), snap share 0.71, next up None
- HOU WR Nikko Remigio: Out (Did Not Participate In Practice), snap share None, next up Tremon Smith
- PIT TE Pat Freiermuth: Active (Full Participation in Practice), snap share 0.635, next up Darnell Washington
- PIT OL Mason McCormick: Injured Reserve (practice unknown), snap share 0.89, next up None
- PIT WR Kaden Wetjen: Out (practice unknown), snap share None, next up Max Hurleman
- PIT WR Michael Pittman: Questionable (Full Participation in Practice), snap share 0.55, next up None
### Weather (flag only)
- bad: Weather game: 94% rain and wind up to 16 mph. Passing and kicking take a hit; be careful with passing props. (US National Weather Service hourly forecast, 2026-12-06 08:27 PM ET)
### Head to head
- record {'HOU': 3, 'PIT': 3} last 6 meetings; last: HOU 30, PIT 6
### Film context
- HOU: 6 film observations (g_coverage_vs_team_type 3, b_rb_production 1, f_receiving_te 1); shadow_quarantined, context only
- PIT: 7 film observations (b_rb_production 2, e_qb_mechanisms 2, d_defense_scheme 2); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| C.J. Stroud | HOU | pass_yds (never on slips) | 227.316 | 226.495 | 262.527 | 227.316 | 227.32 | +0.0% | unknown | no lesson for this player/market |
| Nico Collins | HOU | rec_yds | 57.952 | 57.61 | 67.878 | 57.952 | 57.95 | +0.0% | 56.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Xavier Hutchinson | HOU | rec_yds | 26.336 | 25.971 | 30.944 | 26.336 | 26.34 | +0.0% | 22.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Tank Dell | HOU | rec_yds | 25.826 | 25.564 | 8.984 | 25.564 | 25.56 | +0.0% | 26.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Dalton Schultz | HOU | rec_yds | 17.399 | 17.015 | 20.962 | 17.399 | 17.4 | +0.0% | 23.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| David Montgomery | HOU | rec_yds | 9.006 | 8.9 | 0 | 8.9 | 8.9 | +0.0% | 9.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Woody Marks | HOU | rec_yds | 8.766 | 8.683 | 10.98 | 8.766 | 8.77 | +0.0% | 10.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Marlin Klein | HOU | rec_yds | 3.926 | 3.81 | 0 | 3.81 | 3.81 | +0.0% | unknown | no lesson for this player/market |
| Emari Demercado | HOU | rec_yds | 3.122 | 3.204 | 0 | 3.122 | 3.12 | +0.0% | unknown | no lesson for this player/market |
| Nico Collins | HOU | receptions | 5 | 4 | 4.991 | 4.991 | 4.99 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Xavier Hutchinson | HOU | receptions | 2 | 2 | 2.995 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tank Dell | HOU | receptions | 2 | 2 | 0.998 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Dalton Schultz | HOU | receptions | 2 | 2 | 1.996 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| David Montgomery | HOU | receptions | 2 | 2 | 0 | 2 | 2 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Woody Marks | HOU | receptions | 1 | 1 | 0.998 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Marlin Klein | HOU | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Emari Demercado | HOU | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Woody Marks | HOU | rush_yds | 26.286 | 26.472 | 37.932 | 26.472 | 26.47 | +0.0% | 25.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| David Montgomery | HOU | rush_yds | 23.423 | 23.279 | 15.971 | 23.279 | 23.28 | +0.0% | 40.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Emari Demercado | HOU | rush_yds | 9.575 | 9.525 | 3.993 | 9.525 | 9.53 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Xavier Hutchinson | HOU | rush_yds | 1.131 | 1.187 | 0 | 1.131 | 1.13 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| C.J. Stroud | HOU | rush_yds | 0 | 0 | 11.978 | 0 | 0 | +0.0% | 12.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Nico Collins | HOU | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tank Dell | HOU | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Dalton Schultz | HOU | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Marlin Klein | HOU | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Mason Rudolph | PIT | pass_yds (never on slips) | 200.196 | 199.299 | 222.465 | 200.196 | 200.2 | +0.0% | unknown | no lesson for this player/market |
| Germie Bernard | PIT | rec_yds | 27.274 | 26.504 | 36.911 | 27.274 | 27.27 | +0.0% | 23.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| DK Metcalf | PIT | rec_yds | 26.272 | 26.033 | 50.878 | 26.272 | 26.27 | +0.0% | 32.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Pat Freiermuth | PIT | rec_yds | 15.463 | 15.166 | 25.938 | 15.463 | 15.46 | +0.0% | 15.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Max Hurleman | PIT | rec_yds | 14.953 | 14.842 | 0 | 14.842 | 14.84 | +0.0% | unknown | no lesson for this player/market |
| Darnell Washington | PIT | rec_yds | 11.634 | 11.494 | 17.957 | 11.634 | 11.63 | +0.0% | 13.5 | no lesson for this player/market |
| Roman Wilson | PIT | rec_yds | 10.818 | 10.479 | 4.988 | 10.479 | 10.48 | +0.0% | 2.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jaylen Warren | PIT | rec_yds | 9.997 | 9.811 | 20.95 | 9.997 | 10 | +0.0% | 15.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Rico Dowdle | PIT | rec_yds | 8.618 | 8.524 | 8.978 | 8.618 | 8.62 | +0.0% | 8.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Lew Nichols III | PIT | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Travis Homer | PIT | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Germie Bernard | PIT | receptions | 3 | 3 | 3.99 | 3 | 3 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| DK Metcalf | PIT | receptions | 2 | 2 | 3.99 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jaylen Warren | PIT | receptions | 2 | 2 | 2.993 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Pat Freiermuth | PIT | receptions | 2 | 2 | 2.993 | 2 | 2 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Rico Dowdle | PIT | receptions | 2 | 2 | 0.998 | 2 | 2 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Max Hurleman | PIT | receptions | 2 | 2 | 0 | 2 | 2 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Roman Wilson | PIT | receptions | 1 | 1 | 0.998 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Darnell Washington | PIT | receptions | 1 | 1 | 1.995 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Lew Nichols III | PIT | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Travis Homer | PIT | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias) but none QUALIFIED walk-forward -> no shift |
| Jaylen Warren | PIT | rush_yds | 38.267 | 38.167 | 76.815 | 38.267 | 38.27 | +0.0% | 62.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Rico Dowdle | PIT | rush_yds | 20.823 | 20.75 | 27.933 | 20.823 | 20.82 | +0.0% | 36.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Lew Nichols III | PIT | rush_yds | 3.551 | 3.412 | 0 | 3.412 | 3.41 | +0.0% | unknown | no lesson for this player/market |
| Mason Rudolph | PIT | rush_yds | 0.066 | 0.017 | 0 | 0.017 | 0.02 | +0.0% | 7.5 | no lesson for this player/market |
| Germie Bernard | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| DK Metcalf | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Pat Freiermuth | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Max Hurleman | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Roman Wilson | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Darnell Washington | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Travis Homer | PIT | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.12 and residual 0.377; if HOU trails early, RB volume and favorite-side reads invert.
- Injury: HOU LB Azeez Al-Shaair: Injured Reserve (practice unknown), snap share 0.948, next up None
- Injury: HOU OT Braden Smith: Out (practice unknown), snap share 0.767, next up Trent Brown
- Injury: HOU DE Danielle Hunter: Out (Did Not Participate In Practice), snap share 0.73, next up Jadeveon Clowney
- Weather: Weather game: 94% rain and wind up to 16 mph. Passing and kicking take a hit; be careful with passing props. (flag only).
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 08:27 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_HOU_PIT.json (built 2026-12-06 08:27 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_HOU_PIT.sim_v7.json (file 2026-12-11 03:57 PM ET).

## JAX @ CHI - 2026-12-06 01:00 PM ET
Market: home spread -3, total 42.5, implied {'CHI': 14.5, 'JAX': 17.5} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:36 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 25% (favorite CHI); underdog-chases 0.136; residual (mixed) 0.404.
- sim_v7 median points (mc/bias/gr): CHI_points {'mc': 24.0, 'bias': 24.0, 'gr': 27.049}; JAX_points {'mc': 21.0, 'bias': 20.0, 'gr': 26.988}; total_points {'mc': 47.0, 'bias': 47.0, 'gr': 54.045}
- JAX avg pts by quarter for [5.5, 10.6, 5.0, 9.1] / against [3.8, 5.9, 5.5, 3.8] over 8 games (board, pbp-derived).
- JAX scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- CHI avg pts by quarter for [6.9, 7.8, 6.5, 5.4] / against [1.2, 9.0, 4.1, 8.0] over 8 games (board, pbp-derived).
- CHI scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
### Where the edge comes from (board matchup ranks; not a pick)
- JAX offense vs CHI D: wide receiver yards: JAX OFFENCE ADVANTAGE (JAX offence ranks 5 of 32, CHI defence ranks 24 of 32 (1 = best at its own job))
- JAX offense vs CHI D: explosive passes (20+): JAX OFFENCE STRENGTH (JAX offence ranks 2 of 32, CHI defence ranks 17 of 32 (1 = best at its own job))
- JAX offense vs CHI D: passing yards: JAX OFFENCE ADVANTAGE (JAX offence ranks 3 of 32, CHI defence ranks 23 of 32 (1 = best at its own job))
- CHI offense vs JAX D: wide receiver yards: CHI OFFENCE ADVANTAGE (CHI offence ranks 10 of 32, JAX defence ranks 25 of 32 (1 = best at its own job))
- CHI offense vs JAX D: tight end yards: JAX DEFENCE STRENGTH (CHI offence ranks 9 of 32, JAX defence ranks 1 of 32 (1 = best at its own job))
- CHI offense vs JAX D: running back rushing yards: JAX DEFENCE STRENGTH (CHI offence ranks 12 of 32, JAX defence ranks 5 of 32 (1 = best at its own job))
### Coverage and key matchups
- CHI D: man 0.248, zone 0.698, 2-high 0.486; shells Cover 1 31%, Cover 2 25%, Cover 3 23%; pressure 0.283 [Sharp Football Analysis (public table), updated December 1]
- JAX D: man 0.18, zone 0.766, 2-high 0.534; shells Cover 3 30%, Cover 2 26%, Cover 1 16%; pressure 0.268 [Sharp Football Analysis (public table), updated December 1]
- JAX can target CHI CB Jaylon Johnson: 9.9 yds/target (league 7.2); 7 missed tackles
- JAX can target CHI ? Cameron Lewis: 9.3 yds/target (league 7.2); 73% completions allowed
- JAX can target CHI CB Malik Muhammad: 10.3 yds/target (league 7.2)
- CHI can target JAX WR Travis Hunter: 9.0 yds/target (league 7.2)
### Who is likely limited
- JAX RB C.Rodriguez carry share 27% (<50%) -> don't play (Rico's rule)
- JAX RB A.Abdullah carry share 10% (<50%) -> don't play (Rico's rule)
- CHI RB K.Monangai carry share 20% (<50%) -> don't play (Rico's rule)
- CHI RB R.Johnson carry share 13% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- JAX WR Parker Washington: Out (Did Not Participate In Practice), snap share 0.756, next up Jakobi Meyers
- JAX TE Brenton Strange: Out (Did Not Participate In Practice), snap share 0.741, next up Nate Boerkircher
- JAX RB Bhayshul Tuten: Out (Did Not Participate In Practice), snap share 0.549, next up Chris Rodriguez Jr.
- JAX T Walker Little: Injured Reserve (Did Not Participate In Practice), snap share 0.826, next up None
- JAX OL Anton Harrison: Injured Reserve (practice unknown), snap share 0.79, next up None
- JAX DB Eric Murray: Injured Reserve (practice unknown), snap share 0.785, next up None
- JAX CB Jarrian Jones: Injured Reserve (Did Not Participate In Practice), snap share 0.683, next up None
- JAX G Wyatt Milum: Out (Did Not Participate In Practice), snap share 0.21, next up Daniel Faalele
- CHI TE Colston Loveland: Out (Did Not Participate In Practice), snap share 0.782, next up Sam Roush
- CHI CB Kyler Gordon: Out (Limited Participation in Practice), snap share 0.565, next up Josh Blackwell
- CHI T Darnell Wright: Active (Did Not Participate In Practice), snap share 0.995, next up Theo Benedet
- CHI TE Cole Kmet: Injured Reserve (practice unknown), snap share 0.61, next up None
### Weather (flag only)
- bad: Weather game: 95% rain and wind up to 15 mph. Passing and kicking take a hit; be careful with passing props. (US National Weather Service hourly forecast, 2026-12-06 02:35 PM ET)
### Head to head
- record {'JAX': 2, 'CHI': 4} last 6 meetings; last: JAX 16, CHI 35
### Film context
- JAX: 7 film observations (b_rb_production 3, d_defense_scheme 2, e_qb_mechanisms 1); shadow_quarantined, context only
- CHI: 7 film observations (g_coverage_vs_team_type 2, b_rb_production 2, d_defense_scheme 2); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Caleb Williams | CHI | pass_yds (never on slips) | 234.204 | 233.108 | 267.384 | 234.204 | 234.2 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Luther Burden III | CHI | rec_yds | 51.173 | 50.568 | 60.086 | 51.173 | 51.17 | +0.0% | 44.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Rome Odunze | CHI | rec_yds | 50.977 | 50.421 | 65.094 | 50.977 | 50.98 | +0.0% | 74.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Kalif Raymond | CHI | rec_yds | 18.852 | 18.796 | 9.013 | 18.796 | 18.8 | +0.0% | 14.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| D'Andre Swift | CHI | rec_yds | 16.28 | 16.268 | 23.033 | 16.28 | 16.28 | +0.0% | 5.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Stephen Carlson | CHI | rec_yds | 10.914 | 10.659 | 0 | 10.659 | 10.66 | +0.0% | 5.5 | no lesson for this player/market |
| Zavion Thomas | CHI | rec_yds | 10.622 | 10.484 | 4.006 | 10.484 | 10.48 | +0.0% | unknown | no lesson for this player/market |
| Sam Roush | CHI | rec_yds | 9.881 | 9.711 | 8.012 | 9.711 | 9.71 | +0.0% | 9.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Salvon Ahmed | CHI | rec_yds | 1.534 | 1.505 | 0 | 1.505 | 1.5 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Kyle Monangai | CHI | rec_yds | 0.768 | 0.738 | 0 | 0.738 | 0.74 | +0.0% | 13.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Luther Burden III | CHI | receptions | 4 | 4 | 4.006 | 4 | 4 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Rome Odunze | CHI | receptions | 4 | 4 | 4.006 | 4 | 4 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| D'Andre Swift | CHI | receptions | 3 | 3 | 3.004 | 3 | 3 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kalif Raymond | CHI | receptions | 2 | 2 | 2.003 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Sam Roush | CHI | receptions | 1 | 1 | 1.001 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Zavion Thomas | CHI | receptions | 1 | 1 | 1.001 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Stephen Carlson | CHI | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kyle Monangai | CHI | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Salvon Ahmed | CHI | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| D'Andre Swift | CHI | rush_yds | 41.929 | 41.777 | 55.079 | 41.929 | 41.93 | +0.0% | 33.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kyle Monangai | CHI | rush_yds | 23.99 | 24.077 | 12.017 | 23.99 | 23.99 | +0.0% | 31.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Salvon Ahmed | CHI | rush_yds | 14.541 | 14.502 | 5.007 | 14.502 | 14.5 | +0.0% | unknown | no lesson for this player/market |
| Caleb Williams | CHI | rush_yds | 3.102 | 3.054 | 12.017 | 3.102 | 3.1 | +0.0% | 8.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Luther Burden III | CHI | rush_yds | 0 | 0 | 1.001 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Rome Odunze | CHI | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kalif Raymond | CHI | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Sam Roush | CHI | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Zavion Thomas | CHI | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Stephen Carlson | CHI | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Trevor Lawrence | JAX | pass_yds (never on slips) | 230.231 | 228.376 | 264.905 | 230.231 | 230.23 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jakobi Meyers | JAX | rec_yds | 54.8 | 54.126 | 39.986 | 54.126 | 54.13 | +0.0% | 62.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Josh Cameron | JAX | rec_yds | 32.264 | 31.766 | 28.99 | 31.766 | 31.77 | +0.0% | 16.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Brenton Strange | JAX | rec_yds | 25.999 | 25.566 | 46.983 | 25.999 | 26 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Brian Thomas Jr. | JAX | rec_yds | 13.011 | 12.872 | 9.996 | 12.872 | 12.87 | +0.0% | 4.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Travis Hunter | JAX | rec_yds | 7.448 | 7.17 | 8.997 | 7.448 | 7.45 | +0.0% | 5.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Nate Boerkircher | JAX | rec_yds | 7.276 | 7.235 | 11.996 | 7.276 | 7.28 | +0.0% | 13.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Ameer Abdullah | JAX | rec_yds | 3.94 | 3.861 | 0 | 3.861 | 3.86 | +0.0% | 2.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| LeQuint Allen Jr. | JAX | rec_yds | 1.9 | 1.903 | 0 | 1.9 | 1.9 | +0.0% | unknown | no lesson for this player/market |
| Chris Rodriguez Jr. | JAX | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | 5.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jakobi Meyers | JAX | receptions | 4 | 4 | 2.999 | 4 | 4 | +0.0% | 6.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Brenton Strange | JAX | receptions | 3 | 3 | 3.999 | 3 | 3 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Josh Cameron | JAX | receptions | 2 | 2 | 1.999 | 2 | 2 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Brian Thomas Jr. | JAX | receptions | 1 | 1 | 1 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Travis Hunter | JAX | receptions | 1 | 1 | 1 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| LeQuint Allen Jr. | JAX | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Nate Boerkircher | JAX | receptions | 1 | 1 | 1 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Ameer Abdullah | JAX | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Rodriguez Jr. | JAX | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Rodriguez Jr. | JAX | rush_yds | 48.957 | 48.79 | 24.991 | 48.79 | 48.79 | +0.0% | 32.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Ameer Abdullah | JAX | rush_yds | 37.768 | 37.664 | 1 | 37.664 | 37.66 | +0.0% | 49.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Trevor Lawrence | JAX | rush_yds | 2.932 | 2.914 | 8.997 | 2.932 | 2.93 | +0.0% | 50.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Travis Hunter | JAX | rush_yds | 2.433 | 2.304 | 0 | 2.304 | 2.3 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| LeQuint Allen Jr. | JAX | rush_yds | 0.765 | 0.742 | 0 | 0.742 | 0.74 | +0.0% | unknown | no lesson for this player/market |
| Jakobi Meyers | JAX | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Josh Cameron | JAX | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Brenton Strange | JAX | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Brian Thomas Jr. | JAX | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Nate Boerkircher | JAX | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.136 and residual 0.404; if CHI trails early, RB volume and favorite-side reads invert.
- Injury: JAX WR Parker Washington: Out (Did Not Participate In Practice), snap share 0.756, next up Jakobi Meyers
- Injury: JAX TE Brenton Strange: Out (Did Not Participate In Practice), snap share 0.741, next up Nate Boerkircher
- Injury: JAX RB Bhayshul Tuten: Out (Did Not Participate In Practice), snap share 0.549, next up Chris Rodriguez Jr.
- Weather: Weather game: 95% rain and wind up to 15 mph. Passing and kicking take a hit; be careful with passing props. (flag only).
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 02:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_JAX_CHI.json (built 2026-12-06 02:36 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_JAX_CHI.sim_v7.json (file 2026-12-11 03:57 PM ET).

## LAC @ TB - 2026-12-06 01:00 PM ET
Market: home spread -6, total 41.5, implied {'TB': 23.25, 'LAC': 13.25} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:36 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 30% (favorite TB); underdog-chases 0.107; residual (mixed) 0.334.
- sim_v7 median points (mc/bias/gr): TB_points {'mc': 23.0, 'bias': 23.0, 'gr': 17.938}; LAC_points {'mc': 16.0, 'bias': 16.0, 'gr': 17.883}; total_points {'mc': 40.0, 'bias': 40.0, 'gr': 35.815}
- LAC avg pts by quarter for [4.0, 4.0, 3.8, 5.0] / against [4.9, 11.5, 5.5, 6.2] over 8 games (board, pbp-derived).
- LAC scores most in Q4: late volume, often trailing-script passing.
- TB avg pts by quarter for [2.0, 9.1, 7.1, 4.4] / against [3.0, 6.1, 4.4, 6.6] over 8 games (board, pbp-derived).
- TB scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
### Where the edge comes from (board matchup ranks; not a pick)
- LAC offense vs TB D: wide receiver yards: LAC OFFENCE WEAK SPOT (LAC offence ranks 28 of 32, TB defence ranks 22 of 32 (1 = best at its own job))
- LAC offense vs TB D: tight end yards: TB DEFENCE WEAK SPOT (LAC offence ranks 25 of 32, TB defence ranks 25 of 32 (1 = best at its own job))
- LAC offense vs TB D: running back receiving yards: TB DEFENCE STRENGTH (LAC offence ranks 18 of 32, TB defence ranks 5 of 32 (1 = best at its own job))
- TB offense vs LAC D: wide receiver yards: TB OFFENCE WEAK SPOT (TB offence ranks 31 of 32, LAC defence ranks 13 of 32 (1 = best at its own job))
- TB offense vs LAC D: tight end yards: LAC DEFENCE WEAK SPOT (TB offence ranks 30 of 32, LAC defence ranks 28 of 32 (1 = best at its own job))
- TB offense vs LAC D: running back receiving yards: LAC DEFENCE STRENGTH (TB offence ranks 17 of 32, LAC defence ranks 3 of 32 (1 = best at its own job))
### Coverage and key matchups
- TB D: man 0.145, zone 0.797, 2-high 0.354; shells Cover 3 32%, Cover 2 21%, Cover 1 18%; pressure 0.345 [Sharp Football Analysis (public table), updated December 1]
- LAC D: man 0.132, zone 0.749, 2-high 0.499; shells Cover 3 31%, Cover 2 26%, Cover 1 13%; pressure 0.303 [Sharp Football Analysis (public table), updated December 1]
- LAC can target TB CB Keionte Scott: 4 TDs allowed; 8 missed tackles
- TB can target LAC CB Tarheeb Still: 3 TDs allowed
- TB can target LAC S Genesis Smith: 8.4 yds/target (league 7.2)
- TB can target LAC S Elijah Molden: 13.6 yds/target (league 7.2); 82% completions allowed
### Who is likely limited
- LAC RB K.Vidal carry share 23% (<50%) -> don't play (Rico's rule)
- LAC RB K.Mitchell carry share 15% (<50%) -> don't play (Rico's rule)
- TB RB K.Gainwell carry share 23% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- LAC LB Daiyan Henley: Out (Did Not Participate In Practice), snap share 0.87, next up Troy Dye
- LAC CB Tarheeb Still: Active (Limited Participation in Practice), snap share 0.985, next up Kyu Blu Kelly
- LAC QB Justin Herbert: Active (Full Participation in Practice), snap share 0.97, next up DJ Uiagalelei
- LAC T Travis Burke: Active (Did Not Participate In Practice), snap share 0.955, next up Joe Alt
- LAC OT Rashawn Slater: Injured Reserve (practice unknown), snap share 0.85, next up None
- LAC G Logan Taylor: Out (Did Not Participate In Practice), snap share 0.841, next up None
- LAC OL Trevor Penning: Injured Reserve (practice unknown), snap share 0.61, next up None
- LAC WR Derius Davis: Out (Did Not Participate In Practice), snap share None, next up KeAndre Lambert-Smith
- LAC WR Tre Harris: Questionable (Limited Participation in Practice), snap share 0.72, next up None
- TB S Antoine Winfield Jr.: Out (Did Not Participate In Practice), snap share 0.787, next up Ifeatu Melifonwu
- TB DB Benjamin Morrison: Injured Reserve (practice unknown), snap share 0.5, next up None
### Weather (flag only)
- good: Clean conditions: 2% rain, wind up to 8 mph. (US National Weather Service hourly forecast, 2026-12-06 02:35 PM ET)
### Head to head
- record {'LAC': 0, 'TB': 2} last 2 meetings; last: TB 40, LAC 17
### Film context
- LAC: 6 film observations (d_defense_scheme 2, f_receiving_te 2, e_qb_mechanisms 1); shadow_quarantined, context only
- TB: 2 film observations (f_receiving_te 1, b_rb_production 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| DJ Uiagalelei | LAC | pass_yds (never on slips) | 188.946 | 188.178 | 144.861 | 188.178 | 188.18 | +0.0% | unknown | no lesson for this player/market |
| Tre Harris | LAC | rec_yds | 32.22 | 31.721 | 25.797 | 31.721 | 31.72 | +0.0% | 16.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Ladd McConkey | LAC | rec_yds | 21.27 | 20.916 | 7.938 | 20.916 | 20.92 | +0.0% | 86.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Quentin Johnston | LAC | rec_yds | 11.145 | 10.804 | 5.953 | 10.804 | 10.8 | +0.0% | 13.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| KeAndre Lambert-Smith | LAC | rec_yds | 10.936 | 10.768 | 0 | 10.768 | 10.77 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Charlie Kolar | LAC | rec_yds | 9.871 | 9.657 | 17.86 | 9.871 | 9.87 | +0.0% | 4.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Oronde Gadsden II | LAC | rec_yds | 6.599 | 6.662 | 9.922 | 6.662 | 6.66 | +0.0% | unknown | no lesson for this player/market |
| Omarion Hampton | LAC | rec_yds | 6.697 | 6.476 | 3.969 | 6.476 | 6.48 | +0.0% | 4.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| David Njoku | LAC | rec_yds | 5.514 | 5.346 | 0 | 5.346 | 5.35 | +0.0% | 4.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Derius Davis | LAC | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Tre Harris | LAC | receptions | 3 | 3 | 1.984 | 3 | 3 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Ladd McConkey | LAC | receptions | 2 | 2 | 0.992 | 2 | 2 | +0.0% | 5.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| David Njoku | LAC | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Quentin Johnston | LAC | receptions | 1 | 1 | 0.992 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Charlie Kolar | LAC | receptions | 1 | 1 | 1.984 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Omarion Hampton | LAC | receptions | 1 | 1 | 0.992 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| KeAndre Lambert-Smith | LAC | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Oronde Gadsden II | LAC | receptions | 1 | 1 | 0.992 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Derius Davis | LAC | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Omarion Hampton | LAC | rush_yds | 84.953 | 84.839 | 60.524 | 84.839 | 84.84 | +0.0% | 68.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| DJ Uiagalelei | LAC | rush_yds | 8.166 | 8.185 | 31.75 | 8.185 | 8.19 | +0.0% | unknown | no lesson for this player/market |
| Tre Harris | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Ladd McConkey | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| David Njoku | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Quentin Johnston | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Charlie Kolar | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| KeAndre Lambert-Smith | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Oronde Gadsden II | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Derius Davis | LAC | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Baker Mayfield | TB | pass_yds (never on slips) | 168.209 | 166.947 | 150.583 | 166.947 | 166.95 | +0.0% | unknown | no lesson for this player/market |
| Emeka Egbuka | TB | rec_yds | 20.77 | 20.188 | 19.945 | 20.188 | 20.19 | +0.0% | 35.5 | no lesson for this player/market |
| Cade Otton | TB | rec_yds | 17.678 | 17.374 | 20.942 | 17.678 | 17.68 | +0.0% | 64.5 | no lesson for this player/market |
| Chris Godwin Jr. | TB | rec_yds | 16.381 | 15.929 | 24.931 | 16.381 | 16.38 | +0.0% | unknown | no lesson for this player/market |
| Ted Hurst III | TB | rec_yds | 11.928 | 11.902 | 15.956 | 11.928 | 11.93 | +0.0% | 20.5 | no lesson for this player/market |
| Tez Johnson | TB | rec_yds | 10.058 | 9.961 | 18.948 | 10.058 | 10.06 | +0.0% | unknown | no lesson for this player/market |
| Bucky Irving | TB | rec_yds | 6.919 | 6.852 | 4.986 | 6.852 | 6.85 | +0.0% | 35.5 | no lesson for this player/market |
| Kenny Gainwell | TB | rec_yds | 5.889 | 5.704 | 14.959 | 5.889 | 5.89 | +0.0% | unknown | no lesson for this player/market |
| Bauer Sharp | TB | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Cade Otton | TB | receptions | 2 | 2 | 1.994 | 2 | 2 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Emeka Egbuka | TB | receptions | 2 | 2 | 2.992 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Godwin Jr. | TB | receptions | 2 | 2 | 3.989 | 2 | 2 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Ted Hurst III | TB | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kenny Gainwell | TB | receptions | 1 | 1 | 1.994 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tez Johnson | TB | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Bucky Irving | TB | receptions | 1 | 1 | 0.997 | 1 | 1 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Bauer Sharp | TB | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Bucky Irving | TB | rush_yds | 95.91 | 96.066 | 97.73 | 96.066 | 96.07 | +0.0% | 75.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kenny Gainwell | TB | rush_yds | 27.918 | 28.044 | 16.953 | 27.918 | 27.92 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Baker Mayfield | TB | rush_yds | 0.458 | 0.5 | 18.948 | 0.5 | 0.5 | +0.0% | 8.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Cade Otton | TB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Emeka Egbuka | TB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Godwin Jr. | TB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Ted Hurst III | TB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tez Johnson | TB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Bauer Sharp | TB | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.107 and residual 0.334; if TB trails early, RB volume and favorite-side reads invert.
- Injury: LAC LB Daiyan Henley: Out (Did Not Participate In Practice), snap share 0.87, next up Troy Dye
- Injury: LAC CB Tarheeb Still: Active (Limited Participation in Practice), snap share 0.985, next up Kyu Blu Kelly
- Injury: LAC QB Justin Herbert: Active (Full Participation in Practice), snap share 0.97, next up DJ Uiagalelei
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 02:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_LAC_TB.json (built 2026-12-06 02:36 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_LAC_TB.sim_v7.json (file 2026-12-11 03:57 PM ET).

## MIA @ DEN - 2026-12-06 04:05 PM ET
Market: home spread -16.5, total 37.5, implied {'DEN': 31.5, 'MIA': 15.0} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 06:36 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 45% (favorite DEN); underdog-chases 0.104; residual (mixed) 0.269.
- sim_v7 median points (mc/bias/gr): DEN_points {'mc': 24.0, 'bias': 24.0, 'gr': 23.048}; MIA_points {'mc': 10.0, 'bias': 10.0, 'gr': 17.824}; total_points {'mc': 34.0, 'bias': 34.0, 'gr': 40.896}
- MIA avg pts by quarter for [3.4, 4.1, 3.9, 5.2] / against [4.0, 8.1, 6.4, 4.9] over 8 games (board, pbp-derived).
- MIA scores most in Q4: late volume, often trailing-script passing.
- DEN avg pts by quarter for [4.0, 7.0, 2.6, 8.6] / against [3.0, 6.1, 6.1, 5.6] over 8 games (board, pbp-derived).
- DEN scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- MIA offense vs DEN D: wide receiver yards: DEN DEFENCE ADVANTAGE (MIA offence ranks 27 of 32, DEN defence ranks 9 of 32 (1 = best at its own job))
- MIA offense vs DEN D: tight end yards: DEN DEFENCE WEAK SPOT (MIA offence ranks 26 of 32, DEN defence ranks 26 of 32 (1 = best at its own job))
- MIA offense vs DEN D: running back receiving yards: DEN DEFENCE WEAK SPOT (MIA offence ranks 25 of 32, DEN defence ranks 30 of 32 (1 = best at its own job))
- DEN offense vs MIA D: wide receiver yards: DEN OFFENCE WEAK SPOT (DEN offence ranks 29 of 32, MIA defence ranks 11 of 32 (1 = best at its own job))
- DEN offense vs MIA D: tight end yards: DEN OFFENCE WEAK SPOT (DEN offence ranks 28 of 32, MIA defence ranks 18 of 32 (1 = best at its own job))
- DEN offense vs MIA D: running back receiving yards: DEN OFFENCE STRENGTH (DEN offence ranks 4 of 32, MIA defence ranks 16 of 32 (1 = best at its own job))
### Coverage and key matchups
- DEN D: man 0.237, zone 0.722, 2-high 0.464; shells Cover 1 31%, Cover 3 23%, Cover 2 16%; pressure 0.345 [Sharp Football Analysis (public table), updated December 1]
- MIA D: man 0.137, zone 0.768, 2-high 0.515; shells Cover 2 35%, Cover 3 24%, Cover 1 20%; pressure 0.266 [Sharp Football Analysis (public table), updated December 1]
- DEN can target MIA LB Jacob Rodriguez: 3 TDs allowed; 7 missed tackles
- DEN can target MIA CB Chris Johnson: 10.0 yds/target (league 7.2); 75% completions allowed
- DEN can target MIA ? Jason Marshall: 8.9 yds/target (league 7.2)
- DEN can target MIA S Michael Taaffe: 8.9 yds/target (league 7.2)
### Who is likely limited
- MIA RB J.Wright carry share 16% (<50%) -> don't play (Rico's rule)
- DEN RB J.Coleman carry share 38% (<50%) -> don't play (Rico's rule)
- DEN RB J.Dobbins carry share 32% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- MIA QB Malik Willis: Injured Reserve (practice unknown), snap share 1.0, next up None
- MIA T Austin Jackson: Out (Did Not Participate In Practice), snap share 0.92, next up None
- MIA LB Willie Gay Jr.: Out (Limited Participation in Practice), snap share 0.42, next up Jackson Woodard
- MIA C Aaron Brewer: Active (Limited Participation in Practice), snap share 1.0, next up Andrew Meyer
- MIA DL Zach Sieler: Injured Reserve (practice unknown), snap share 0.774, next up None
- MIA WR Malik Washington: Injured Reserve (practice unknown), snap share 0.724, next up None
- MIA DL Jordan Phillips: Injured Reserve (practice unknown), snap share 0.577, next up None
- MIA DL Zeek Biggers: Injured Reserve (practice unknown), snap share 0.525, next up None
- MIA P Bradley Pinion: Out (Did Not Participate In Practice), snap share None, next up Jack Browning
- MIA CB JuJu Brents: Out (practice unknown), snap share None, next up Marcellas Dial Jr.
- MIA CB Julius Brents: Questionable (Limited Participation in Practice), snap share 0.757, next up None
- DEN S Taylor Rapp: Out (Full Participation in Practice), snap share 0.672, next up None
- DEN DL Eyioma Uwazurike: Injured Reserve (practice unknown), snap share 0.542, next up None
- DEN LB Jonah Elliss: Injured Reserve (practice unknown), snap share 0.537, next up None
### Weather (flag only)
- good: Clean conditions: 11% rain, wind up to 5 mph. (US National Weather Service hourly forecast, 2026-12-06 06:35 PM ET)
### Head to head
- record {'MIA': 3, 'DEN': 3} last 6 meetings; last: DEN 20, MIA 70
### Film context
- MIA: 5 film observations (e_qb_mechanisms 1, d_defense_scheme 1, g_coverage_vs_team_type 1); shadow_quarantined, context only
- DEN: 12 film observations (d_defense_scheme 5, b_rb_production 2, j_team_quality 2); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Bo Nix | DEN | pass_yds (never on slips) | 218.654 | 218.433 | 183.307 | 218.433 | 218.43 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jaylen Waddle | DEN | rec_yds | 28.026 | 27.603 | 32.054 | 28.026 | 28.03 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Pat Bryant | DEN | rec_yds | 25.571 | 25.238 | 18.03 | 25.238 | 25.24 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Courtland Sutton | DEN | rec_yds | 22.924 | 22.844 | 20.034 | 22.844 | 22.84 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jonah Coleman | DEN | rec_yds | 22.579 | 22.354 | 15.025 | 22.354 | 22.35 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Evan Engram | DEN | rec_yds | 19.023 | 18.923 | 20.034 | 19.023 | 19.02 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Marvin Mims Jr. | DEN | rec_yds | 8.495 | 8.354 | 8.013 | 8.354 | 8.35 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Troy Franklin | DEN | rec_yds | 6.334 | 6.143 | 2.003 | 6.143 | 6.14 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Adam Trautman | DEN | rec_yds | 5.3 | 5.205 | 1.002 | 5.205 | 5.21 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Nate Adkins | DEN | rec_yds | 5.003 | 4.874 | 0 | 4.874 | 4.87 | +0.0% | unknown | no lesson for this player/market |
| Cody Schrader | DEN | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| J.K. Dobbins | DEN | rec_yds | 0 | 0 | 3.005 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Jonah Coleman | DEN | receptions | 3 | 3 | 2.003 | 3 | 3 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jaylen Waddle | DEN | receptions | 3 | 3 | 3.005 | 3 | 3 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Courtland Sutton | DEN | receptions | 2 | 2 | 2.003 | 2 | 2 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Pat Bryant | DEN | receptions | 2 | 2 | 1.002 | 2 | 2 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Evan Engram | DEN | receptions | 2 | 2 | 2.003 | 2 | 2 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Troy Franklin | DEN | receptions | 1 | 1 | 1.002 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Adam Trautman | DEN | receptions | 1 | 1 | 1.002 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Nate Adkins | DEN | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Marvin Mims Jr. | DEN | receptions | 1 | 1 | 1.002 | 1 | 1 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Cody Schrader | DEN | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| J.K. Dobbins | DEN | receptions | 0 | 0 | 1.002 | 0 | 0 | +0.0% | unknown | fired (ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jonah Coleman | DEN | rush_yds | 48.231 | 48.346 | 33.055 | 48.231 | 48.23 | +0.0% | unknown | no lesson for this player/market |
| J.K. Dobbins | DEN | rush_yds | 8.623 | 8.732 | 23.039 | 8.732 | 8.73 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Bo Nix | DEN | rush_yds | 3.152 | 3.168 | 7.012 | 3.168 | 3.17 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Courtland Sutton | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Pat Bryant | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Evan Engram | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jaylen Waddle | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Troy Franklin | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Adam Trautman | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Nate Adkins | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Cody Schrader | DEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Marvin Mims Jr. | DEN | rush_yds | 0 | 0 | 3.005 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kyle McCord | MIA | pass_yds (never on slips) | 151.036 | 150.43 | 186.534 | 151.036 | 151.04 | +0.0% | unknown | no lesson for this player/market |
| Caleb Douglas | MIA | rec_yds | 36.872 | 36.035 | 47.626 | 36.872 | 36.87 | +0.0% | 54.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Greg Dulcich | MIA | rec_yds | 23.346 | 23.283 | 28.774 | 23.346 | 23.35 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Chris Bell | MIA | rec_yds | 11.779 | 11.542 | 13.891 | 11.779 | 11.78 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Ollie Gordon II | MIA | rec_yds | 10.108 | 9.939 | 9.922 | 9.939 | 9.94 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Kevin Coleman Jr. | MIA | rec_yds | 6.128 | 6.01 | 5.953 | 6.01 | 6.01 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| DJ Herman | MIA | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Jalen Tolbert | MIA | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jaylen Wright | MIA | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Kaytron Allen | MIA | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Caleb Douglas | MIA | receptions | 3 | 3 | 2.977 | 3 | 3 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Greg Dulcich | MIA | receptions | 3 | 3 | 2.977 | 3 | 3 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Ollie Gordon II | MIA | receptions | 2 | 2 | 1.984 | 2 | 2 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kevin Coleman Jr. | MIA | receptions | 1 | 1 | 0.992 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Bell | MIA | receptions | 1 | 1 | 1.984 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| DJ Herman | MIA | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jalen Tolbert | MIA | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jaylen Wright | MIA | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Kaytron Allen | MIA | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Ollie Gordon II | MIA | rush_yds | 62.005 | 61.662 | 88.306 | 62.005 | 62.01 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kyle McCord | MIA | rush_yds | 8.242 | 8.269 | 14.883 | 8.269 | 8.27 | +0.0% | unknown | no lesson for this player/market |
| Jaylen Wright | MIA | rush_yds | 6.925 | 6.846 | 5.953 | 6.846 | 6.85 | +0.0% | 5.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kevin Coleman Jr. | MIA | rush_yds | 1.829 | 1.744 | 0 | 1.744 | 1.74 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Caleb Douglas | MIA | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Greg Dulcich | MIA | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chris Bell | MIA | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| DJ Herman | MIA | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Jalen Tolbert | MIA | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Kaytron Allen | MIA | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.104 and residual 0.269; if DEN trails early, RB volume and favorite-side reads invert.
- Injury: MIA QB Malik Willis: Injured Reserve (practice unknown), snap share 1.0, next up None
- Injury: MIA T Austin Jackson: Out (Did Not Participate In Practice), snap share 0.92, next up None
- Injury: MIA LB Willie Gay Jr.: Out (Limited Participation in Practice), snap share 0.42, next up Jackson Woodard
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 06:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_MIA_DEN.json (built 2026-12-06 06:36 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_MIA_DEN.sim_v7.json (file 2026-12-11 03:57 PM ET).

## PHI @ ARI - 2026-12-06 04:05 PM ET
Market: home spread 3.5, total 38.5, implied {'ARI': 32.0, 'PHI': 43.0} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 06:37 PM ET).
**Baseline sim: unknown (no sim_v7 output for this game).**
### Expected script
- PHI avg pts by quarter for [5.1, 6.9, 2.1, 4.8] / against [5.8, 6.4, 4.1, 9.5] over 8 games (board, pbp-derived).
- PHI scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- ARI avg pts by quarter for [2.4, 3.6, 3.0, 5.8] / against [4.1, 11.5, 6.4, 7.1] over 8 games (board, pbp-derived).
- ARI scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- PHI offense vs ARI D: running back receiving yards: ARI DEFENCE WEAK SPOT (PHI offence ranks 32 of 32, ARI defence ranks 26 of 32 (1 = best at its own job))
- PHI offense vs ARI D: running back rushing yards: ARI DEFENCE WEAK SPOT (PHI offence ranks 30 of 32, ARI defence ranks 26 of 32 (1 = best at its own job))
- PHI offense vs ARI D: explosive passes (20+): ARI DEFENCE ADVANTAGE (PHI offence ranks 28 of 32, ARI defence ranks 6 of 32 (1 = best at its own job))
- ARI offense vs PHI D: wide receiver yards: PHI DEFENCE WEAK SPOT (ARI offence ranks 30 of 32, PHI defence ranks 31 of 32 (1 = best at its own job))
- ARI offense vs PHI D: tight end yards: ARI OFFENCE STRENGTH (ARI offence ranks 2 of 32, PHI defence ranks 10 of 32 (1 = best at its own job))
- ARI offense vs PHI D: running back receiving yards: PHI DEFENCE ADVANTAGE (ARI offence ranks 29 of 32, PHI defence ranks 2 of 32 (1 = best at its own job))
### Coverage and key matchups
- ARI D: man 0.099, zone 0.818, 2-high 0.575; shells Cover 3 26%, Cover 2 21%, Cover 1 17%; pressure 0.258 [Sharp Football Analysis (public table), updated December 1]
- PHI D: man 0.18, zone 0.738, 2-high 0.421; shells Cover 1 35%, Cover 3 22%, Cover 2 18%; pressure 0.328 [Sharp Football Analysis (public table), updated December 1]
- PHI can target ARI LB Mack Wilson: 8.8 yds/target (league 7.2); 73% completions allowed
- PHI can target ARI S Budda Baker: 3 TDs allowed
- PHI can target ARI CB Kalen King: 8.5 yds/target (league 7.2); 78% completions allowed
- ARI can target PHI CB Riq Woolen: 9.4 yds/target (league 7.2)
- ARI can target PHI S Andrew Mukuba: 3 TDs allowed
### Who is likely limited
- PHI RB S.Barkley carry share 35% (<50%) -> don't play (Rico's rule)
- PHI RB D.Pierce carry share 23% (<50%) -> don't play (Rico's rule)
- PHI RB W.Shipley carry share 15% (<50%) -> don't play (Rico's rule)
- ARI RB Z.Knight carry share 26% (<50%) -> don't play (Rico's rule)
- ARI RB J.Love carry share 12% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- PHI QB Jalen Hurts: Injured Reserve (practice unknown), snap share 1.0, next up None
- PHI TE Dallas Goedert: Out (Did Not Participate In Practice), snap share 0.697, next up Johnny Mundt
- PHI S Marcus Epps: Out (Did Not Participate In Practice), snap share 0.56, next up Michael Carter II
- PHI LB Jeremiah Trotter Jr.: Questionable (practice unknown), snap share 0.794, next up Smael Mondon Jr.
- PHI WR DeVonta Smith: Active (Limited Participation in Practice), snap share 0.733, next up Makai Lemon
- PHI LB Zack Baun: Injured Reserve (practice unknown), snap share 0.896, next up None
- PHI WR Dontayvion Wicks: Injured Reserve (practice unknown), snap share 0.793, next up None
- PHI CB Jonathan Jones: Out (Did Not Participate In Practice), snap share 0.238, next up Riq Woolen
- ARI QB Carson Beck: Out (Limited Participation in Practice), snap share 1.0, next up Kedon Slovis
- ARI DB Andrew Wingard: Injured Reserve (practice unknown), snap share 1.0, next up None
- ARI LB Zaven Collins: Active (Limited Participation in Practice), snap share 0.487, next up Karson Sharar
- ARI WR Michael Wilson: Injured Reserve (practice unknown), snap share 0.856, next up None
- ARI QB Gardner Minshew: Injured Reserve (practice unknown), snap share 0.71, next up None
- ARI WR Jalen Brooks: Injured Reserve (practice unknown), snap share 0.567, next up None
- ARI CB Max Melton: Out (Limited Participation in Practice), snap share 0.548, next up None
### Weather (flag only)
- good: Clean conditions: 0% rain, wind up to 5 mph. (US National Weather Service hourly forecast, 2026-12-06 06:35 PM ET)
### Head to head
- record {'PHI': 2, 'ARI': 4} last 6 meetings; last: ARI 35, PHI 31
### Film context
- PHI: 7 film observations (b_rb_production 3, g_coverage_vs_team_type 2, e_qb_mechanisms 1); shadow_quarantined, context only
- ARI: 5 film observations (c_strengths_weaknesses 2, g_coverage_vs_team_type 1, i_wr_100_yards 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
### What would make this wrong
- Injury: PHI QB Jalen Hurts: Injured Reserve (practice unknown), snap share 1.0, next up None
- Injury: PHI TE Dallas Goedert: Out (Did Not Participate In Practice), snap share 0.697, next up Johnny Mundt
- Injury: PHI S Marcus Epps: Out (Did Not Participate In Practice), snap share 0.56, next up Michael Carter II
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 06:36 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_PHI_ARI.json (built 2026-12-06 06:37 PM ET); baseline unknown.

## SF @ NYG - 2026-12-06 01:00 PM ET
Market: home spread 7, total 47.5, implied {'NYG': 20.25, 'SF': 27.25} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:37 PM ET).
**Baseline sim: unknown (no sim_v7 output for this game).**
### Expected script
- SF avg pts by quarter for [7.2, 8.6, 5.6, 8.2] / against [4.1, 6.4, 4.6, 6.5] over 8 games (board, pbp-derived).
- SF scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- NYG avg pts by quarter for [5.2, 7.1, 4.0, 9.6] / against [5.1, 7.4, 4.8, 6.4] over 8 games (board, pbp-derived).
- NYG scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- SF offense vs NYG D: running back receiving yards: SF OFFENCE STRENGTH (SF offence ranks 2 of 32, NYG defence ranks 6 of 32 (1 = best at its own job))
- SF offense vs NYG D: explosive runs (15+): SF OFFENCE ADVANTAGE (SF offence ranks 7 of 32, NYG defence ranks 32 of 32 (1 = best at its own job))
- SF offense vs NYG D: passing yards: NYG DEFENCE STRENGTH (SF offence ranks 11 of 32, NYG defence ranks 3 of 32 (1 = best at its own job))
- NYG offense vs SF D: tight end yards: NYG OFFENCE STRENGTH (NYG offence ranks 4 of 32, SF defence ranks 14 of 32 (1 = best at its own job))
- NYG offense vs SF D: running back rushing yards: SF DEFENCE ADVANTAGE (NYG offence ranks 23 of 32, SF defence ranks 2 of 32 (1 = best at its own job))
- NYG offense vs SF D: explosive passes (20+): NYG OFFENCE ADVANTAGE (NYG offence ranks 1 of 32, SF defence ranks 23 of 32 (1 = best at its own job))
### Coverage and key matchups
- NYG D: man 0.24, zone 0.71, 2-high 0.499; shells Cover 1 31%, Cover 3 26%, Cover 2 15%; pressure 0.301 [Sharp Football Analysis (public table), updated December 1]
- SF D: man 0.108, zone 0.835, 2-high 0.429; shells Cover 3 32%, Cover 1 20%, Cover 2 17%; pressure 0.226 [Sharp Football Analysis (public table), updated December 1]
- NYG can target SF CB Deommodore Lenoir: 6 TDs allowed
- NYG can target SF LB Fred Warner: 71% completions allowed; 7 missed tackles
- NYG can target SF CB Upton Stout: 9.3 yds/target (league 7.2); 83% completions allowed; 3 TDs allowed
### Who is likely limited
- SF RB K.Black carry share 30% (<50%) -> don't play (Rico's rule)
- NYG RB C.Skattebo carry share 47% (<50%) -> don't play (Rico's rule)
- NYG RB D.Singletary carry share 20% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- SF G Dominick Puni: Out (Did Not Participate In Practice), snap share 0.961, next up Austen Pleasants
- SF OL Colton McKivitz: Injured Reserve (practice unknown), snap share 0.9, next up None
- SF S Malik Mustapha: Questionable (practice unknown), snap share 0.797, next up Marques Sigle
- SF DT DeForest Buckner: Active (Limited Participation in Practice), snap share 0.64, next up James Thompson Jr.
- SF WR Mike Evans: Active (Limited Participation in Practice), snap share 0.544, next up Deebo Samuel
- SF WR Deebo Samuel Sr.: Out (Did Not Participate In Practice), snap share 0.592, next up None
- NYG LB Tremaine Edmunds: Injured Reserve (practice unknown), snap share 1.0, next up None
- NYG T Francis Mauigoa: Out (Limited Participation in Practice), snap share 0.994, next up Aaron Stinnie
- NYG LB Abdul Carter: Out (Did Not Participate In Practice), snap share 0.83, next up Von Miller
- NYG RB Cam Skattebo: Out (Did Not Participate In Practice), snap share 0.597, next up Devin Singletary
- NYG CB Deonte Banks: Active (Limited Participation in Practice), snap share 0.995, next up Korie Black
- NYG WR Malik Nabers: Active (Did Not Participate In Practice), snap share 0.796, next up Malachi Fields
- NYG DB Greg Newsome II: Injured Reserve (practice unknown), snap share 0.77, next up None
### Weather (flag only)
- good: Clean conditions: 2% rain, wind up to 10 mph. (US National Weather Service hourly forecast, 2026-12-06 02:35 PM ET)
### Head to head
- record {'SF': 4, 'NYG': 2} last 6 meetings; last: SF 34, NYG 24
### Film context
- SF: 5 film observations (d_defense_scheme 2, b_rb_production 2, j_team_quality 1); shadow_quarantined, context only
- NYG: 3 film observations (b_rb_production 2, d_defense_scheme 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
### What would make this wrong
- Injury: SF G Dominick Puni: Out (Did Not Participate In Practice), snap share 0.961, next up Austen Pleasants
- Injury: SF OL Colton McKivitz: Injured Reserve (practice unknown), snap share 0.9, next up None
- Injury: SF S Malik Mustapha: Questionable (practice unknown), snap share 0.797, next up Marques Sigle
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 02:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_SF_NYG.json (built 2026-12-06 02:37 PM ET); baseline unknown.

## WAS @ TEN - 2026-12-06 01:00 PM ET
Market: home spread 3.5, total 41.5, implied {'TEN': 21.0, 'WAS': 12.0} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-06 02:37 PM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 26% (favorite WAS); underdog-chases 0.111; residual (mixed) 0.407.
- sim_v7 median points (mc/bias/gr): TEN_points {'mc': 20.0, 'bias': 20.0, 'gr': 23.888}; WAS_points {'mc': 26.0, 'bias': 26.0, 'gr': 20.954}; total_points {'mc': 47.0, 'bias': 47.0, 'gr': 45.822}
- WAS avg pts by quarter for [2.6, 5.9, 5.4, 7.4] / against [3.6, 5.5, 5.5, 6.4] over 8 games (board, pbp-derived).
- WAS scores most in Q4: late volume, often trailing-script passing.
- TEN avg pts by quarter for [6.2, 2.0, 5.9, 8.4] / against [5.5, 13.4, 5.0, 8.8] over 8 games (board, pbp-derived).
- TEN scores most in Q4: late volume, often trailing-script passing.
### Where the edge comes from (board matchup ranks; not a pick)
- WAS offense vs TEN D: wide receiver yards: TEN DEFENCE WEAK SPOT (WAS offence ranks 12 of 32, TEN defence ranks 32 of 32 (1 = best at its own job))
- WAS offense vs TEN D: explosive passes (20+): WAS OFFENCE ADVANTAGE (WAS offence ranks 8 of 32, TEN defence ranks 32 of 32 (1 = best at its own job))
- WAS offense vs TEN D: explosive runs (15+): TEN DEFENCE WEAK SPOT (WAS offence ranks 12 of 32, TEN defence ranks 29 of 32 (1 = best at its own job))
- TEN offense vs WAS D: tight end yards: WAS DEFENCE WEAK SPOT (TEN offence ranks 29 of 32, WAS defence ranks 32 of 32 (1 = best at its own job))
- TEN offense vs WAS D: running back receiving yards: WAS DEFENCE WEAK SPOT (TEN offence ranks 27 of 32, WAS defence ranks 27 of 32 (1 = best at its own job))
- TEN offense vs WAS D: explosive runs (15+): WAS DEFENCE STRENGTH (TEN offence ranks 20 of 32, WAS defence ranks 4 of 32 (1 = best at its own job))
### Coverage and key matchups
- TEN D: man 0.169, zone 0.747, 2-high 0.472; shells Cover 2 29%, Cover 3 26%, Cover 1 19%; pressure 0.296 [Sharp Football Analysis (public table), updated December 1]
- WAS D: man 0.143, zone 0.782, 2-high 0.603; shells Cover 1 25%, Cover 3 24%, Cover 2 19%; pressure 0.311 [Sharp Football Analysis (public table), updated December 1]
- WAS can target TEN CB Joshua Williams: 8.6 yds/target (league 7.2); 73% completions allowed
- WAS can target TEN CB Cordale Flott: 3 TDs allowed
- WAS can target TEN ? Anthony Hill: 8.9 yds/target (league 7.2); 89% completions allowed
- WAS can target TEN CB Marcus Harris: 11.0 yds/target (league 7.2); 77% completions allowed
- WAS can target TEN CB Alontae Taylor: 13.2 yds/target (league 7.2); 83% completions allowed
### Who is likely limited
- WAS RB R.White carry share 29% (<50%) -> don't play (Rico's rule)
- WAS RB A.Ekeler carry share 28% (<50%) -> don't play (Rico's rule)
- WAS RB J.Croskey-Merritt carry share 27% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- WAS CB Amik Robertson: Out (Did Not Participate In Practice), snap share 0.982, next up Mike Sainristil
- WAS QB Jayden Daniels: Questionable (Full Participation in Practice), snap share 0.993, next up Marcus Mariota
- WAS C Lucas Patrick: Active (Full Participation in Practice), snap share 0.906, next up Nick Allegretti
- WAS QB Athan Kaliakmanis: Out (practice unknown), snap share 0.84, next up None
- WAS DL Daron Payne: Injured Reserve (practice unknown), snap share 0.807, next up None
- WAS WR Antonio Williams: Out (Did Not Participate In Practice), snap share 0.764, next up None
- WAS DL Javon Kinlaw: Injured Reserve (practice unknown), snap share 0.623, next up None
- WAS WR Luke McCaffrey: Out (Did Not Participate In Practice), snap share None, next up Rachaad White
- TEN OL Peter Skoronski: Injured Reserve (practice unknown), snap share 0.956, next up None
- TEN G Chandler Zavala: Out (Did Not Participate In Practice), snap share 0.82, next up James Hudson III
- TEN CB Alontae Taylor: Out (Full Participation in Practice), snap share 0.755, next up Marcus Harris
- TEN DE John Franklin-Myers: Out (Limited Participation in Practice), snap share 0.509, next up Jackie Marshall
- TEN WR Carnell Tate: Active (Full Participation in Practice), snap share 0.788, next up Elic Ayomanor
- TEN WR Wan'Dale Robinson: Injured Reserve (practice unknown), snap share 0.65, next up None
- TEN WR Chimere Dike: Injured Reserve (Did Not Participate In Practice), snap share 0.52, next up None
- TEN T Dan Moore Jr.: Out (Did Not Participate In Practice), snap share None, next up James Hudson III
- TEN G Fernando Carmona: Active (Full Participation in Practice), snap share None, next up Atonio Mafi
### Weather (flag only)
- warn: Breezy, up to 15 mph: a small drag on deep passing and kicking. (US National Weather Service hourly forecast, 2026-12-06 02:35 PM ET)
### Head to head
- record {'WAS': 3, 'TEN': 3} last 6 meetings; last: TEN 19, WAS 42
### Film context
- WAS: 3 film observations (d_defense_scheme 2, b_rb_production 1); shadow_quarantined, context only
- TEN: 5 film observations (f_receiving_te 2, i_wr_100_yards 1, b_rb_production 1); shadow_quarantined, context only
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Cam Ward | TEN | pass_yds (never on slips) | 229.001 | 227.811 | 206.23 | 227.811 | 227.81 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Carnell Tate | TEN | rec_yds | 44.146 | 43.991 | 44.833 | 44.146 | 44.15 | +0.0% | 197.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Chimere Dike | TEN | rec_yds | 26.29 | 26.174 | 26.9 | 26.29 | 26.29 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Elic Ayomanor | TEN | rec_yds | 20.809 | 20.326 | 25.903 | 20.809 | 20.81 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Gunnar Helm | TEN | rec_yds | 16.886 | 16.702 | 24.907 | 16.886 | 16.89 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Tony Pollard | TEN | rec_yds | 11.601 | 11.453 | 16.937 | 11.601 | 11.6 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Calvin Ridley | TEN | rec_yds | 10.756 | 10.67 | 0 | 10.67 | 10.67 | +0.0% | 0.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Daniel Bellinger | TEN | rec_yds | 5.346 | 5.171 | 3.985 | 5.171 | 5.17 | +0.0% | 23.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Xavier Restrepo | TEN | rec_yds | 2.769 | 2.666 | 0 | 2.666 | 2.67 | +0.0% | 11.5 | no lesson for this player/market |
| Michael Carter | TEN | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Tyjae Spears | TEN | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Chimere Dike | TEN | receptions | 3 | 3 | 2.989 | 3 | 3 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Carnell Tate | TEN | receptions | 3 | 3 | 2.989 | 3 | 3 | +0.0% | 7.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Elic Ayomanor | TEN | receptions | 2 | 2 | 1.993 | 2 | 2 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tony Pollard | TEN | receptions | 2 | 2 | 2.989 | 2 | 2 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Gunnar Helm | TEN | receptions | 2 | 2 | 2.989 | 2 | 2 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Calvin Ridley | TEN | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 0.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Daniel Bellinger | TEN | receptions | 1 | 1 | 0.996 | 1 | 1 | +0.0% | 3.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Xavier Restrepo | TEN | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Michael Carter | TEN | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Tyjae Spears | TEN | receptions | 0 | 0 | 0.996 | 0 | 0 | +0.0% | unknown | fired (defense_bias, ev_air) but none QUALIFIED walk-forward -> no shift |
| Tony Pollard | TEN | rush_yds | 68.446 | 68.623 | 91.658 | 68.623 | 68.62 | +0.0% | 89.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Michael Carter | TEN | rush_yds | 7.125 | 7.148 | 0 | 7.125 | 7.12 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Tyjae Spears | TEN | rush_yds | 5.899 | 5.916 | 0 | 5.899 | 5.9 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Cam Ward | TEN | rush_yds | 1.324 | 1.38 | 16.937 | 1.38 | 1.38 | +0.0% | 10.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chimere Dike | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Elic Ayomanor | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Carnell Tate | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Gunnar Helm | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Calvin Ridley | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Daniel Bellinger | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Xavier Restrepo | TEN | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Jayden Daniels | WAS | pass_yds (never on slips) | 226.953 | 225.179 | 257.505 | 226.953 | 226.95 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Stefon Diggs | WAS | rec_yds | 52.558 | 51.864 | 45.912 | 51.864 | 51.86 | +0.0% | 33.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Chig Okonkwo | WAS | rec_yds | 36.744 | 36.316 | 44.914 | 36.744 | 36.74 | +0.0% | 18.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Treylon Burks | WAS | rec_yds | 22.679 | 22.353 | 35.931 | 22.679 | 22.68 | +0.0% | 12.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Ben Sinnott | WAS | rec_yds | 15.991 | 15.663 | 0 | 15.663 | 15.66 | +0.0% | unknown | no lesson for this player/market |
| Austin Ekeler | WAS | rec_yds | 9.909 | 9.877 | 10.979 | 9.909 | 9.91 | +0.0% | 13.5 | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Jacory Croskey-Merritt | WAS | rec_yds | 9.716 | 9.565 | 0 | 9.565 | 9.56 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Rachaad White | WAS | rec_yds | 5.164 | 5.074 | 6.987 | 5.164 | 5.16 | +0.0% | unknown | fired (ev_air) but none QUALIFIED walk-forward -> no shift |
| Van Jefferson | WAS | rec_yds | 1.436 | 1.635 | 0 | 1.436 | 1.44 | +0.0% | 27.5 | no lesson for this player/market |
| Robert Henry Jr. | WAS | rec_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Stefon Diggs | WAS | receptions | 5 | 5 | 4.99 | 5 | 5 | +0.0% | 4.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Chig Okonkwo | WAS | receptions | 4 | 4 | 3.992 | 4 | 4 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Austin Ekeler | WAS | receptions | 2 | 2 | 1.996 | 2 | 2 | +0.0% | 2.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Treylon Burks | WAS | receptions | 2 | 2 | 1.996 | 2 | 2 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Jacory Croskey-Merritt | WAS | receptions | 2 | 2 | 0.998 | 2 | 2 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Ben Sinnott | WAS | receptions | 2 | 2 | 0 | 2 | 2 | +0.0% | unknown | fired (defense_bias, player_bias) but none QUALIFIED walk-forward -> no shift |
| Rachaad White | WAS | receptions | 1 | 1 | 0.998 | 1 | 1 | +0.0% | unknown | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Van Jefferson | WAS | receptions | 1 | 1 | 0 | 1 | 1 | +0.0% | 1.5 | fired (defense_bias, ev_air, player_bias) but none QUALIFIED walk-forward -> no shift |
| Robert Henry Jr. | WAS | receptions | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (defense_bias) but none QUALIFIED walk-forward -> no shift |
| Jacory Croskey-Merritt | WAS | rush_yds | 28.612 | 28.671 | 17.965 | 28.612 | 28.61 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Rachaad White | WAS | rush_yds | 21.127 | 21.225 | 18.964 | 21.127 | 21.13 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Austin Ekeler | WAS | rush_yds | 18.132 | 18.151 | 21.958 | 18.151 | 18.15 | +0.0% | 8.5 | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Jayden Daniels | WAS | rush_yds | 11.204 | 11.139 | 31.939 | 11.204 | 11.2 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Robert Henry Jr. | WAS | rush_yds | 0.162 | 0.206 | 0 | 0.162 | 0.16 | +0.0% | unknown | no lesson for this player/market |
| Stefon Diggs | WAS | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Chig Okonkwo | WAS | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Treylon Burks | WAS | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Ben Sinnott | WAS | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | fired (player_bias) but none QUALIFIED walk-forward -> no shift |
| Van Jefferson | WAS | rush_yds | 0 | 0 | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.111 and residual 0.407; if WAS trails early, RB volume and favorite-side reads invert.
- Injury: WAS CB Amik Robertson: Out (Did Not Participate In Practice), snap share 0.982, next up Mike Sainristil
- Injury: WAS QB Jayden Daniels: Questionable (Full Participation in Practice), snap share 0.993, next up Marcus Mariota
- Injury: WAS C Lucas Patrick: Active (Full Participation in Practice), snap share 0.906, next up Nick Allegretti
- Weather: Breezy, up to 15 mph: a small drag on deep passing and kicking. (flag only).
- Lessons that HURT walk-forward (not applied; treat related reads with suspicion): rec_yds:inj_report, receptions:inj_report, receptions:global_bias, rush_yds:global_bias
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- board regenerated after kickoff (2026-12-06 02:35 PM ET): replay may carry post-kickoff info
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_13_WAS_TEN.json (built 2026-12-06 02:37 PM ET); baseline runs/board_feed_2026-12-06/sim_v7/2026_13_WAS_TEN.sim_v7.json (file 2026-12-11 03:57 PM ET).
