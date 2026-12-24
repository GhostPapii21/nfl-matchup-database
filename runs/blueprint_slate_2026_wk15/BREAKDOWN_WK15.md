# Week 15 Sunday slate breakdown (2026-12-21)

Built 2026-12-21T22:34:29+00:00 from data through 2026-12-21T05:50:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## NE @ KC

**Weather:** NWS forecast; wind 20.0 mph, gust 34.5 mph, temperature low 56 F, precipitation chance 0%. Adjustment eligibility: existing_validated_wind_rule; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: KC -10.5, total 36.5. Wind: 20.0 mph (NWS forecast).
- NE: sim points 13 / 17 / 23 (market implied 13.0), plays 54 / 58 / 63, 3rd-down conv 34%, three-and-out rate 29%.
  - Wind effect applied to NE passing: deep x0.87, yards/att x0.92 from 70 team-games.
- KC: sim points 17 / 24 / 30 (market implied 23.5), plays 57 / 61 / 66, 3rd-down conv 37%, three-and-out rate 24%.
  - Wind effect applied to KC passing: deep x0.87, yards/att x0.92 from 70 team-games.

### Trench, blitz and QB pressure battle

- NE offense (T.DeVito): KC is a 4-man front (5+ rushers 26%, 4-man sack/hit 12%, 75.3% zone / 56.7% two-high (Sharp snapshot)); T.DeVito (pocket, average, 2.947s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 26% of dropbacks, sack/hit 14%, sacks 2 / 3 / 4.
- KC offense (P.Mahomes): NE is a balanced front (5+ rushers 34%, 4-man sack/hit 13%, 67.8% zone / 48.1% two-high (Sharp snapshot)); P.Mahomes (pocket, average, 2.713s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 34% of dropbacks, sack/hit 16%, sacks 1 / 2 / 2.

### Spatial and route matchup edges

- NE target zones in sim: R_SHORT 23%, L_SHORT 18%, L_BLOS 12%, R_INT 9%. Short/behind-LOS share of throws under stress 65%.
- KC target zones in sim: R_SHORT 20%, L_SHORT 14%, R_BLOS 13%, M_SHORT 11%. Short/behind-LOS share of throws under stress 66%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| P.Mahomes (KC) | QB | pass 217 / 259 / 302; rush 0 / 0 / 2 | 264.692 |  | WEATHER_CAPPED (unproven) | forecast wind 20 mph; historical team-games in this wind: yards/attempt x0.915, deep share x0.871 (n=70). |
| K.Walker (KC) | RB | rush 36 / 55 / 78; rec 11 / 24 / 39 | 99.1 |  | BREAKOUT_SPOT (unproven) | KC is a -10.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| T.Kelce (KC) | TE | rec yds 29 / 48 / 72; catches 3 / 4 / 5 | 59.308 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| E.Johnson (KC) | RB | rush 16 / 28 / 42; rec 6 / 16 / 31 | 30.077 |  | BREAKOUT_SPOT (unproven) | KC is a -10.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| R.Rice (KC) | WR | rec yds 21 / 36 / 57; catches 2 / 3 / 4 | 52.3 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| X.Worthy (KC) | WR | rec yds 17 / 34 / 56; catches 2 / 3 / 4 | 28.538 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| N.Gray (KC) | TE | rec yds 4 / 16 / 29; catches 1 / 2 / 3 | 22.231 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| T.DeVito (NE) | QB | pass 187 / 225 / 268; rush 0 / 0 / 7 | 124.667 |  | WEATHER_CAPPED (unproven) | forecast wind 20 mph; historical team-games in this wind: yards/attempt x0.915, deep share x0.871 (n=70). |
| R.Stevenson (NE) | RB | rush 29 / 45 / 65; rec 14 / 25 / 41 | 49.077 |  | SCRIPT_LIMITED (unproven) | NE is a +10.5 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| M.Hollins (NE) | WR | rec yds 20 / 36 / 58; catches 2 / 3 / 5 | 42.333 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| D.Douglas (NE) | WR | rec yds 14 / 29 / 49; catches 2 / 3 / 4 | 44.846 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| R.Doubs (NE) | WR | rec yds 10 / 25 / 44; catches 1 / 2 / 3 | 43.0 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| H.Henry (NE) | TE | rec yds 13 / 26 / 41; catches 2 / 3 / 4 | 38.231 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| C.Kiner (NE) | RB | rush 12 / 22 / 35; rec 0 / 0 / 0 | 27.0 |  |  | Usage-driven: no matchup edge fired. |
| E.Raridon (NE) | TE | rec yds 8 / 20 / 35; catches 1 / 2 / 3 | 32.818 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| E.Chism (NE) | WR | rec yds 2 / 14 / 27; catches 1 / 1 / 2 | 20.0 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |

## What this system cannot see

- sim_pressure_rate: FTN only counts blitzers when 5+ rush; simulated pressure cannot be seen
- quick_pressure_2026: needs per-play time to throw; 2026 participation feed is 404 (2023-25 prior shown)
- coverage_by_rush_2026: no 2026 per-play coverage; 2023-25 participation prior + Sharp 2026 team snapshot
- five_lane_grid: pbp pass_location is left/middle/right only; outside vs slot lanes need NGS x-coords
- routes_tprr_alignment: no 2026 route participation; target share of team attempts is the proxy
- hot_route_ttt_2026: per-play time to throw missing in 2026; hot-route proxy = throw vs 5+ rush, air <= 5
- shadow_bracket: no coverage assignment data; WR1 funnel limiter cannot be measured
- ol_injury_curve: no snap-level OL participation for 2026; not estimated
- wr1_shadow_bracket: no coverage-assignment data; a shadow/bracket funnel cannot be detected or graded
- sim_pressure: simulated pressure is not visible in FTN 2026 charting
