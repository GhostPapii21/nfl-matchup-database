# Week 16 Sunday slate breakdown (2026-12-26)

Built 2026-12-26T15:12:11+00:00 from data through 2026-12-26T05:45:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## CIN @ IND

**Weather:** NWS forecast; wind 7.0 mph, gust 13.8 mph, temperature low 41 F, precipitation chance 43%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: IND +8.5, total 53.5. Wind: 7.0 mph (NWS forecast).
- CIN: sim points 20 / 24 / 31 (market implied 31.0), plays 53 / 57 / 62, 3rd-down conv 39%, three-and-out rate 22%.
- IND: sim points 17 / 23 / 28 (market implied 22.5), plays 51 / 55 / 60, 3rd-down conv 37%, three-and-out rate 25%.

### Trench, blitz and QB pressure battle

- CIN offense (J.Burrow): IND is a 4-man front (5+ rushers 21%, 4-man sack/hit 15%, 70.3% zone / 48.0% two-high (Sharp snapshot)); J.Burrow (pocket, average, 2.755s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 21% of dropbacks, sack/hit 17%, sacks 1 / 2 / 3.
- IND offense (A.Richardson): CIN is a 4-man front (5+ rushers 18%, 4-man sack/hit 12%, 66.0% zone / 43.3% two-high (Sharp snapshot)); A.Richardson (pocket, slow, 2.961s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 19% of dropbacks, sack/hit 13%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- CIN target zones in sim: R_SHORT 20%, L_SHORT 16%, M_SHORT 13%, R_INT 13%. Short/behind-LOS share of throws under stress 60%.
- IND target zones in sim: L_SHORT 18%, R_SHORT 17%, L_INT 12%, R_INT 10%. Short/behind-LOS share of throws under stress 54%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Burrow (CIN) | QB | pass 243 / 285 / 329; rush 0 / 0 / 0 | 286.857 |  |  | Usage-driven: no matchup edge fired. |
| C.Brown (CIN) | RB | rush 28 / 42 / 61; rec 13 / 25 / 41 | 47.714 |  | BREAKOUT_SPOT (unproven) | CIN is a -8.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| J.Chase (CIN) | WR | rec yds 39 / 62 / 90; catches 3 / 5 / 6 | 92.643 |  |  | Usage-driven: no matchup edge fired. |
| T.Higgins (CIN) | WR | rec yds 29 / 50 / 75; catches 2 / 3 / 5 | 84.083 |  |  | Usage-driven: no matchup edge fired. |
| S.Perine (CIN) | RB | rush 15 / 26 / 41; rec 0 / 9 / 19 | 22.786 |  |  | Usage-driven: no matchup edge fired. |
| T.Brooks (CIN) | RB | rush 3 / 10 / 18; rec 0 / 0 / 0 | 9.75 |  |  | Usage-driven: no matchup edge fired. |
| A.Richardson (IND) | QB | pass 211 / 252 / 295; rush 0 / 0 / 7 | 112.2 |  |  | Usage-driven: no matchup edge fired. |
| J.Taylor (IND) | RB | rush 39 / 60 / 84; rec 8 / 20 / 34 | 72.571 |  | SCRIPT_LIMITED (unproven) | IND is a +8.5 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| K.Allen (IND) | WR | rec yds 28 / 47 / 70; catches 2 / 4 / 5 | 43.143 |  |  | Usage-driven: no matchup edge fired. |
| J.Downs (IND) | WR | rec yds 25 / 45 / 70; catches 2 / 3 / 5 | 39.2 |  |  | Usage-driven: no matchup edge fired. |
| T.Warren (IND) | TE | rec yds 20 / 38 / 57; catches 2 / 3 / 4 | 38.333 |  |  | Usage-driven: no matchup edge fired. |
| A.Gould (IND) | WR | rec yds 6 / 18 / 36; catches 1 / 2 / 3 | 33.833 |  |  | Usage-driven: no matchup edge fired. |
| S.McGowan (IND) | RB | rush 8 / 17 / 31; rec 0 / 0 / 0 | 28.917 |  |  | Usage-driven: no matchup edge fired. |

## WAS @ MIN

**Weather:** indoor; wind 0.0 mph, gust None mph, temperature low None F, precipitation chance None%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: MIN -7.0, total 42.5. Wind: 0.0 mph (indoor).
- WAS: sim points 14 / 20 / 27 (market implied 17.8), plays 51 / 56 / 61, 3rd-down conv 33%, three-and-out rate 29%.
- MIN: sim points 17 / 22 / 28 (market implied 24.8), plays 55 / 60 / 64, 3rd-down conv 38%, three-and-out rate 25%.

### Trench, blitz and QB pressure battle

- WAS offense (J.Daniels): MIN is a blitz-heavy front (5+ rushers 67%, 4-man sack/hit 22%, 86.1% zone / 66.6% two-high (Sharp snapshot)); J.Daniels (pocket, average, 2.782s to throw) shreds the blitz. Sim: faces 5+ on 67% of dropbacks, sack/hit 21%, sacks 2 / 4 / 5.
- MIN offense (QB): MIN vs WAS: not enough charted dropbacks to describe the matchup. Sim: faces 5+ on 44% of dropbacks, sack/hit 15%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- WAS target zones in sim: L_SHORT 21%, R_SHORT 20%, M_SHORT 12%, R_INT 9%. Short/behind-LOS share of throws under stress 65%.
- MIN target zones in sim: R_SHORT 20%, L_SHORT 17%, M_SHORT 11%, R_INT 9%. Short/behind-LOS share of throws under stress 62%.
  - S.Diggs (WAS): MIN creates stress (5+ rush or 4-man sack/hit) on 71% of dropbacks vs league 41%; S.Diggs (WR) takes 18% of J.Daniels's checkdowns under stress. [NOT_PROVEN, n=30, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Jefferson (MIN) | WR | rec yds 38 / 60 / 87; catches 3 / 5 / 6 | 75.615 |  |  | Usage-driven: no matchup edge fired. |
| J.Mason (MIN) | RB | rush 26 / 39 / 55; rec 0 / 0 / 11 | 45.6 |  | BREAKOUT_SPOT (unproven) | MIN is a -7.0 favourite; leading scripts add 4th-quarter clock-killing carries. |
| A.Jones (MIN) | RB | rush 20 / 32 / 46; rec 0 / 9 / 19 | 50.929 |  | BREAKOUT_SPOT (unproven) | MIN is a -7.0 favourite; leading scripts add 4th-quarter clock-killing carries. |
| J.Addison (MIN) | WR | rec yds 13 / 30 / 52; catches 1 / 2 / 3 | 44.9 |  |  | Usage-driven: no matchup edge fired. |
| T.Hockenson (MIN) | TE | rec yds 15 / 30 / 53; catches 2 / 3 / 4 | 46.462 |  |  | Usage-driven: no matchup edge fired. |
| T.Felton (MIN) | WR | rec yds 0 / 12 / 27; catches 1 / 1 / 2 | 17.222 |  |  | Usage-driven: no matchup edge fired. |
| J.Daniels (WAS) | QB | pass 200 / 243 / 285; rush 0 / 0 / 3 | 184.917 |  | BLITZ_BEATER (unproven) | MIN sends 5+ on 63% of dropbacks (league 31%); J.Daniels is +0.11 EPA/dropback better vs 5+ than vs 4 (shrunk, n=120). |
| J.Croskey-Merritt (WAS) | RB | rush 25 / 40 / 59; rec 0 / 1 / 13 | 51.6 |  | SCRIPT_LIMITED (unproven) | WAS is a +7.0 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| S.Diggs (WAS) | WR | rec yds 26 / 44 / 67; catches 3 / 4 / 5 | 49.923 |  | CHECKDOWN_VOLUME (unproven) | MIN creates stress (5+ rush or 4-man sack/hit) on 71% of dropbacks vs league 41%; S.Diggs (WR) takes 18% of J.Daniels's checkdowns under stress. |
| A.Williams (WAS) | WR | rec yds 16 / 32 / 54; catches 2 / 3 / 4 | 43.833 |  |  | Usage-driven: no matchup edge fired. |
| C.Okonkwo (WAS) | TE | rec yds 15 / 30 / 52; catches 2 / 3 / 4 | 32.5 |  |  | Usage-driven: no matchup edge fired. |
| R.White (WAS) | RB | rush 6 / 12 / 22; rec 4 / 12 / 25 | 28.0 |  |  | Usage-driven: no matchup edge fired. |
| A.Ekeler (WAS) | RB | rush 5 / 11 / 20; rec 4 / 14 / 27 | 21.455 |  |  | Usage-driven: no matchup edge fired. |
| T.Burks (WAS) | WR | rec yds 0 / 17 / 37; catches 0 / 1 / 2 | 35.667 |  |  | Usage-driven: no matchup edge fired. |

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
