# Week 15 Sunday slate breakdown (2026-12-17)

Built 2026-12-16T07:01:14+00:00 from data through 2026-12-15T05:45:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## SF @ LAC

**Weather:** indoor; wind 0.0 mph, gust None mph, temperature low None F, precipitation chance None%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: LAC +10.5, total 50.5. Wind: 0.0 mph (indoor).
- SF: sim points 21 / 27 / 34 (market implied 30.5), plays 56 / 60 / 65, 3rd-down conv 41%, three-and-out rate 20%.
- LAC: sim points 10 / 14 / 21 (market implied 20.0), plays 48 / 52 / 57, 3rd-down conv 32%, three-and-out rate 28%.

### Trench, blitz and QB pressure battle

- SF offense (B.Purdy): LAC is a 4-man front (5+ rushers 25%, 4-man sack/hit 14%, 74.9% zone / 49.9% two-high (Sharp snapshot)); B.Purdy (pocket, slow, 3.032s to throw) shreds the blitz. Sim: faces 5+ on 25% of dropbacks, sack/hit 13%, sacks 1 / 1 / 2.
- LAC offense (J.Herbert): SF is a balanced front (5+ rushers 30%, 4-man sack/hit 15%, 83.5% zone / 42.9% two-high (Sharp snapshot)); J.Herbert (pocket, average, 2.877s to throw) shreds the blitz. Sim: faces 5+ on 30% of dropbacks, sack/hit 21%, sacks 2 / 3 / 5.

### Spatial and route matchup edges

- SF target zones in sim: L_SHORT 19%, R_SHORT 15%, L_INT 14%, M_SHORT 12%. Short/behind-LOS share of throws under stress 58%.
- LAC target zones in sim: R_SHORT 21%, L_SHORT 13%, R_INT 12%, L_INT 10%. Short/behind-LOS share of throws under stress 58%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Herbert (LAC) | QB | pass 170 / 211 / 257; rush 0 / 0 / 2 | 192.667 |  |  | Usage-driven: no matchup edge fired. |
| O.Hampton (LAC) | RB | rush 30 / 45 / 64; rec 0 / 5 / 14 | 58.769 |  | SCRIPT_LIMITED (unproven) | LAC is a +10.5 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| L.McConkey (LAC) | WR | rec yds 14 / 29 / 50; catches 1 / 2 / 3 | 53.3 |  |  | Usage-driven: no matchup edge fired. |
| T.Harris (LAC) | WR | rec yds 9 / 23 / 42; catches 1 / 2 / 3 | 40.182 |  |  | Usage-driven: no matchup edge fired. |
| K.Vidal (LAC) | RB | rush 5 / 12 / 21; rec 0 / 9 / 19 | 24.111 |  |  | Usage-driven: no matchup edge fired. |
| Q.Johnston (LAC) | WR | rec yds 4 / 19 / 38; catches 1 / 1 / 2 | 37.667 |  |  | Usage-driven: no matchup edge fired. |
| K.Lambert-Smith (LAC) | WR | rec yds 2 / 18 / 35; catches 1 / 1 / 2 | 26.5 |  |  | Usage-driven: no matchup edge fired. |
| D.Njoku (LAC) | TE | rec yds 3 / 14 / 27; catches 1 / 1 / 2 | 25.0 |  |  | Usage-driven: no matchup edge fired. |
| K.Mitchell (LAC) | RB | rush 0 / 2 / 8; rec 0 / 8 / 20 | 15.417 |  |  | Usage-driven: no matchup edge fired. |
| B.Purdy (SF) | QB | pass 229 / 269 / 310; rush 0 / 0 / 1 | 262.417 |  |  | Usage-driven: no matchup edge fired. |
| C.McCaffrey (SF) | RB | rush 40 / 58 / 81; rec 17 / 30 / 46 | 60.538 |  | BREAKOUT_SPOT (unproven) | SF is a -10.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| M.Evans (SF) | WR | rec yds 23 / 43 / 69; catches 2 / 3 / 4 | 64.0 |  |  | Usage-driven: no matchup edge fired. |
| D.Samuel (SF) | WR | rec yds 13 / 26 / 44; catches 2 / 3 / 4 | 38.222 |  |  | Usage-driven: no matchup edge fired. |
| G.Kittle (SF) | TE | rec yds 20 / 37 / 58; catches 2 / 3 / 4 | 55.692 |  |  | Usage-driven: no matchup edge fired. |
| K.Black (SF) | RB | rush 10 / 20 / 33; rec 0 / 0 / 11 | 34.538 |  |  | Usage-driven: no matchup edge fired. |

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
