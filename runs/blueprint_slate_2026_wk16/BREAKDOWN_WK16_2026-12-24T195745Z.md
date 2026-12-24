# Week 16 Sunday slate breakdown (2026-12-24)

Built 2026-12-24T19:57:45+00:00 from data through 2026-12-24T01:15:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## HOU @ PHI

**Weather:** NWS forecast; wind 15.0 mph, gust 24.2 mph, temperature low 48 F, precipitation chance 99%. Adjustment eligibility: existing_validated_wind_rule; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: PHI +6.5, total 35.5. Wind: 15.0 mph (NWS forecast).
- HOU: sim points 17 / 21 / 27 (market implied 21.0), plays 55 / 60 / 64, 3rd-down conv 36%, three-and-out rate 27%.
  - Wind effect applied to HOU passing: deep x0.95, yards/att x0.93 from 344 team-games.
- PHI: sim points 14 / 20 / 26 (market implied 14.5), plays 53 / 58 / 63, 3rd-down conv 35%, three-and-out rate 28%.
  - Wind effect applied to PHI passing: deep x0.95, yards/att x0.93 from 344 team-games.

### Trench, blitz and QB pressure battle

- HOU offense (C.Stroud): PHI is a 4-man front (5+ rushers 25%, 4-man sack/hit 12%, 73.8% zone / 42.1% two-high (Sharp snapshot)); C.Stroud (pocket, average, 2.867s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 26% of dropbacks, sack/hit 13%, sacks 1 / 2 / 3.
- PHI offense (QB): PHI vs HOU: not enough charted dropbacks to describe the matchup. Sim: faces 5+ on 27% of dropbacks, sack/hit 16%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- HOU target zones in sim: R_SHORT 20%, L_SHORT 16%, M_SHORT 12%, R_INT 10%. Short/behind-LOS share of throws under stress 59%.
- PHI target zones in sim: R_SHORT 20%, L_SHORT 17%, M_SHORT 11%, R_INT 9%. Short/behind-LOS share of throws under stress 62%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| C.Stroud (HOU) | QB | pass 226 / 269 / 313; rush 0 / 0 / 0 | 266.357 |  | WEATHER_CAPPED (unproven) | forecast wind 15 mph; historical team-games in this wind: yards/attempt x0.932, deep share x0.947 (n=344). |
| W.Marks (HOU) | RB | rush 30 / 43 / 61; rec 4 / 12 / 23 | 38.154 |  |  | Usage-driven: no matchup edge fired. |
| N.Collins (HOU) | WR | rec yds 24 / 42 / 64; catches 2 / 3 / 5 | 64.417 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| M.Harrison (HOU) | WR | rec yds 14 / 30 / 51; catches 1 / 2 / 3 | 32.0 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| X.Hutchinson (HOU) | WR | rec yds 14 / 29 / 46; catches 2 / 3 / 4 | 37.357 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| D.Schultz (HOU) | TE | rec yds 12 / 25 / 41; catches 2 / 3 / 4 | 34.571 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| E.Demercado (HOU) | RB | rush 15 / 26 / 39; rec 0 / 0 / 0 | 16.0 |  |  | Usage-driven: no matchup edge fired. |
| T.Dell (HOU) | WR | rec yds 8 / 21 / 39; catches 1 / 2 / 3 | 47.875 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| D.Smith (PHI) | WR | rec yds 30 / 51 / 78; catches 2 / 4 / 5 | 78.889 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| E.Mitchell (PHI) | RB | rush 10 / 18 / 31; rec 3 / 12 / 24 | 17.0 |  |  | Usage-driven: no matchup edge fired. |
| W.Shipley (PHI) | RB | rush 12 / 21 / 34; rec 0 / 0 / 11 | 17.778 |  |  | Usage-driven: no matchup edge fired. |
| M.Lemon (PHI) | WR | rec yds 11 / 24 / 41; catches 1 / 2 / 3 | 35.571 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| D.Goedert (PHI) | TE | rec yds 8 / 20 / 35; catches 1 / 2 / 3 | 39.444 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| D.Cooper (PHI) | WR | rec yds 5 / 18 / 37; catches 1 / 1 / 2 | 27.727 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| T.Bigsby (PHI) | RB | rush 8 / 17 / 28; rec 0 / 0 / 0 | 18.167 |  |  | Usage-driven: no matchup edge fired. |
| A.Dillon (PHI) | RB | rush 4 / 8 / 17; rec 0 / 0 / 0 | 8.6 |  |  | Usage-driven: no matchup edge fired. |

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
