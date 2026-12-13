# Week 14 Sunday slate breakdown (2026-12-13)

Built 2026-12-13T19:39:33+00:00 from data through 2026-12-11T05:45:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## LAC @ LV

**Weather:** indoor; wind 0.0 mph, gust None mph, temperature low None F, precipitation chance None%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: LV -3.0, total 43.5. Wind: 0.0 mph (indoor).
- LAC: sim points 14 / 20 / 27 (market implied 20.2), plays 52 / 57 / 62, 3rd-down conv 35%, three-and-out rate 25%.
- LV: sim points 14 / 20 / 27 (market implied 23.2), plays 52 / 57 / 61, 3rd-down conv 34%, three-and-out rate 28%.

### Trench, blitz and QB pressure battle

- LAC offense (J.Herbert): LV is a balanced front (5+ rushers 29%, 4-man sack/hit 13%, 68.3% zone / 46.0% two-high (Sharp snapshot)); J.Herbert (pocket, average, 2.877s to throw) shreds the blitz. Sim: faces 5+ on 28% of dropbacks, sack/hit 20%, sacks 2 / 3 / 4.
- LV offense (F.Mendoza): LAC is a 4-man front (5+ rushers 25%, 4-man sack/hit 15%, 74.9% zone / 49.9% two-high (Sharp snapshot)); F.Mendoza (pocket, slow, 3.124s to throw) stalls vs the blitz. Sim: faces 5+ on 25% of dropbacks, sack/hit 21%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- LAC target zones in sim: R_SHORT 21%, L_SHORT 13%, R_INT 12%, L_INT 10%. Short/behind-LOS share of throws under stress 58%.
- LV target zones in sim: M_SHORT 16%, L_SHORT 16%, R_SHORT 13%, R_BLOS 11%. Short/behind-LOS share of throws under stress 60%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Herbert (LAC) | QB | pass 191 / 230 / 272; rush 0 / 0 / 2 | 185.455 |  |  | Usage-driven: no matchup edge fired. |
| O.Hampton (LAC) | RB | rush 44 / 66 / 91; rec 0 / 8 / 17 | 59.333 |  |  | Usage-driven: no matchup edge fired. |
| K.Vidal (LAC) | RB | rush 7 / 17 / 29; rec 1 / 10 / 21 | 24.111 |  |  | Usage-driven: no matchup edge fired. |
| L.McConkey (LAC) | WR | rec yds 13 / 29 / 50; catches 1 / 2 / 3 | 52.556 |  |  | Usage-driven: no matchup edge fired. |
| T.Harris (LAC) | WR | rec yds 11 / 26 / 47; catches 1 / 2 / 3 | 40.182 |  |  | Usage-driven: no matchup edge fired. |
| K.Lambert-Smith (LAC) | WR | rec yds 10 / 24 / 43; catches 1 / 2 / 3 | 35.333 |  |  | Usage-driven: no matchup edge fired. |
| K.Mitchell (LAC) | RB | rush 2 / 9 / 19; rec 0 / 10 / 22 | 16.818 |  |  | Usage-driven: no matchup edge fired. |
| Q.Johnston (LAC) | WR | rec yds 2 / 17 / 37; catches 1 / 1 / 2 | 28.727 |  |  | Usage-driven: no matchup edge fired. |
| O.Gadsden (LAC) | TE | rec yds 5 / 15 / 30; catches 1 / 2 / 2 | 16.273 |  |  | Usage-driven: no matchup edge fired. |
| D.Njoku (LAC) | TE | rec yds 5 / 14 / 31; catches 1 / 2 / 3 | 25.2 |  |  | Usage-driven: no matchup edge fired. |
| F.Mendoza (LV) | QB | pass 201 / 242 / 283; rush 0 / 0 / 8 | 158.0 |  |  | Usage-driven: no matchup edge fired. |
| A.Jeanty (LV) | RB | rush 21 / 36 / 54; rec 18 / 33 / 52 | 41.667 |  |  | Usage-driven: no matchup edge fired. |
| B.Bowers (LV) | TE | rec yds 22 / 41 / 63; catches 2 / 3 / 4 | 84.5 |  |  | Usage-driven: no matchup edge fired. |
| T.Tucker (LV) | WR | rec yds 15 / 33 / 55; catches 1 / 2 / 3 | 51.0 |  |  | Usage-driven: no matchup edge fired. |
| M.Washington (LV) | RB | rush 17 / 29 / 44; rec 0 / 0 / 6 | 29.917 |  |  | Usage-driven: no matchup edge fired. |
| M.Mayer (LV) | TE | rec yds 11 / 24 / 41; catches 1 / 2 / 4 | 40.083 |  |  | Usage-driven: no matchup edge fired. |
| J.Nailor (LV) | WR | rec yds 7 / 22 / 40; catches 1 / 2 / 2 | 15.222 |  |  | Usage-driven: no matchup edge fired. |
| J.Bech (LV) | WR | rec yds 9 / 21 / 39; catches 1 / 2 / 3 | 26.333 |  |  | Usage-driven: no matchup edge fired. |

## LA @ SF

**Weather:** NWS forecast; wind 6.0 mph, gust 10.4 mph, temperature low 58 F, precipitation chance 0%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: SF -5.5, total 46.5. Wind: 6.0 mph (NWS forecast).
- LA: sim points 16 / 21 / 27 (market implied 20.5), plays 52 / 57 / 61, 3rd-down conv 38%, three-and-out rate 24%.
- SF: sim points 20 / 24 / 31 (market implied 26.0), plays 53 / 58 / 62, 3rd-down conv 41%, three-and-out rate 21%.

### Trench, blitz and QB pressure battle

- LA offense (M.Stafford): SF is a balanced front (5+ rushers 30%, 4-man sack/hit 15%, 83.5% zone / 42.9% two-high (Sharp snapshot)); M.Stafford (pocket, average, 2.71s to throw) stalls vs the blitz. Sim: faces 5+ on 29% of dropbacks, sack/hit 16%, sacks 1 / 2 / 2.
- SF offense (B.Purdy): LA is a balanced front (5+ rushers 27%, 4-man sack/hit 11%, 70.8% zone / 59.7% two-high (Sharp snapshot)); B.Purdy (pocket, slow, 3.032s to throw) shreds the blitz. Sim: faces 5+ on 27% of dropbacks, sack/hit 11%, sacks 1 / 1 / 2.

### Spatial and route matchup edges

- LA target zones in sim: R_SHORT 22%, L_SHORT 17%, R_INT 12%, M_SHORT 12%. Short/behind-LOS share of throws under stress 61%.
- SF target zones in sim: L_SHORT 20%, R_SHORT 14%, L_INT 14%, M_SHORT 12%. Short/behind-LOS share of throws under stress 58%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| M.Stafford (LA) | QB | pass 209 / 250 / 287; rush 0 / 0 / 1 | 240.75 | pass 198.5 -> 211.4; rush 0.5 -> 0.4 |  | Usage-driven: no matchup edge fired. |
| B.Corum (LA) | RB | rush 26 / 39 / 57; rec 3 / 11 / 21 | 69.833 | rush 76.5 -> 70.9; rec 15.5 -> 14.6 |  | Usage-driven: no matchup edge fired. |
| K.Williams (LA) | RB | rush 12 / 21 / 32; rec 15 / 28 / 43 | 56.333 | rush 24.5 -> 24.0; rec 13.5 -> 16.4 |  | Usage-driven: no matchup edge fired. |
| T.Higbee (LA) | TE | rec yds 14 / 28 / 45; catches 2 / 3 / 4 | 31.909 | rec 27.5 -> 27.6 |  | Usage-driven: no matchup edge fired. |
| K.Mumpfield (LA) | WR | rec yds 7 / 22 / 40; catches 1 / 2 / 2 | 31.364 | rec 51.5 -> 45.6 |  | Usage-driven: no matchup edge fired. |
| R.Rivers (LA) | RB | rush 10 / 19 / 30; rec 0 / 0 / 0 | 50.0 |  |  | Usage-driven: no matchup edge fired. |
| C.Parkinson (LA) | TE | rec yds 8 / 17 / 30; catches 1 / 2 / 3 | 15.5 | rec 19.5 -> 19.0 |  | Usage-driven: no matchup edge fired. |
| B.Purdy (SF) | QB | pass 230 / 271 / 314; rush 0 / 0 / 2 | 266.545 | pass 260.5 -> 263.1; rush 14.5 -> 12.3 |  | Usage-driven: no matchup edge fired. |
| C.McCaffrey (SF) | RB | rush 29 / 44 / 63; rec 15 / 29 / 46 | 59.833 | rush 57.5 -> 55.5; rec 33.5 -> 32.6 |  | Usage-driven: no matchup edge fired. |
| M.Evans (SF) | WR | rec yds 26 / 46 / 70; catches 2 / 3 / 4 | 69.111 | rec 56.5 -> 54.4 |  | Usage-driven: no matchup edge fired. |
| G.Kittle (SF) | TE | rec yds 21 / 37 / 59; catches 2 / 3 / 4 | 58.667 | rec 49.5 -> 47.0 |  | Usage-driven: no matchup edge fired. |
| D.Samuel (SF) | WR | rec yds 11 / 24 / 41; catches 2 / 3 / 4 | 33.0 |  |  | Usage-driven: no matchup edge fired. |
| K.Black (SF) | RB | rush 11 / 20 / 33; rec 0 / 0 / 11 | 32.917 |  |  | Usage-driven: no matchup edge fired. |
| D.Robinson (SF) | WR | rec yds 5 / 17 / 35; catches 1 / 2 / 2 | 35.333 |  |  | Usage-driven: no matchup edge fired. |

## NYG @ SEA

**Weather:** NWS forecast; wind 5.0 mph, gust 9.2 mph, temperature low 47 F, precipitation chance 83%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: SEA -9.5, total 39.5. Wind: 5.0 mph (NWS forecast).
- NYG: sim points 14 / 20 / 27 (market implied 15.0), plays 53 / 57 / 62, 3rd-down conv 33%, three-and-out rate 29%.
- SEA: sim points 14 / 20 / 27 (market implied 24.5), plays 54 / 58 / 63, 3rd-down conv 34%, three-and-out rate 27%.

### Trench, blitz and QB pressure battle

- NYG offense (J.McCarthy): SEA is a 4-man front (5+ rushers 25%, 4-man sack/hit 18%, 85.8% zone / 57.9% two-high (Sharp snapshot)); J.McCarthy (pocket, average, 2.809s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 25% of dropbacks, sack/hit 19%, sacks 1 / 2 / 3.
- SEA offense (S.Darnold): NYG is a blitz-heavy front (5+ rushers 37%, 4-man sack/hit 12%, 71.0% zone / 49.9% two-high (Sharp snapshot)); S.Darnold (pocket, average, 2.95s to throw) shreds the blitz. Sim: faces 5+ on 36% of dropbacks, sack/hit 17%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- NYG target zones in sim: M_SHORT 15%, R_SHORT 14%, L_SHORT 11%, L_INT 10%. Short/behind-LOS share of throws under stress 51%.
- SEA target zones in sim: R_SHORT 19%, L_SHORT 17%, R_BLOS 12%, M_INT 10%. Short/behind-LOS share of throws under stress 64%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.McCarthy (NYG) | QB | pass 205 / 248 / 298; rush 0 / 0 / 6 | 199.25 |  |  | Usage-driven: no matchup edge fired. |
| M.Nabers (NYG) | WR | rec yds 34 / 58 / 88; catches 3 / 4 / 6 | 70.917 |  |  | Usage-driven: no matchup edge fired. |
| C.Skattebo (NYG) | RB | rush 22 / 35 / 52; rec 5 / 15 / 29 | 64.778 |  | SCRIPT_LIMITED (unproven) | NYG is a +9.5 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| I.Likely (NYG) | TE | rec yds 28 / 48 / 73; catches 3 / 4 / 6 | 58.083 |  |  | Usage-driven: no matchup edge fired. |
| M.Fields (NYG) | WR | rec yds 17 / 36 / 60; catches 1 / 2 / 3 | 44.917 |  |  | Usage-driven: no matchup edge fired. |
| D.Mooney (NYG) | WR | rec yds 7 / 22 / 45; catches 1 / 2 / 3 | 23.25 |  |  | Usage-driven: no matchup edge fired. |
| D.Singletary (NYG) | RB | rush 3 / 9 / 17; rec 0 / 8 / 17 | 18.778 |  |  | Usage-driven: no matchup edge fired. |
| N.Harris (NYG) | RB | rush 7 / 14 / 25; rec 0 / 0 / 0 | 19.8 |  |  | Usage-driven: no matchup edge fired. |
| S.Darnold (SEA) | QB | pass 197 / 239 / 282; rush 0 / 0 / 4 | 202.889 |  | BLITZ_BEATER (unproven) | NYG sends 5+ on 36% of dropbacks (league 31%); S.Darnold is +0.08 EPA/dropback better vs 5+ than vs 4 (shrunk, n=101). |
| J.Smith-Njigba (SEA) | WR | rec yds 53 / 80 / 111; catches 4 / 6 / 7 | 114.75 |  |  | Usage-driven: no matchup edge fired. |
| Z.Charbonnet (SEA) | RB | rush 25 / 41 / 60; rec 3 / 13 / 27 | 72.6 |  | BREAKOUT_SPOT (unproven) | SEA is a -9.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| E.Wilson (SEA) | RB | rush 25 / 41 / 60; rec 0 / 7 / 17 | 61.25 |  | BREAKOUT_SPOT (unproven) | SEA is a -9.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| A.Barner (SEA) | TE | rec yds 14 / 27 / 44; catches 2 / 3 / 4 | 23.25 |  |  | Usage-driven: no matchup edge fired. |
| C.Kupp (SEA) | WR | rec yds 10 / 23 / 40; catches 1 / 2 / 3 | 26.833 |  |  | Usage-driven: no matchup edge fired. |
| R.Shaheed (SEA) | WR | rec yds 6 / 22 / 42; catches 1 / 2 / 3 | 19.3 |  |  | Usage-driven: no matchup edge fired. |

## BUF @ GB

**Weather:** NWS forecast; wind 6.0 mph, gust 12.7 mph, temperature low 28 F, precipitation chance 0%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: GB +2.5, total 50.5. Wind: 6.0 mph (NWS forecast).
- BUF: sim points 16 / 21 / 28 (market implied 26.5), plays 55 / 60 / 64, 3rd-down conv 35%, three-and-out rate 25%.
- GB: sim points 16 / 21 / 28 (market implied 24.0), plays 54 / 58 / 63, 3rd-down conv 33%, three-and-out rate 30%.

### Trench, blitz and QB pressure battle

- BUF offense (J.Allen): GB is a blitz-heavy front (5+ rushers 37%, 4-man sack/hit 12%, 78.4% zone / 60.2% two-high (Sharp snapshot)); J.Allen (pocket, average, 2.889s to throw) stalls vs the blitz. Sim: faces 5+ on 37% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.
- GB offense (J.Love): BUF is a blitz-heavy front (5+ rushers 36%, 4-man sack/hit 18%, 73.6% zone / 48.9% two-high (Sharp snapshot)); J.Love (pocket, quick, 2.622s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 36% of dropbacks, sack/hit 20%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- BUF target zones in sim: R_SHORT 19%, L_SHORT 16%, M_SHORT 10%, R_BLOS 10%. Short/behind-LOS share of throws under stress 60%.
- GB target zones in sim: R_SHORT 17%, L_SHORT 14%, M_SHORT 12%, R_DEEP 9%. Short/behind-LOS share of throws under stress 57%.
  - T.Kraft (GB): BUF creates stress (5+ rush or 4-man sack/hit) on 47% of dropbacks vs league 41%; T.Kraft (TE) takes 28% of J.Love's checkdowns under stress. [NOT_PROVEN, n=33, held-out: fails]
  - K.Shakir (BUF): GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; K.Shakir (WR) takes 20% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=25, held-out: fails]
  - J.Cook (BUF): GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Cook (RB) takes 19% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=11, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Allen (BUF) | QB | pass 210 / 252 / 294; rush 0 / 0 / 2 | 235.417 |  | PRESSURE_LIMITED (unproven) | GB sends 5+ on 36% of dropbacks (league 31%); J.Allen drops -0.19 EPA/dropback vs 5+ (shrunk, n=136). |
| J.Cook (BUF) | RB | rush 62 / 85 / 113; rec 3 / 12 / 24 | 102.5 |  | CHECKDOWN_VOLUME (unproven) | GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Cook (RB) takes 19% of J.Allen's checkdowns under stress. |
| D.Moore (BUF) | WR | rec yds 29 / 53 / 79; catches 2 / 3 / 4 | 51.6 |  |  | Usage-driven: no matchup edge fired. |
| K.Shakir (BUF) | WR | rec yds 23 / 41 / 63; catches 2 / 4 / 5 | 53.917 |  | CHECKDOWN_VOLUME (unproven) | GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; K.Shakir (WR) takes 20% of J.Allen's checkdowns under stress. |
| D.Kincaid (BUF) | TE | rec yds 19 / 35 / 57; catches 2 / 3 / 4 | 49.182 |  |  | Usage-driven: no matchup edge fired. |
| K.Coleman (BUF) | WR | rec yds 11 / 29 / 53; catches 1 / 2 / 3 | 30.182 |  |  | Usage-driven: no matchup edge fired. |
| T.Johnson (BUF) | RB | rush 0 / 0 / 4; rec 5 / 15 / 29 | 1.9 |  |  | Usage-driven: no matchup edge fired. |
| J.Love (GB) | QB | pass 219 / 263 / 312; rush 0 / 0 / 2 | 281.667 |  |  | Usage-driven: no matchup edge fired. |
| M.Golden (GB) | WR | rec yds 33 / 57 / 87; catches 2 / 4 / 5 | 85.667 |  |  | Usage-driven: no matchup edge fired. |
| J.Jacobs (GB) | RB | rush 19 / 31 / 46; rec 7 / 18 / 32 | 37.25 |  |  | Usage-driven: no matchup edge fired. |
| C.Watson (GB) | WR | rec yds 25 / 47 / 74; catches 2 / 3 / 4 | 90.333 |  |  | Usage-driven: no matchup edge fired. |
| T.Kraft (GB) | TE | rec yds 12 / 26 / 46; catches 2 / 3 / 4 | 34.25 |  | CHECKDOWN_VOLUME (unproven) | BUF creates stress (5+ rush or 4-man sack/hit) on 47% of dropbacks vs league 41%; T.Kraft (TE) takes 28% of J.Love's checkdowns under stress. |
| K.Johnson (GB) | RB | rush 11 / 21 / 32; rec 0 / 0 / 0 | 26.556 |  |  | Usage-driven: no matchup edge fired. |
| S.Williams (GB) | WR | rec yds 0 / 7 / 24; catches 0 / 1 / 2 | 22.571 |  |  | Usage-driven: no matchup edge fired. |
| M.Lloyd (GB) | RB | rush 1 / 6 / 13; rec 0 / 5 / 13 | 17.2 |  |  | Usage-driven: no matchup edge fired. |
| C.Brooks (GB) | RB | rush 0 / 4 / 9; rec 0 / 0 / 12 | 11.714 |  |  | Usage-driven: no matchup edge fired. |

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
