# Week 14 Sunday slate breakdown (2026-12-14)

Built 2026-12-14T08:47:32+00:00 from data through 2026-12-14T05:50:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## PIT @ JAX

**Weather:** NWS forecast; wind 10.0 mph, gust 16.1 mph, temperature low 66 F, precipitation chance 100%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: JAX -6.0, total 37.5. Wind: 10.0 mph (NWS forecast).
- PIT: sim points 17 / 21 / 28 (market implied 15.8), plays 51 / 55 / 60, 3rd-down conv 37%, three-and-out rate 25%.
- JAX: sim points 17 / 23 / 28 (market implied 21.8), plays 52 / 57 / 61, 3rd-down conv 37%, three-and-out rate 24%.

### Trench, blitz and QB pressure battle

- PIT offense (M.Rudolph): JAX is a balanced front (5+ rushers 34%, 4-man sack/hit 11%, 76.6% zone / 53.4% two-high (Sharp snapshot)); M.Rudolph (pocket, average, 2.793s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 33% of dropbacks, sack/hit 13%, sacks 1 / 1 / 2.
- JAX offense (T.Lawrence): PIT is a balanced front (5+ rushers 31%, 4-man sack/hit 14%, 79.7% zone / 50.7% two-high (Sharp snapshot)); T.Lawrence (pocket, average, 2.875s to throw) stalls vs the blitz. Sim: faces 5+ on 31% of dropbacks, sack/hit 15%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- PIT target zones in sim: R_SHORT 22%, L_SHORT 16%, L_BLOS 10%, R_BLOS 9%. Short/behind-LOS share of throws under stress 62%.
- JAX target zones in sim: R_SHORT 17%, L_SHORT 16%, L_INT 14%, M_INT 10%. Short/behind-LOS share of throws under stress 53%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| T.Lawrence (JAX) | QB | pass 226 / 269 / 309; rush 0 / 0 / 1 | 249.333 |  |  | Usage-driven: no matchup edge fired. |
| P.Washington (JAX) | WR | rec yds 36 / 61 / 87; catches 3 / 4 / 5 | 74.8 |  |  | Usage-driven: no matchup edge fired. |
| B.Tuten (JAX) | RB | rush 25 / 39 / 57; rec 3 / 12 / 25 | 64.2 |  |  | Usage-driven: no matchup edge fired. |
| J.Meyers (JAX) | WR | rec yds 27 / 46 / 71; catches 2 / 3 / 5 | 53.0 |  |  | Usage-driven: no matchup edge fired. |
| B.Strange (JAX) | TE | rec yds 12 / 26 / 45; catches 1 / 2 / 3 | 39.909 |  |  | Usage-driven: no matchup edge fired. |
| J.Cameron (JAX) | WR | rec yds 11 / 25 / 43; catches 1 / 2 / 3 | 30.7 |  |  | Usage-driven: no matchup edge fired. |
| C.Rodriguez (JAX) | RB | rush 7 / 14 / 26; rec 0 / 0 / 7 | 26.333 |  |  | Usage-driven: no matchup edge fired. |
| Bri.Thomas (JAX) | WR | rec yds 0 / 17 / 35; catches 0 / 1 / 2 | 15.545 |  |  | Usage-driven: no matchup edge fired. |
| A.Abdullah (JAX) | RB | rush 9 / 18 / 30; rec 0 / 0 / 0 | 26.0 |  |  | Usage-driven: no matchup edge fired. |
| M.Rudolph (PIT) | QB | pass 210 / 252 / 295; rush 0 / 3 / 10 | 107.5 |  |  | Usage-driven: no matchup edge fired. |
| J.Warren (PIT) | RB | rush 28 / 43 / 64; rec 7 / 16 / 29 | 71.333 |  |  | Usage-driven: no matchup edge fired. |
| D.Metcalf (PIT) | WR | rec yds 22 / 42 / 67; catches 2 / 3 / 4 | 44.083 |  |  | Usage-driven: no matchup edge fired. |
| G.Bernard (PIT) | WR | rec yds 12 / 27 / 47; catches 1 / 2 / 4 | 35.364 |  |  | Usage-driven: no matchup edge fired. |
| R.Dowdle (PIT) | RB | rush 8 / 16 / 28; rec 0 / 8 / 19 | 31.778 |  |  | Usage-driven: no matchup edge fired. |
| M.Hurleman (PIT) | WR | rec yds 8 / 23 / 45; catches 1 / 2 / 3 | 58.5 |  |  | Usage-driven: no matchup edge fired. |
| P.Freiermuth (PIT) | TE | rec yds 9 / 22 / 40; catches 1 / 2 / 3 | 28.167 |  |  | Usage-driven: no matchup edge fired. |
| R.Wilson (PIT) | WR | rec yds 4 / 21 / 42; catches 1 / 1 / 2 | 37.375 |  |  | Usage-driven: no matchup edge fired. |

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
