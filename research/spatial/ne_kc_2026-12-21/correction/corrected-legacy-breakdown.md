# Sunday full-game breakdown, 2026-12-21 (Week 15)
Status: SHADOW_RESEARCH_ONLY_NOT_PROJECTION_READY_NOT_BETTING_ADVICE. Generated 2026-12-21 03:10 PM ET. No picks, no bets, nothing promoted.

## Layers
| layer | status | pulled | note |
|---|---|---|---|
| play_by_play | LIVE | 20261216T0051ET | pbp_2026_w1_14_pulled_20261216T0051ET.parquet; filtered to game_date < slate date for walk-forward |
| sim_v7_pbp_pin | STALE | 20261208T1827ET | sim_v7 data.py PBP_FILES[2026] = pbp_2026_w1_13_pulled_20261208T1827ET.parquet (W1-13 input approved by Rico Dec 11 2026 4:41 PM ET) |
| sharp_coverage | LIVE | 2026-12-21 10:27 AM ET | Sharp Football Analysis (public table) (updated December 1) |
| nextgen_stats | LIVE | 2026-12-21 10:08 AM ET | NGS via nflverse (receiving/rushing/passing); url https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/ngs_receiving.pa |
| pro_football_reference | LIVE | 2026-12-21 10:08 AM ET | PFR advanced stats via nflverse; url https://github.com/nflverse/nflverse-data/releases/download/pfr_advstats/advstats_week_rec_2026.parquet |
| injuries_nflverse | LIVE | 2026-12-21 10:08 AM ET | nflverse injuries; url https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_2026.parquet |
| injuries_espn | LIVE | 2026-12-21 10:08 AM ET | ESPN injury API; url https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries |
| snap_counts | LIVE | 2026-12-21 10:08 AM ET | nflverse snap counts; url https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_2026.parquet |
| ftn_charting | LIVE | 2026-12-21 10:08 AM ET | FTN charting via nflverse; url https://github.com/nflverse/nflverse-data/releases/download/ftn_charting/ftn_charting_2026.parquet |
| nfl_gamebooks | LIVE | 2026-12-21 10:27 AM ET | 15 week folders (postgame books; context only) |
| film_highlights | STALE | unknown | film index + film mechanisms (shadow_quarantined; context only, never shifts numbers) |
| defense_allowed_by_position | LIVE | 2026-12-21 10:08 AM ET | board sides.defense_allowed (pbp-derived) |
| coverage_defenders | LIVE | 2026-12-21 10:08 AM ET | board sides.defenders (PFR coverage) + coverage_profile |
| head_to_head | LIVE | 2026-12-21 10:08 AM ET | board h2h (nflverse schedules) |
| weather | LIVE | 2026-12-21 10:08 AM ET | NWS forecast on 1/1 boards; FLAG ONLY, never changes numbers |
| recent_production | LIVE | 2026-12-21 10:08 AM ET | board sides.roles game logs |
| game_script_market | LIVE | 2026-12-21 10:08 AM ET | consensus spread/total (nflverse schedule; not a timestamped book quote) |
| book_prop_lines | LIVE | 2026-12-21 10:01 AM ET | direct free pulls; Odds API not used (paid) |
| lesson_registry | UNKNOWN | unknown |  |
| lessons_v3_1_weekly | UNKNOWN | unknown |  |
| structured_player_lessons | UNKNOWN | unknown |  |

## Lessons loaded (walk-forward, before slate)
- persistent store loaded via learning/lessons_loader.py (390 lessons before 2026-12-21)
- Projection lane: 0 group lessons QUALIFIED/HURT at ord None; 0 players with structured lessons; registry lessons unknown; film observations 0 (context only).
- Slip lane (slip suggestions only, never projections): rules unknown, 83 slip lessons.

## Slip guardrails (slip lane; analysis only)
- Passing yards never go on a slip.
- RB with carry share under 50% = don't play.
- Weather is a flag only; it never changes a number.
- SGP correlation rules: unknown (file not found).
- Slip lesson (quarantined): None
- Slip lesson (quarantined): None
- Slip lesson (quarantined): None
- Slip lesson (quarantined): None
- Slip lesson (quarantined): None

## NE @ KC - 2026-12-21 08:15 PM ET
Market: home spread -10.5, total 37.5, implied {'KC': 23.75, 'NE': 13.25} (nflverse schedule (consensus line at retrieval; not a timestamped book quote); board built 2026-12-21 10:08 AM ET).
### Expected script
- Most likely script per sim_v7 (avg of mc/bias/gr): favorite controls 33% (favorite KC); underdog-chases 0.114; residual (mixed) 0.348.
- sim_v7 median points (mc/bias/gr): KC_points {'mc': 23.0, 'gr': 24.0}; NE_points {'mc': 13.0, 'gr': 26.0}; total_points {'mc': 37.0, 'gr': 51.0}
- NE avg pts by quarter for [2.5, 9.4, 4.8, 6.0] / against [6.4, 5.9, 7.4, 4.4] over 8 games (board, pbp-derived).
- NE scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
- KC avg pts by quarter for [3.9, 7.4, 6.5, 4.5] / against [1.5, 7.5, 1.6, 6.0] over 8 games (board, pbp-derived).
- KC scores most in Q2 (two-minute drill): first-half reads matter more than Q1.
### Where the edge comes from (board matchup ranks; not a pick)
- NE offense vs KC D: wide receiver yards: KC DEFENCE ADVANTAGE (NE offence ranks 27 of 32, KC defence ranks 2 of 32 (1 = best at its own job))
- NE offense vs KC D: tight end yards: NE OFFENCE STRENGTH (NE offence ranks 5 of 32, KC defence ranks 19 of 32 (1 = best at its own job))
- NE offense vs KC D: explosive passes (20+): KC DEFENCE STRENGTH (NE offence ranks 9 of 32, KC defence ranks 2 of 32 (1 = best at its own job))
- KC offense vs NE D: wide receiver yards: NE DEFENCE WEAK SPOT (KC offence ranks 24 of 32, NE defence ranks 30 of 32 (1 = best at its own job))
- KC offense vs NE D: tight end yards: KC OFFENCE STRENGTH (KC offence ranks 3 of 32, NE defence ranks 10 of 32 (1 = best at its own job))
- KC offense vs NE D: running back receiving yards: KC OFFENCE STRENGTH (KC offence ranks 2 of 32, NE defence ranks 21 of 32 (1 = best at its own job))
### Coverage and key matchups
- KC D: man 0.204, zone 0.753, 2-high 0.567; shells Cover 2 26%, Cover 1 22%, Cover 3 21%; pressure 0.331 [Sharp Football Analysis (public table), updated December 1]
- NE D: man 0.26, zone 0.678, 2-high 0.481; shells Cover 3 30%, Cover 2 26%, Cover 1 26%; pressure 0.276 [Sharp Football Analysis (public table), updated December 1]
- NE can target KC S Chamarri Conner: 9.9 yds/target (league 7.2)
- KC can target NE CB Christian Gonzalez: 11.1 yds/target (league 7.2); 3 TDs allowed
- KC can target NE S Kevin Byard: 8.5 yds/target (league 7.2); 6 missed tackles
### Who is likely limited
- NE RB C.Kiner carry share 32% (<50%) -> don't play (Rico's rule)
- KC RB E.Johnson carry share 39% (<50%) -> don't play (Rico's rule)
### Injury / role risks
- NE QB Tommy DeVito: Questionable (Limited Participation in Practice), snap share 0.794, next up Behren Morton
- NE QB Drake Maye: Out (Did Not Participate In Practice), snap share 0.796, next up None
- NE WR A.J. Brown: Injured Reserve (practice unknown), snap share 0.713, next up None
- NE WR DeMario Douglas: Questionable (Limited Participation in Practice), snap share 0.594, next up None
- KC T Jaylon Moore: Questionable (Limited Participation in Practice), snap share 0.88, next up Kahlil Benson
- KC LB Jeffrey Bassa: Questionable (Limited Participation in Practice), snap share 0.073, next up Cooper McDonald
### Weather (flag only)
- warn: High wind, up to 20 mph: deep passing and field goals suffer. (US National Weather Service hourly forecast, 2026-12-21 10:08 AM ET)
### Head to head
- record {'NE': 2, 'KC': 4} last 6 meetings; last: KC 27, NE 17
### Film context
- no film observations for these teams
### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay
| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |
|---|---|---|---|---|---|---|---|---|---|---|
| Patrick Mahomes | KC | pass_yds (never on slips) | 257.944 | unknown | 284.136 | 284.136 | 284.14 | +0.0% | unknown | no lesson for this player/market |
| Travis Kelce | KC | rec_yds | 39.805 | unknown | 48.023 | 48.023 | 46.57 | -3.0% | 41.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.1018 log (pulls toward fanduel line) |
| Rashee Rice | KC | rec_yds | 40.89 | unknown | 39.019 | 40.89 | 39.65 | -3.0% | 34.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.1180 log (pulls toward fanduel line) |
| Josh Downs | KC | rec_yds | 38.718 | unknown | 26.012 | 38.718 | 39.93 | +3.0% | 41.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap +0.0483 log (pulls toward fanduel line) |
| Emmett Johnson | KC | rec_yds | 20.143 | unknown | 34.016 | 34.016 | 32.99 | -3.0% | 13.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.6287 log (pulls toward fanduel line) |
| Xavier Worthy | KC | rec_yds | 19.61 | unknown | 29.014 | 29.014 | 28.12 | -3.0% | 14.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.4713 log (pulls toward fanduel line) |
| Noah Gray | KC | rec_yds | 15.226 | unknown | 22.011 | 22.011 | 21.33 | -3.0% | 10.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.4947 log (pulls toward fanduel line) |
| Cyrus Allen | KC | rec_yds | 11.577 | unknown | 19.009 | 19.009 | 19.36 | +1.7% | 19.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap +0.0173 log (pulls toward fanduel line) |
| Kenneth Walker III | KC | rec_yds | 11.754 | unknown | 15.007 | 15.007 | 15.5 | +3.0% | 16.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap +0.0636 log (pulls toward fanduel line) |
| Jaydn Ott | KC | rec_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Nate Carter | KC | rec_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Travis Kelce | KC | receptions | 4 | unknown | 4.002 | 4.002 | 4 | +0.0% | 3.5 | no lesson for this player/market |
| Rashee Rice | KC | receptions | 4 | unknown | 4.002 | 4.002 | 4 | +0.0% | 3.5 | no lesson for this player/market |
| Xavier Worthy | KC | receptions | 2 | unknown | 3.001 | 3.001 | 3 | +0.0% | 1.5 | no lesson for this player/market |
| Emmett Johnson | KC | receptions | 3 | unknown | 3.001 | 3.001 | 3 | +0.0% | 1.5 | no lesson for this player/market |
| Josh Downs | KC | receptions | 3 | unknown | 2.001 | 3 | 3 | +0.0% | 4.5 | no lesson for this player/market |
| Noah Gray | KC | receptions | 2 | unknown | 2.001 | 2.001 | 2 | +0.0% | 1.5 | no lesson for this player/market |
| Cyrus Allen | KC | receptions | 1 | unknown | 2.001 | 2.001 | 2 | +0.0% | 1.5 | no lesson for this player/market |
| Kenneth Walker III | KC | receptions | 2 | unknown | 2.001 | 2.001 | 2 | +0.0% | 2.5 | no lesson for this player/market |
| Jaydn Ott | KC | receptions | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Nate Carter | KC | receptions | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Kenneth Walker III | KC | rush_yds | 41.081 | unknown | 54.026 | 54.026 | 55.71 | +3.0% | 87.5 | no lesson for this player/market; store: boxreg:rush_yds:market_gap +0.4267 log (pulls toward fanduel line) |
| Emmett Johnson | KC | rush_yds | 10.962 | unknown | 43.021 | 43.021 | 41.72 | -3.0% | 14.5 | no lesson for this player/market; store: boxreg:rush_yds:market_gap -0.9373 log (pulls toward fanduel line) |
| Patrick Mahomes | KC | rush_yds | 2.382 | unknown | 9.004 | 9.004 | 8.7 | -3.0% | 7.5 | no lesson for this player/market; store: boxreg:rush_yds:market_gap -0.1463 log (pulls toward fanduel line) |
| Jaydn Ott | KC | rush_yds | 4.312 | unknown | 0 | 4.312 | 4.31 | +0.0% | unknown | no lesson for this player/market |
| Travis Kelce | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Josh Downs | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Rashee Rice | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Noah Gray | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Xavier Worthy | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Cyrus Allen | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Nate Carter | KC | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Tommy DeVito | NE | pass_yds (never on slips) | 187.491 | unknown | 241.513 | 241.513 | 241.51 | +0.0% | unknown | no lesson for this player/market |
| DeMario Douglas | NE | rec_yds | 29.724 | unknown | 53.67 | 53.67 | 52.05 | -3.0% | 23.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.5724 log (pulls toward fanduel line) |
| Hunter Henry | NE | rec_yds | 24.916 | unknown | 37.767 | 37.767 | 36.62 | -3.0% | 26.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.2449 log (pulls toward fanduel line) |
| Eli Raridon | NE | rec_yds | 16.549 | unknown | 29.816 | 29.816 | 28.91 | -3.0% | 18.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.3263 log (pulls toward fanduel line) |
| Mack Hollins | NE | rec_yds | 28.642 | unknown | 16.896 | 28.642 | 27.82 | -2.8% | 27.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.0280 log (pulls toward fanduel line) |
| Rhamondre Stevenson | NE | rec_yds | 16.584 | unknown | 18.884 | 18.884 | 18.61 | -1.4% | 18.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap -0.0139 log (pulls toward fanduel line) |
| Romeo Doubs | NE | rec_yds | 5.805 | unknown | 0 | 5.805 | 6.01 | +3.0% | 27.5 | no lesson for this player/market; store: boxreg:rec_yds:market_gap +1.0214 log (pulls toward fanduel line) |
| Lan Larison | NE | rec_yds | 1.4 | unknown | 0 | 1.4 | 1.4 | +0.0% | unknown | no lesson for this player/market |
| Kyle Williams | NE | rec_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Corey Kiner | NE | rec_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| DeMario Douglas | NE | receptions | 3 | unknown | 3.976 | 3.976 | 3.98 | +0.0% | 2.5 | no lesson for this player/market |
| Mack Hollins | NE | receptions | 3 | unknown | 1.988 | 3 | 3 | +0.0% | 2.5 | no lesson for this player/market |
| Rhamondre Stevenson | NE | receptions | 3 | unknown | 2.982 | 3 | 3 | +0.0% | 3.5 | no lesson for this player/market |
| Hunter Henry | NE | receptions | 3 | unknown | 2.982 | 3 | 3 | +0.0% | 2.5 | no lesson for this player/market |
| Eli Raridon | NE | receptions | 2 | unknown | 1.988 | 2 | 2 | +0.0% | 1.5 | no lesson for this player/market |
| Lan Larison | NE | receptions | 1 | unknown | 0 | 1 | 1 | +0.0% | unknown | no lesson for this player/market |
| Romeo Doubs | NE | receptions | 1 | unknown | 0 | 1 | 1 | +0.0% | 2.5 | no lesson for this player/market |
| Kyle Williams | NE | receptions | 0 | unknown | 0 | 0 | 0 | +0.0% | 0.5 | no lesson for this player/market |
| Corey Kiner | NE | receptions | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Rhamondre Stevenson | NE | rush_yds | 50.874 | unknown | 53.67 | 53.67 | 52.62 | -1.9% | 52.5 | no lesson for this player/market; store: boxreg:rush_yds:market_gap -0.0194 log (pulls toward fanduel line) |
| Corey Kiner | NE | rush_yds | 27.517 | unknown | 36.774 | 36.774 | 36.77 | +0.0% | unknown | no lesson for this player/market |
| Tommy DeVito | NE | rush_yds | 7.809 | unknown | 16.896 | 16.896 | 16.37 | -3.0% | 15.5 | no lesson for this player/market; store: boxreg:rush_yds:market_gap -0.0729 log (pulls toward fanduel line) |
| Lan Larison | NE | rush_yds | 2.688 | unknown | 0 | 2.688 | 2.69 | +0.0% | unknown | no lesson for this player/market |
| Mack Hollins | NE | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| DeMario Douglas | NE | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Hunter Henry | NE | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Eli Raridon | NE | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Kyle Williams | NE | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
| Romeo Doubs | NE | rush_yds | 0 | unknown | 0 | 0 | 0 | +0.0% | unknown | no lesson for this player/market |
### What would make this wrong
- Script flip: sim gives underdog-chases 0.114 and residual 0.348; if KC trails early, RB volume and favorite-side reads invert.
- Injury: NE QB Tommy DeVito: Questionable (Limited Participation in Practice), snap share 0.794, next up Behren Morton
- Injury: NE QB Drake Maye: Out (Did Not Participate In Practice), snap share 0.796, next up None
- Injury: NE WR A.J. Brown: Injured Reserve (practice unknown), snap share 0.713, next up None
- Weather: High wind, up to 20 mph: deep passing and field goals suffer. (flag only).
- Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.
- Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.
Sources: board dashboard/data/2026_15_NE_KC.json (built 2026-12-21 10:08 AM ET); baseline /tmp/spv4-roster-100k-a1be61c8/2026_15_NE_KC.sim_v7.json (file 2026-12-21 03:08 PM ET).
