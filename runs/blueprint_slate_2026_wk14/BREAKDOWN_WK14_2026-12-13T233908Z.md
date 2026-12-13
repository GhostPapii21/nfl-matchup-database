# Week 14 Sunday slate breakdown (2026-12-13)

Built 2026-12-13T23:39:08+00:00 from data through 2026-12-11T05:45:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## BUF @ GB

**Weather:** NWS forecast; wind 6.0 mph, gust 12.7 mph, temperature low 28 F, precipitation chance 0%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: GB +2.5, total 50.5. Wind: 6.0 mph (NWS forecast).
- BUF: sim points 16 / 21 / 28 (market implied 26.5), plays 55 / 59 / 64, 3rd-down conv 35%, three-and-out rate 25%.
- GB: sim points 16 / 21 / 27 (market implied 24.0), plays 54 / 59 / 63, 3rd-down conv 32%, three-and-out rate 30%.

### Trench, blitz and QB pressure battle

- BUF offense (J.Allen): GB is a blitz-heavy front (5+ rushers 37%, 4-man sack/hit 12%, 78.4% zone / 60.2% two-high (Sharp snapshot)); J.Allen (pocket, average, 2.889s to throw) stalls vs the blitz. Sim: faces 5+ on 37% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.
- GB offense (J.Love): BUF is a blitz-heavy front (5+ rushers 36%, 4-man sack/hit 18%, 73.6% zone / 48.9% two-high (Sharp snapshot)); J.Love (pocket, quick, 2.622s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 36% of dropbacks, sack/hit 20%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- BUF target zones in sim: R_SHORT 19%, L_SHORT 16%, M_SHORT 10%, R_BLOS 10%. Short/behind-LOS share of throws under stress 59%.
- GB target zones in sim: R_SHORT 17%, L_SHORT 14%, M_SHORT 12%, R_BLOS 10%. Short/behind-LOS share of throws under stress 58%.
  - T.Kraft (GB): BUF creates stress (5+ rush or 4-man sack/hit) on 47% of dropbacks vs league 41%; T.Kraft (TE) takes 28% of J.Love's checkdowns under stress. [NOT_PROVEN, n=33, held-out: fails]
  - K.Shakir (BUF): GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; K.Shakir (WR) takes 20% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=25, held-out: fails]
  - J.Cook (BUF): GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Cook (RB) takes 19% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=11, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Allen (BUF) | QB | pass 211 / 253 / 297; rush 0 / 0 / 2 | 235.417 |  | PRESSURE_LIMITED (unproven) | GB sends 5+ on 36% of dropbacks (league 31%); J.Allen drops -0.19 EPA/dropback vs 5+ (shrunk, n=136). |
| J.Cook (BUF) | RB | rush 60 / 85 / 114; rec 3 / 11 / 23 | 102.5 |  | CHECKDOWN_VOLUME (unproven) | GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Cook (RB) takes 19% of J.Allen's checkdowns under stress. |
| D.Moore (BUF) | WR | rec yds 29 / 52 / 80; catches 2 / 3 / 4 | 51.6 |  |  | Usage-driven: no matchup edge fired. |
| K.Shakir (BUF) | WR | rec yds 23 / 41 / 64; catches 2 / 4 / 5 | 53.917 |  | CHECKDOWN_VOLUME (unproven) | GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; K.Shakir (WR) takes 20% of J.Allen's checkdowns under stress. |
| D.Kincaid (BUF) | TE | rec yds 18 / 37 / 62; catches 2 / 3 / 4 | 49.182 |  |  | Usage-driven: no matchup edge fired. |
| K.Coleman (BUF) | WR | rec yds 10 / 28 / 51; catches 1 / 2 / 3 | 30.182 |  |  | Usage-driven: no matchup edge fired. |
| T.Johnson (BUF) | RB | rush 0 / 0 / 4; rec 5 / 16 / 31 | 1.9 |  |  | Usage-driven: no matchup edge fired. |
| D.Knox (BUF) | TE | rec yds 1 / 12 / 27; catches 1 / 1 / 2 | 11.417 |  |  | Usage-driven: no matchup edge fired. |
| J.Love (GB) | QB | pass 217 / 263 / 312; rush 0 / 0 / 1 | 281.667 |  |  | Usage-driven: no matchup edge fired. |
| M.Golden (GB) | WR | rec yds 32 / 59 / 88; catches 3 / 4 / 5 | 85.667 |  |  | Usage-driven: no matchup edge fired. |
| J.Jacobs (GB) | RB | rush 19 / 31 / 46; rec 7 / 17 / 32 | 37.25 |  |  | Usage-driven: no matchup edge fired. |
| C.Watson (GB) | WR | rec yds 25 / 45 / 72; catches 2 / 3 / 4 | 90.333 |  |  | Usage-driven: no matchup edge fired. |
| T.Kraft (GB) | TE | rec yds 13 / 26 / 44; catches 2 / 3 / 4 | 34.25 |  | CHECKDOWN_VOLUME (unproven) | BUF creates stress (5+ rush or 4-man sack/hit) on 47% of dropbacks vs league 41%; T.Kraft (TE) takes 28% of J.Love's checkdowns under stress. |
| K.Johnson (GB) | RB | rush 11 / 20 / 33; rec 0 / 0 / 0 | 26.556 |  |  | Usage-driven: no matchup edge fired. |
| S.Williams (GB) | WR | rec yds 0 / 8 / 25; catches 0 / 1 / 2 | 22.571 |  |  | Usage-driven: no matchup edge fired. |
| M.Lloyd (GB) | RB | rush 1 / 6 / 13; rec 0 / 5 / 14 | 17.2 |  |  | Usage-driven: no matchup edge fired. |
| C.Brooks (GB) | RB | rush 0 / 3 / 9; rec 0 / 1 / 13 | 11.714 |  |  | Usage-driven: no matchup edge fired. |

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
