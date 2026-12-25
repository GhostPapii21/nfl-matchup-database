# Week 16 Sunday slate breakdown (2026-12-25)

Built 2026-12-25T02:55:19+00:00 from data through 2026-12-24T01:15:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## GB @ CHI

**Weather:** NWS forecast; wind 20.0 mph, gust 29.9 mph, temperature low 29 F, precipitation chance 0%. Adjustment eligibility: existing_validated_wind_rule; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: CHI -3.5, total 48.5. Wind: 20.0 mph (NWS forecast).
- GB: sim points 14 / 20 / 27 (market implied 22.5), plays 53 / 58 / 62, 3rd-down conv 34%, three-and-out rate 28%.
  - Wind effect applied to GB passing: deep x0.87, yards/att x0.92 from 70 team-games.
- CHI: sim points 16 / 21 / 28 (market implied 26.0), plays 55 / 60 / 65, 3rd-down conv 35%, three-and-out rate 26%.
  - Wind effect applied to CHI passing: deep x0.87, yards/att x0.92 from 70 team-games.

### Trench, blitz and QB pressure battle

- GB offense (J.Love): CHI is a balanced front (5+ rushers 33%, 4-man sack/hit 14%, 69.8% zone / 48.6% two-high (Sharp snapshot)); J.Love (pocket, quick, 2.603s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 33% of dropbacks, sack/hit 16%, sacks 1 / 2 / 4.
- CHI offense (C.Williams): GB is a blitz-heavy front (5+ rushers 37%, 4-man sack/hit 11%, 78.4% zone / 60.2% two-high (Sharp snapshot)); C.Williams (pocket, slow, 3.299s to throw) stalls vs the blitz. Sim: faces 5+ on 37% of dropbacks, sack/hit 14%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- GB target zones in sim: R_SHORT 18%, L_SHORT 16%, M_SHORT 13%, R_BLOS 10%. Short/behind-LOS share of throws under stress 61%.
- CHI target zones in sim: R_SHORT 20%, L_SHORT 13%, M_SHORT 12%, R_INT 10%. Short/behind-LOS share of throws under stress 61%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| C.Williams (CHI) | QB | pass 206 / 248 / 289; rush 0 / 0 / 2 | 265.364 |  | PRESSURE_LIMITED (unproven), WEATHER_CAPPED (unproven) | GB sends 5+ on 37% of dropbacks (league 31%); C.Williams drops -0.14 EPA/dropback vs 5+ (shrunk, n=167). forecast wind 20 mph; historical team-games in this wind: yards/attempt x0.915, deep share x0.871 (n=70). |
| D.Swift (CHI) | RB | rush 15 / 28 / 44; rec 7 / 16 / 29 | 57.846 |  |  | Usage-driven: no matchup edge fired. |
| R.Odunze (CHI) | WR | rec yds 22 / 43 / 68; catches 2 / 3 / 4 | 68.143 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| L.Burden (CHI) | WR | rec yds 25 / 42 / 63; catches 3 / 4 / 5 | 63.286 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| K.Monangai (CHI) | RB | rush 19 / 33 / 50; rec 0 / 5 / 14 | 59.556 |  |  | Usage-driven: no matchup edge fired. |
| C.Loveland (CHI) | TE | rec yds 16 / 30 / 48; catches 2 / 3 / 4 | 36.091 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| K.Raymond (CHI) | WR | rec yds 13 / 27 / 46; catches 2 / 3 / 4 | 30.929 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| R.Johnson (CHI) | RB | rush 7 / 15 / 26; rec 0 / 9 / 21 | 20.6 |  |  | Usage-driven: no matchup edge fired. |
| S.Ahmed (CHI) | RB | rush 4 / 10 / 19; rec 0 / 0 / 0 | 30.75 |  |  | Usage-driven: no matchup edge fired. |
| J.Love (GB) | QB | pass 206 / 248 / 293; rush 0 / 0 / 0 | 276.929 |  | WEATHER_CAPPED (unproven) | forecast wind 20 mph; historical team-games in this wind: yards/attempt x0.915, deep share x0.871 (n=70). |
| J.Jacobs (GB) | RB | rush 25 / 41 / 62; rec 6 / 15 / 29 | 51.167 |  |  | Usage-driven: no matchup edge fired. |
| M.Golden (GB) | WR | rec yds 33 / 57 / 83; catches 3 / 4 / 5 | 82.857 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| C.Watson (GB) | WR | rec yds 30 / 51 / 76; catches 2 / 4 / 5 | 84.857 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| S.Williams (GB) | WR | rec yds 2 / 15 / 32; catches 1 / 1 / 2 | 28.222 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| M.Lloyd (GB) | RB | rush 2 / 7 / 14; rec 0 / 6 / 15 | 17.2 |  |  | Usage-driven: no matchup edge fired. |
| K.Johnson (GB) | RB | rush 6 / 14 / 25; rec 0 / 0 / 0 | 24.2 |  |  | Usage-driven: no matchup edge fired. |
| C.Brooks (GB) | RB | rush 0 / 4 / 10; rec 0 / 7 / 17 | 12.889 |  |  | Usage-driven: no matchup edge fired. |

## BUF @ DEN

**Weather:** NWS forecast; wind 5.0 mph, gust 9.2 mph, temperature low 47 F, precipitation chance 2%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: DEN +3.0, total 52.5. Wind: 5.0 mph (NWS forecast).
- BUF: sim points 16 / 21 / 27 (market implied 27.8), plays 53 / 57 / 62, 3rd-down conv 35%, three-and-out rate 26%.
- DEN: sim points 17 / 21 / 27 (market implied 24.8), plays 55 / 60 / 65, 3rd-down conv 36%, three-and-out rate 27%.

### Trench, blitz and QB pressure battle

- BUF offense (J.Allen): DEN is a blitz-heavy front (5+ rushers 36%, 4-man sack/hit 19%, 72.2% zone / 46.4% two-high (Sharp snapshot)); J.Allen (pocket, average, 2.902s to throw) stalls vs the blitz. Sim: faces 5+ on 36% of dropbacks, sack/hit 18%, sacks 1 / 2 / 3.
- DEN offense (B.Nix): BUF is a balanced front (5+ rushers 34%, 4-man sack/hit 16%, 73.6% zone / 48.9% two-high (Sharp snapshot)); B.Nix (pocket, average, 2.938s to throw) stalls vs the blitz. Sim: faces 5+ on 35% of dropbacks, sack/hit 14%, sacks 1 / 2 / 2.

### Spatial and route matchup edges

- BUF target zones in sim: R_SHORT 18%, L_SHORT 15%, M_SHORT 11%, R_BLOS 9%. Short/behind-LOS share of throws under stress 58%.
- DEN target zones in sim: R_SHORT 24%, L_SHORT 18%, R_BLOS 11%, L_BLOS 10%. Short/behind-LOS share of throws under stress 66%.
  - K.Shakir (BUF): DEN creates stress (5+ rush or 4-man sack/hit) on 48% of dropbacks vs league 41%; K.Shakir (WR) takes 22% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=29, held-out: fails]
  - J.Cook (BUF): DEN creates stress (5+ rush or 4-man sack/hit) on 48% of dropbacks vs league 41%; J.Cook (RB) takes 17% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=11, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Allen (BUF) | QB | pass 207 / 249 / 292; rush 0 / 0 / 1 | 241.214 |  | PRESSURE_LIMITED (unproven) | DEN sends 5+ on 36% of dropbacks (league 31%); J.Allen drops -0.14 EPA/dropback vs 5+ (shrunk, n=150). DEN gets home with 4 (19% sack/hit rate vs league 14%); J.Allen holds the ball 2.90s on average; a 4-man rush plus 7 in coverage should raise sacks. |
| J.Cook (BUF) | RB | rush 58 / 82 / 110; rec 1 / 11 / 23 | 102.929 |  | CHECKDOWN_VOLUME (unproven) | DEN creates stress (5+ rush or 4-man sack/hit) on 48% of dropbacks vs league 41%; J.Cook (RB) takes 17% of J.Allen's checkdowns under stress. |
| D.Moore (BUF) | WR | rec yds 30 / 53 / 80; catches 2 / 3 / 5 | 60.583 |  |  | Usage-driven: no matchup edge fired. |
| K.Shakir (BUF) | WR | rec yds 24 / 42 / 65; catches 2 / 4 / 5 | 60.357 |  | CHECKDOWN_VOLUME (unproven) | DEN creates stress (5+ rush or 4-man sack/hit) on 48% of dropbacks vs league 41%; K.Shakir (WR) takes 22% of J.Allen's checkdowns under stress. |
| D.Kincaid (BUF) | TE | rec yds 17 / 33 / 54; catches 2 / 3 / 4 | 45.0 |  |  | Usage-driven: no matchup edge fired. |
| K.Coleman (BUF) | WR | rec yds 13 / 31 / 55; catches 1 / 2 / 3 | 28.462 |  |  | Usage-driven: no matchup edge fired. |
| T.Johnson (BUF) | RB | rush 0 / 0 / 5; rec 3 / 13 / 26 | 1.667 |  |  | Usage-driven: no matchup edge fired. |
| B.Nix (DEN) | QB | pass 218 / 258 / 302; rush 0 / 0 / 1 | 215.857 |  |  | Usage-driven: no matchup edge fired. |
| J.Coleman (DEN) | RB | rush 34 / 50 / 70; rec 6 / 15 / 28 | 56.111 |  |  | Usage-driven: no matchup edge fired. |
| J.Waddle (DEN) | WR | rec yds 20 / 38 / 60; catches 2 / 3 / 4 | 40.429 |  |  | Usage-driven: no matchup edge fired. |
| R.Harvey (DEN) | RB | rush 5 / 12 / 21; rec 10 / 21 / 36 | 15.222 |  |  | Usage-driven: no matchup edge fired. |
| P.Bryant (DEN) | WR | rec yds 15 / 30 / 49; catches 1 / 2 / 4 | 54.1 |  |  | Usage-driven: no matchup edge fired. |
| C.Sutton (DEN) | WR | rec yds 12 / 27 / 48; catches 1 / 2 / 3 | 23.923 |  |  | Usage-driven: no matchup edge fired. |
| E.Engram (DEN) | TE | rec yds 7 / 18 / 32; catches 1 / 2 / 3 | 21.429 |  |  | Usage-driven: no matchup edge fired. |
| M.Mims (DEN) | WR | rec yds 0 / 9 / 23; catches 0 / 1 / 2 | 18.778 |  |  | Usage-driven: no matchup edge fired. |

## LA @ SEA

**Weather:** NWS forecast; wind 7.0 mph, gust 9.2 mph, temperature low 42 F, precipitation chance 3%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: SEA -3.5, total 38.5. Wind: 7.0 mph (NWS forecast).
- LA: sim points 15 / 20 / 27 (market implied 17.5), plays 54 / 58 / 62, 3rd-down conv 37%, three-and-out rate 25%.
- SEA: sim points 14 / 20 / 26 (market implied 21.0), plays 51 / 56 / 61, 3rd-down conv 36%, three-and-out rate 25%.

### Trench, blitz and QB pressure battle

- LA offense (M.Stafford): SEA is a 4-man front (5+ rushers 25%, 4-man sack/hit 19%, 85.8% zone / 57.9% two-high (Sharp snapshot)); M.Stafford (pocket, average, 2.732s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 24% of dropbacks, sack/hit 18%, sacks 1 / 2 / 3.
- SEA offense (S.Darnold): LA is a balanced front (5+ rushers 29%, 4-man sack/hit 10%, 70.8% zone / 59.7% two-high (Sharp snapshot)); S.Darnold (pocket, average, 2.944s to throw) shreds the blitz. Sim: faces 5+ on 28% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- LA target zones in sim: R_SHORT 22%, L_SHORT 16%, M_SHORT 13%, R_INT 12%. Short/behind-LOS share of throws under stress 61%.
- SEA target zones in sim: R_SHORT 20%, L_SHORT 17%, R_BLOS 11%, M_INT 10%. Short/behind-LOS share of throws under stress 62%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| M.Stafford (LA) | QB | pass 196 / 235 / 274; rush 0 / 0 / 0 | 236.071 |  |  | Usage-driven: no matchup edge fired. |
| B.Corum (LA) | RB | rush 33 / 49 / 70; rec 0 / 8 / 17 | 77.143 |  |  | Usage-driven: no matchup edge fired. |
| K.Williams (LA) | RB | rush 6 / 14 / 24; rec 12 / 23 / 38 | 53.214 |  |  | Usage-driven: no matchup edge fired. |
| K.Mumpfield (LA) | WR | rec yds 10 / 26 / 45; catches 1 / 2 / 3 | 33.615 |  |  | Usage-driven: no matchup edge fired. |
| T.Higbee (LA) | TE | rec yds 13 / 26 / 43; catches 2 / 3 / 4 | 30.154 |  |  | Usage-driven: no matchup edge fired. |
| C.Parkinson (LA) | TE | rec yds 11 / 22 / 38; catches 2 / 3 / 4 | 22.417 |  |  | Usage-driven: no matchup edge fired. |
| R.Rivers (LA) | RB | rush 11 / 22 / 35; rec 0 / 0 / 0 | 50.0 |  |  | Usage-driven: no matchup edge fired. |
| S.Darnold (SEA) | QB | pass 199 / 239 / 281; rush 0 / 0 / 2 | 207.364 |  |  | Usage-driven: no matchup edge fired. |
| J.Smith-Njigba (SEA) | WR | rec yds 53 / 80 / 110; catches 4 / 5 / 7 | 115.214 |  |  | Usage-driven: no matchup edge fired. |
| Z.Charbonnet (SEA) | RB | rush 26 / 41 / 60; rec 1 / 12 / 26 | 69.714 |  |  | Usage-driven: no matchup edge fired. |
| E.Wilson (SEA) | RB | rush 20 / 33 / 50; rec 0 / 9 / 20 | 61.1 |  |  | Usage-driven: no matchup edge fired. |
| A.Barner (SEA) | TE | rec yds 13 / 25 / 42; catches 2 / 3 / 4 | 24.071 |  |  | Usage-driven: no matchup edge fired. |
| R.Shaheed (SEA) | WR | rec yds 8 / 23 / 42; catches 1 / 2 / 3 | 17.5 |  |  | Usage-driven: no matchup edge fired. |
| C.Kupp (SEA) | WR | rec yds 9 / 22 / 39; catches 1 / 2 / 3 | 26.429 |  |  | Usage-driven: no matchup edge fired. |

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
