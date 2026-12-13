# Week 14 Sunday slate breakdown (2026-12-13)

Built 2026-12-13T14:42:46+00:00 from data through 2026-12-11T05:45:00+00:00 (every source stamped before the first kickoff). 2000 play-by-play sims per game. Floor / median / ceiling = 25th / 50th / 75th percentile.

**How to read the tags.** A tag without "(unproven)" comes from a causal edge that beat a control group out of sample and is allowed to move the sim. "(unproven)" means the mechanism is real in the data we have but has not held up held-out yet, so it explains the matchup and does not change the numbers.

**Edge reliability right now:** blitz_beater too_small (held-out n=6, lift 0.518); blitz_struggler too_small (held-out n=10, lift 0.47); four_man_vs_slow_qb too_small (held-out n=10, lift 0.125); checkdown_volume fails (held-out n=26, lift -0.145); spatial_breakout too_small (held-out n=10, lift -0.114); spatial_fade too_small (held-out n=0, lift None); wind_cap too_small (held-out n=11, lift 0.064); script_limited_rb too_small (held-out n=19, lift 0.024); script_boost_rb too_small (held-out n=18, lift 0.003); drive_sustain too_small (held-out n=11, lift -0.141).

**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE 22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has only n=24. The sim on its own does not beat the line.

## ATL @ CLE

**Weather:** NWS forecast; wind 12.0 mph, gust 23.0 mph, temperature low 49 F, precipitation chance 79%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: CLE -3.0, total 35.5. Wind: 12.0 mph (NWS forecast).
- ATL: sim points 17 / 21 / 28 (market implied 16.2), plays 53 / 57 / 61, 3rd-down conv 35%, three-and-out rate 25%.
- CLE: sim points 17 / 23 / 28 (market implied 19.2), plays 55 / 59 / 64, 3rd-down conv 35%, three-and-out rate 26%.

### Trench, blitz and QB pressure battle

- ATL offense (A.Dalton): CLE is a balanced front (5+ rushers 28%, 4-man sack/hit 14%, 53.0% zone / 24.0% two-high (Sharp snapshot)); A.Dalton (pocket, quick, 2.619s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 28% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.
- CLE offense (S.Sanders): ATL is a balanced front (5+ rushers 27%, 4-man sack/hit 15%, 70.3% zone / 33.3% two-high (Sharp snapshot)); S.Sanders (pocket, slow, 3.157s to throw) shreds the blitz. Sim: faces 5+ on 27% of dropbacks, sack/hit 19%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- ATL target zones in sim: R_SHORT 18%, L_SHORT 13%, M_SHORT 13%, R_DEEP 11%. Short/behind-LOS share of throws under stress 53%.
- CLE target zones in sim: L_SHORT 18%, R_SHORT 15%, M_SHORT 13%, R_BLOS 11%. Short/behind-LOS share of throws under stress 65%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| A.Dalton (ATL) | QB | pass 205 / 244 / 290; rush 0 / 2 / 9 | 126.5 |  |  | Usage-driven: no matchup edge fired. |
| B.Robinson (ATL) | RB | rush 55 / 79 / 110; rec 6 / 16 / 30 | 93.333 |  |  | Usage-driven: no matchup edge fired. |
| D.London (ATL) | WR | rec yds 43 / 67 / 95; catches 4 / 5 / 7 | 83.083 |  |  | Usage-driven: no matchup edge fired. |
| J.Dotson (ATL) | WR | rec yds 8 / 25 / 48; catches 1 / 2 / 3 | 41.6 |  |  | Usage-driven: no matchup edge fired. |
| K.Pitts (ATL) | TE | rec yds 10 / 23 / 42; catches 1 / 2 / 3 | 27.75 |  |  | Usage-driven: no matchup edge fired. |
| K.Herbert (ATL) | RB | rush 0 / 4 / 11; rec 0 / 0 / 14 | 7.0 |  |  | Usage-driven: no matchup edge fired. |
| S.Sanders (CLE) | QB | pass 219 / 261 / 306; rush 0 / 3 / 11 | 101.6 |  |  | Usage-driven: no matchup edge fired. |
| Q.Judkins (CLE) | RB | rush 29 / 48 / 69; rec 0 / 9 / 20 | 47.455 |  |  | Usage-driven: no matchup edge fired. |
| H.Fannin (CLE) | TE | rec yds 28 / 45 / 67; catches 3 / 5 / 6 | 54.75 |  |  | Usage-driven: no matchup edge fired. |
| K.Concepcion (CLE) | WR | rec yds 21 / 38 / 61; catches 2 / 3 / 4 | 50.333 |  |  | Usage-driven: no matchup edge fired. |
| D.Sampson (CLE) | RB | rush 7 / 17 / 29; rec 10 / 20 / 35 | 19.167 |  |  | Usage-driven: no matchup edge fired. |
| D.Boston (CLE) | WR | rec yds 16 / 34 / 57; catches 2 / 3 / 4 | 49.273 |  |  | Usage-driven: no matchup edge fired. |
| J.Jeudy (CLE) | WR | rec yds 8 / 22 / 40; catches 1 / 2 / 3 | 33.091 |  |  | Usage-driven: no matchup edge fired. |
| R.Sanders (CLE) | RB | rush 2 / 7 / 16; rec 0 / 7 / 18 | 9.333 |  |  | Usage-driven: no matchup edge fired. |

## CHI @ MIA

**Weather:** NWS forecast; wind 18.0 mph, gust 31.1 mph, temperature low 81 F, precipitation chance 24%. Adjustment eligibility: existing_validated_wind_rule; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: MIA +15.5, total 40.5. Wind: 18.0 mph (NWS forecast).
- CHI: sim points 20 / 24 / 31 (market implied 28.0), plays 57 / 62 / 66, 3rd-down conv 39%, three-and-out rate 24%.
  - Wind effect applied to CHI passing: deep x0.94, yards/att x0.93 from 342 team-games.
- MIA: sim points 12 / 17 / 24 (market implied 12.5), plays 51 / 55 / 60, 3rd-down conv 31%, three-and-out rate 31%.
  - Wind effect applied to MIA passing: deep x0.94, yards/att x0.93 from 342 team-games.

### Trench, blitz and QB pressure battle

- CHI offense (C.Williams): MIA is a 4-man front (5+ rushers 22%, 4-man sack/hit 14%, 76.8% zone / 51.5% two-high (Sharp snapshot)); C.Williams (pocket, slow, 3.234s to throw) stalls vs the blitz. Sim: faces 5+ on 22% of dropbacks, sack/hit 13%, sacks 1 / 2 / 3.
- MIA offense (K.McCord): CHI is a balanced front (5+ rushers 35%, 4-man sack/hit 14%, 69.8% zone / 48.6% two-high (Sharp snapshot)); K.McCord (pocket, average, 2.936s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 34% of dropbacks, sack/hit 19%, sacks 2 / 3 / 5.

### Spatial and route matchup edges

- CHI target zones in sim: R_SHORT 20%, L_SHORT 13%, M_SHORT 12%, R_INT 10%. Short/behind-LOS share of throws under stress 60%.
- MIA target zones in sim: L_SHORT 20%, R_SHORT 19%, R_DEEP 9%, L_INT 9%. Short/behind-LOS share of throws under stress 60%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| C.Williams (CHI) | QB | pass 226 / 270 / 312; rush 0 / 0 / 3 | 256.222 |  | WEATHER_CAPPED (unproven) | forecast wind 18 mph; historical team-games in this wind: yards/attempt x0.931, deep share x0.945 (n=342). |
| K.Monangai (CHI) | RB | rush 23 / 39 / 58; rec 0 / 5 / 14 | 58.857 |  | BREAKOUT_SPOT (unproven) | CHI is a -15.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| D.Swift (CHI) | RB | rush 17 / 29 / 44; rec 6 / 16 / 28 | 60.583 |  | BREAKOUT_SPOT (unproven) | CHI is a -15.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| L.Burden (CHI) | WR | rec yds 24 / 41 / 64; catches 2 / 4 / 5 | 61.083 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| R.Odunze (CHI) | WR | rec yds 22 / 42 / 65; catches 2 / 3 / 4 | 65.75 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| C.Loveland (CHI) | TE | rec yds 16 / 33 / 52; catches 2 / 3 / 4 | 36.091 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| R.Johnson (CHI) | RB | rush 7 / 15 / 26; rec 0 / 10 / 22 | 20.6 |  |  | Usage-driven: no matchup edge fired. |
| K.Raymond (CHI) | WR | rec yds 13 / 26 / 44; catches 2 / 3 / 4 | 27.667 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| S.Carlson (CHI) | TE | rec yds 5 / 16 / 30; catches 1 / 2 / 3 | 20.0 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| S.Ahmed (CHI) | RB | rush 4 / 11 / 20; rec 0 / 0 / 0 | 36.0 |  |  | Usage-driven: no matchup edge fired. |
| K.McCord (MIA) | QB | pass 178 / 217 / 256; rush 0 / 0 / 7 | 172.75 |  | WEATHER_CAPPED (unproven) | forecast wind 18 mph; historical team-games in this wind: yards/attempt x0.931, deep share x0.945 (n=342). |
| O.Gordon (MIA) | RB | rush 34 / 52 / 77; rec 6 / 14 / 27 | 64.091 |  | SCRIPT_LIMITED (unproven) | MIA is a +15.5 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| C.Douglas (MIA) | WR | rec yds 27 / 49 / 73; catches 2 / 3 / 5 | 57.333 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| K.Coleman (MIA) | WR | rec yds 10 / 23 / 42; catches 1 / 2 / 3 | 9.727 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| C.Bell (MIA) | WR | rec yds 7 / 22 / 43; catches 1 / 2 / 3 | 19.364 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| G.Dulcich (MIA) | TE | rec yds 13 / 26 / 43; catches 2 / 3 / 4 | 31.818 |  | WEATHER_CAPPED (unproven) | Usage-driven: no matchup edge fired. |
| J.Wright (MIA) | RB | rush 4 / 11 / 21; rec 0 / 9 / 19 | 5.0 |  |  | Usage-driven: no matchup edge fired. |

## DEN @ NYJ

**Weather:** NWS forecast; wind 9.0 mph, gust 16.1 mph, temperature low 54 F, precipitation chance 2%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: NYJ +3.0, total 42.5. Wind: 9.0 mph (NWS forecast).
- DEN: sim points 14 / 21 / 27 (market implied 22.8), plays 54 / 58 / 63, 3rd-down conv 36%, three-and-out rate 27%.
- NYJ: sim points 14 / 20 / 27 (market implied 19.8), plays 52 / 57 / 61, 3rd-down conv 34%, three-and-out rate 29%.

### Trench, blitz and QB pressure battle

- DEN offense (B.Nix): NYJ is a balanced front (5+ rushers 35%, 4-man sack/hit 14%, 66.3% zone / 50.2% two-high (Sharp snapshot)); B.Nix (pocket, average, 2.944s to throw) stalls vs the blitz. Sim: faces 5+ on 35% of dropbacks, sack/hit 12%, sacks 1 / 2 / 3.
- NYJ offense (G.Smith): DEN is a balanced front (5+ rushers 35%, 4-man sack/hit 20%, 72.2% zone / 46.4% two-high (Sharp snapshot)); G.Smith (pocket, average, 2.942s to throw) stalls vs the blitz. Sim: faces 5+ on 35% of dropbacks, sack/hit 21%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- DEN target zones in sim: R_SHORT 23%, L_SHORT 19%, R_BLOS 11%, L_BLOS 10%. Short/behind-LOS share of throws under stress 70%.
- NYJ target zones in sim: R_SHORT 22%, L_SHORT 17%, M_SHORT 10%, R_BLOS 10%. Short/behind-LOS share of throws under stress 66%.
  - E.Engram (DEN): NYJ creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; E.Engram (TE) takes 15% of B.Nix's checkdowns under stress. [NOT_PROVEN, n=14, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| B.Nix (DEN) | QB | pass 206 / 249 / 292; rush 0 / 0 / 2 | 198.5 |  |  | Usage-driven: no matchup edge fired. |
| J.Coleman (DEN) | RB | rush 39 / 58 / 80; rec 9 / 19 / 35 | 59.714 |  |  | Usage-driven: no matchup edge fired. |
| J.Waddle (DEN) | WR | rec yds 20 / 37 / 59; catches 2 / 3 / 4 | 41.25 |  |  | Usage-driven: no matchup edge fired. |
| R.Harvey (DEN) | RB | rush 4 / 11 / 19; rec 10 / 21 / 37 | 14.857 |  |  | Usage-driven: no matchup edge fired. |
| C.Sutton (DEN) | WR | rec yds 12 / 28 / 49; catches 1 / 2 / 3 | 24.545 |  |  | Usage-driven: no matchup edge fired. |
| P.Bryant (DEN) | WR | rec yds 11 / 26 / 45; catches 1 / 2 / 3 | 47.25 |  |  | Usage-driven: no matchup edge fired. |
| E.Engram (DEN) | TE | rec yds 8 / 20 / 37; catches 1 / 2 / 3 | 20.25 |  | CHECKDOWN_VOLUME (unproven) | NYJ creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; E.Engram (TE) takes 15% of B.Nix's checkdowns under stress. |
| M.Mims (DEN) | WR | rec yds 0 / 8 / 23; catches 0 / 1 / 2 | 18.778 |  |  | Usage-driven: no matchup edge fired. |
| G.Smith (NYJ) | QB | pass 198 / 239 / 282; rush 0 / 0 / 2 | 220.417 |  | PRESSURE_LIMITED (unproven) | DEN gets home with 4 (20% sack/hit rate vs league 14%); G.Smith holds the ball 2.94s on average; a 4-man rush plus 7 in coverage should raise sacks. |
| B.Hall (NYJ) | RB | rush 24 / 40 / 59; rec 2 / 11 / 22 | 53.429 |  |  | Usage-driven: no matchup edge fired. |
| G.Wilson (NYJ) | WR | rec yds 25 / 46 / 72; catches 2 / 3 / 4 | 69.636 |  |  | Usage-driven: no matchup edge fired. |
| B.Allen (NYJ) | RB | rush 18 / 31 / 48; rec 0 / 10 / 20 | 63.917 |  |  | Usage-driven: no matchup edge fired. |
| A.Mitchell (NYJ) | WR | rec yds 16 / 36 / 60; catches 1 / 2 / 3 | 52.375 |  |  | Usage-driven: no matchup edge fired. |
| O.Cooper (NYJ) | WR | rec yds 10 / 24 / 43; catches 1 / 2 / 3 | 76.5 |  |  | Usage-driven: no matchup edge fired. |
| M.Taylor (NYJ) | TE | rec yds 7 / 19 / 35; catches 1 / 2 / 3 | 26.889 |  |  | Usage-driven: no matchup edge fired. |
| K.Sadiq (NYJ) | TE | rec yds 2 / 13 / 28; catches 1 / 1 / 2 | 23.083 |  |  | Usage-driven: no matchup edge fired. |

## HOU @ WAS

**Weather:** NWS forecast; wind 9.0 mph, gust 20.7 mph, temperature low 55 F, precipitation chance 2%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: WAS +3.0, total 45.5. Wind: 9.0 mph (NWS forecast).
- HOU: sim points 17 / 24 / 31 (market implied 24.2), plays 54 / 59 / 64, 3rd-down conv 38%, three-and-out rate 25%.
- WAS: sim points 17 / 21 / 28 (market implied 21.2), plays 54 / 58 / 63, 3rd-down conv 35%, three-and-out rate 27%.

### Trench, blitz and QB pressure battle

- HOU offense (C.Stroud): WAS is a blitz-heavy front (5+ rushers 44%, 4-man sack/hit 12%, 78.2% zone / 60.3% two-high (Sharp snapshot)); C.Stroud (pocket, average, 2.864s to throw) shreds the blitz. Sim: faces 5+ on 44% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.
- WAS offense (J.Daniels): HOU is a 4-man front (5+ rushers 25%, 4-man sack/hit 16%, 81.7% zone / 42.9% two-high (Sharp snapshot)); J.Daniels (pocket, average, 2.802s to throw) shreds the blitz. Sim: faces 5+ on 25% of dropbacks, sack/hit 15%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- HOU target zones in sim: R_SHORT 19%, L_SHORT 15%, M_SHORT 13%, R_INT 10%. Short/behind-LOS share of throws under stress 58%.
- WAS target zones in sim: R_SHORT 20%, L_SHORT 20%, M_SHORT 13%, R_INT 8%. Short/behind-LOS share of throws under stress 63%.
  - X.Hutchinson (HOU): WAS creates stress (5+ rush or 4-man sack/hit) on 50% of dropbacks vs league 41%; X.Hutchinson (WR) takes 16% of C.Stroud's checkdowns under stress. [NOT_PROVEN, n=26, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| C.Stroud (HOU) | QB | pass 249 / 294 / 342; rush 0 / 0 / 3 | 270.0 |  | BLITZ_BEATER (unproven) | WAS sends 5+ on 43% of dropbacks (league 31%); C.Stroud is +0.09 EPA/dropback better vs 5+ than vs 4 (shrunk, n=131). |
| W.Marks (HOU) | RB | rush 33 / 49 / 66; rec 4 / 13 / 24 | 40.818 |  |  | Usage-driven: no matchup edge fired. |
| N.Collins (HOU) | WR | rec yds 29 / 51 / 78; catches 2 / 4 / 5 | 65.3 |  |  | Usage-driven: no matchup edge fired. |
| M.Harrison (HOU) | WR | rec yds 20 / 41 / 65; catches 1 / 3 / 4 | 28.444 |  |  | Usage-driven: no matchup edge fired. |
| X.Hutchinson (HOU) | WR | rec yds 18 / 36 / 57; catches 2 / 3 / 4 | 37.667 |  | CHECKDOWN_VOLUME (unproven) | WAS creates stress (5+ rush or 4-man sack/hit) on 50% of dropbacks vs league 41%; X.Hutchinson (WR) takes 16% of C.Stroud's checkdowns under stress. |
| T.Dell (HOU) | WR | rec yds 9 / 26 / 47; catches 1 / 2 / 3 | 47.5 |  |  | Usage-driven: no matchup edge fired. |
| D.Schultz (HOU) | TE | rec yds 12 / 27 / 44; catches 2 / 3 / 4 | 34.75 |  |  | Usage-driven: no matchup edge fired. |
| E.Demercado (HOU) | RB | rush 11 / 21 / 33; rec 0 / 0 / 0 | 16.0 |  |  | Usage-driven: no matchup edge fired. |
| J.Daniels (WAS) | QB | pass 227 / 272 / 314; rush 0 / 0 / 3 | 194.8 |  |  | Usage-driven: no matchup edge fired. |
| S.Diggs (WAS) | WR | rec yds 27 / 44 / 67; catches 3 / 4 / 5 | 47.909 |  |  | Usage-driven: no matchup edge fired. |
| J.Croskey-Merritt (WAS) | RB | rush 18 / 30 / 44; rec 0 / 6 / 16 | 44.0 |  |  | Usage-driven: no matchup edge fired. |
| C.Okonkwo (WAS) | TE | rec yds 18 / 34 / 55; catches 2 / 3 / 4 | 36.9 |  |  | Usage-driven: no matchup edge fired. |
| R.White (WAS) | RB | rush 10 / 19 / 30; rec 4 / 13 / 24 | 31.889 |  |  | Usage-driven: no matchup edge fired. |
| A.Williams (WAS) | WR | rec yds 17 / 32 / 54; catches 2 / 3 / 4 | 43.636 |  |  | Usage-driven: no matchup edge fired. |
| A.Ekeler (WAS) | RB | rush 6 / 13 / 22; rec 3 / 12 / 23 | 20.556 |  |  | Usage-driven: no matchup edge fired. |
| T.Burks (WAS) | WR | rec yds 4 / 21 / 42; catches 1 / 1 / 2 | 38.4 |  |  | Usage-driven: no matchup edge fired. |
| V.Jefferson (WAS) | WR | rec yds 5 / 20 / 37; catches 1 / 1 / 2 | 21.25 |  |  | Usage-driven: no matchup edge fired. |

## IND @ PHI

**Weather:** NWS forecast; wind 10.0 mph, gust 18.4 mph, temperature low 54 F, precipitation chance 2%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: PHI -3.0, total 42.5. Wind: 10.0 mph (NWS forecast).
- IND: sim points 17 / 24 / 30 (market implied 19.8), plays 53 / 58 / 63, 3rd-down conv 37%, three-and-out rate 24%.
- PHI: sim points 17 / 24 / 30 (market implied 22.8), plays 53 / 58 / 63, 3rd-down conv 38%, three-and-out rate 24%.

### Trench, blitz and QB pressure battle

- IND offense (A.Richardson): PHI is a 4-man front (5+ rushers 24%, 4-man sack/hit 12%, 73.8% zone / 42.1% two-high (Sharp snapshot)); A.Richardson (pocket, average, 2.665s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 24% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.
- PHI offense (QB): PHI vs IND: not enough charted dropbacks to describe the matchup. Sim: faces 5+ on 21% of dropbacks, sack/hit 15%, sacks 1 / 2 / 4.

### Spatial and route matchup edges

- IND target zones in sim: R_SHORT 19%, L_SHORT 17%, M_SHORT 11%, R_INT 9%. Short/behind-LOS share of throws under stress 61%.
- PHI target zones in sim: R_SHORT 19%, L_SHORT 17%, M_SHORT 11%, R_INT 9%. Short/behind-LOS share of throws under stress 61%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| A.Richardson (IND) | QB | pass 218 / 258 / 301; rush 0 / 4 / 10 | 68.667 |  |  | Usage-driven: no matchup edge fired. |
| J.Taylor (IND) | RB | rush 38 / 57 / 80; rec 10 / 22 / 36 | 74.417 |  |  | Usage-driven: no matchup edge fired. |
| J.Downs (IND) | WR | rec yds 22 / 41 / 64; catches 2 / 3 / 4 | 43.462 |  |  | Usage-driven: no matchup edge fired. |
| K.Allen (IND) | WR | rec yds 24 / 41 / 64; catches 2 / 3 / 5 | 46.833 |  |  | Usage-driven: no matchup edge fired. |
| T.Warren (IND) | TE | rec yds 20 / 37 / 56; catches 2 / 3 / 4 | 36.1 |  |  | Usage-driven: no matchup edge fired. |
| W.Mallory (IND) | TE | rec yds 6 / 22 / 42; catches 1 / 2 / 2 | 10.0 |  |  | Usage-driven: no matchup edge fired. |
| S.McGowan (IND) | RB | rush 12 / 22 / 36; rec 0 / 0 / 0 | 26.545 |  |  | Usage-driven: no matchup edge fired. |
| D.Smith (PHI) | WR | rec yds 38 / 63 / 91; catches 3 / 4 / 6 | 87.286 |  |  | Usage-driven: no matchup edge fired. |
| S.Barkley (PHI) | RB | rush 22 / 36 / 55; rec 0 / 0 / 11 | 47.8 |  |  | Usage-driven: no matchup edge fired. |
| E.Mitchell (PHI) | RB | rush 7 / 15 / 26; rec 4 / 15 / 31 | 17.0 |  |  | Usage-driven: no matchup edge fired. |
| M.Lemon (PHI) | WR | rec yds 13 / 26 / 43; catches 1 / 2 / 3 | 32.25 |  |  | Usage-driven: no matchup edge fired. |
| W.Shipley (PHI) | RB | rush 9 / 17 / 29; rec 0 / 0 / 11 | 17.875 |  |  | Usage-driven: no matchup edge fired. |
| D.Goedert (PHI) | TE | rec yds 10 / 23 / 39; catches 1 / 2 / 3 | 39.444 |  |  | Usage-driven: no matchup edge fired. |
| D.Cooper (PHI) | WR | rec yds 7 / 20 / 39; catches 1 / 2 / 2 | 30.3 |  |  | Usage-driven: no matchup edge fired. |

## KC @ CIN

**Weather:** NWS forecast; wind 2.0 mph, gust 8.1 mph, temperature low 49 F, precipitation chance 96%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: CIN +2.5, total 47.5. Wind: 2.0 mph (NWS forecast).
- KC: sim points 20 / 24 / 31 (market implied 25.0), plays 55 / 59 / 64, 3rd-down conv 37%, three-and-out rate 24%.
- CIN: sim points 17 / 23 / 28 (market implied 22.5), plays 56 / 60 / 65, 3rd-down conv 37%, three-and-out rate 25%.

### Trench, blitz and QB pressure battle

- KC offense (P.Mahomes): CIN is a 4-man front (5+ rushers 18%, 4-man sack/hit 13%, 66.0% zone / 43.3% two-high (Sharp snapshot)); P.Mahomes (pocket, average, 2.713s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 18% of dropbacks, sack/hit 16%, sacks 1 / 2 / 3.
- CIN offense (J.Burrow): KC is a balanced front (5+ rushers 27%, 4-man sack/hit 12%, 75.3% zone / 56.7% two-high (Sharp snapshot)); J.Burrow (pocket, average, 2.733s to throw) stalls vs the blitz. Sim: faces 5+ on 27% of dropbacks, sack/hit 16%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- KC target zones in sim: R_SHORT 19%, L_SHORT 14%, R_BLOS 14%, M_SHORT 11%. Short/behind-LOS share of throws under stress 63%.
- CIN target zones in sim: R_SHORT 20%, L_SHORT 17%, M_SHORT 14%, R_INT 12%. Short/behind-LOS share of throws under stress 61%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Burrow (CIN) | QB | pass 247 / 289 / 332; rush 0 / 0 / 2 | 295.167 |  |  | Usage-driven: no matchup edge fired. |
| J.Chase (CIN) | WR | rec yds 37 / 60 / 86; catches 3 / 5 / 6 | 91.333 |  |  | Usage-driven: no matchup edge fired. |
| C.Brown (CIN) | RB | rush 17 / 28 / 41; rec 13 / 26 / 40 | 41.667 |  |  | Usage-driven: no matchup edge fired. |
| T.Higgins (CIN) | WR | rec yds 30 / 48 / 72; catches 2 / 3 / 5 | 86.7 |  |  | Usage-driven: no matchup edge fired. |
| S.Perine (CIN) | RB | rush 17 / 29 / 43; rec 0 / 7 / 17 | 25.0 |  |  | Usage-driven: no matchup edge fired. |
| A.Iosivas (CIN) | WR | rec yds 5 / 19 / 36; catches 1 / 1 / 2 | 28.75 |  |  | Usage-driven: no matchup edge fired. |
| M.Gesicki (CIN) | TE | rec yds 5 / 18 / 32; catches 1 / 1 / 2 | 32.818 |  |  | Usage-driven: no matchup edge fired. |
| T.Brooks (CIN) | RB | rush 5 / 12 / 21; rec 0 / 0 / 0 | 12.0 |  |  | Usage-driven: no matchup edge fired. |
| P.Mahomes (KC) | QB | pass 235 / 278 / 323; rush 0 / 0 / 1 | 266.5 |  |  | Usage-driven: no matchup edge fired. |
| K.Walker (KC) | RB | rush 27 / 43 / 65; rec 13 / 26 / 44 | 103.556 |  |  | Usage-driven: no matchup edge fired. |
| E.Johnson (KC) | RB | rush 23 / 37 / 54; rec 7 / 18 / 32 | 32.25 |  |  | Usage-driven: no matchup edge fired. |
| T.Kelce (KC) | TE | rec yds 27 / 47 / 72; catches 2 / 4 / 5 | 55.917 |  |  | Usage-driven: no matchup edge fired. |
| R.Rice (KC) | WR | rec yds 24 / 42 / 67; catches 2 / 3 / 5 | 55.333 |  |  | Usage-driven: no matchup edge fired. |
| X.Worthy (KC) | WR | rec yds 19 / 39 / 63; catches 2 / 3 / 4 | 30.917 |  |  | Usage-driven: no matchup edge fired. |
| N.Gray (KC) | TE | rec yds 6 / 17 / 33; catches 1 / 2 / 3 | 21.25 |  |  | Usage-driven: no matchup edge fired. |

## NO @ CAR

**Weather:** NWS forecast; wind 5.0 mph, gust 10.4 mph, temperature low 58 F, precipitation chance 32%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: CAR -5.5, total 45.5. Wind: 5.0 mph (NWS forecast).
- NO: sim points 17 / 24 / 30 (market implied 20.0), plays 56 / 61 / 65, 3rd-down conv 36%, three-and-out rate 25%.
- CAR: sim points 20 / 24 / 31 (market implied 25.5), plays 56 / 61 / 66, 3rd-down conv 36%, three-and-out rate 26%.

### Trench, blitz and QB pressure battle

- NO offense (S.Rattler): CAR is a balanced front (5+ rushers 28%, 4-man sack/hit 9%, 86.0% zone / 42.8% two-high (Sharp snapshot)); S.Rattler (pocket, average, 2.932s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 28% of dropbacks, sack/hit 13%, sacks 1 / 2 / 3.
- CAR offense (B.Young): NO is a blitz-heavy front (5+ rushers 36%, 4-man sack/hit 14%, 74.0% zone / 32.1% two-high (Sharp snapshot)); B.Young (pocket, average, 2.774s to throw) stalls vs the blitz. Sim: faces 5+ on 36% of dropbacks, sack/hit 17%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- NO target zones in sim: R_SHORT 19%, L_SHORT 17%, M_SHORT 11%, R_INT 9%. Short/behind-LOS share of throws under stress 62%.
- CAR target zones in sim: R_SHORT 18%, L_SHORT 17%, M_SHORT 13%, L_INT 9%. Short/behind-LOS share of throws under stress 63%.
  - C.Hubbard (CAR): NO creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; C.Hubbard (RB) takes 19% of B.Young's checkdowns under stress. [NOT_PROVEN, n=13, held-out: fails]
  - J.Coker (CAR): NO creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Coker (WR) takes 16% of B.Young's checkdowns under stress. [NOT_PROVEN, n=28, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| B.Young (CAR) | QB | pass 237 / 281 / 325; rush 0 / 0 / 1 | 267.5 |  | PRESSURE_LIMITED (unproven) | NO sends 5+ on 35% of dropbacks (league 31%); B.Young drops -0.16 EPA/dropback vs 5+ (shrunk, n=154). |
| C.Hubbard (CAR) | RB | rush 47 / 68 / 96; rec 12 / 25 / 40 | 90.0 |  | CHECKDOWN_VOLUME (unproven) | NO creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; C.Hubbard (RB) takes 19% of B.Young's checkdowns under stress. |
| T.McMillan (CAR) | WR | rec yds 38 / 63 / 90; catches 3 / 4 / 6 | 75.167 |  |  | Usage-driven: no matchup edge fired. |
| J.Coker (CAR) | WR | rec yds 28 / 47 / 73; catches 2 / 3 / 5 | 55.545 |  | CHECKDOWN_VOLUME (unproven) | NO creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Coker (WR) takes 16% of B.Young's checkdowns under stress. |
| D.Waller (CAR) | TE | rec yds 9 / 24 / 45; catches 1 / 2 / 3 | 34.167 |  |  | Usage-driven: no matchup edge fired. |
| T.Tremble (CAR) | TE | rec yds 9 / 20 / 35; catches 1 / 2 / 3 | 24.167 |  |  | Usage-driven: no matchup edge fired. |
| S.Rattler (NO) | QB | pass 231 / 276 / 317; rush 0 / 4 / 11 | 57.0 |  |  | Usage-driven: no matchup edge fired. |
| C.Olave (NO) | WR | rec yds 45 / 68 / 97; catches 3 / 5 / 6 | 83.667 |  |  | Usage-driven: no matchup edge fired. |
| T.Etienne (NO) | RB | rush 21 / 35 / 56; rec 0 / 9 / 20 | 54.714 |  |  | Usage-driven: no matchup edge fired. |
| D.Vele (NO) | WR | rec yds 15 / 33 / 55; catches 1 / 2 / 4 | 42.667 |  |  | Usage-driven: no matchup edge fired. |
| A.Estime (NO) | RB | rush 18 / 29 / 47; rec 0 / 0 / 0 | 44.8 |  |  | Usage-driven: no matchup edge fired. |
| J.Tyson (NO) | WR | rec yds 13 / 28 / 48; catches 1 / 2 / 4 | 38.4 |  |  | Usage-driven: no matchup edge fired. |
| A.Kamara (NO) | RB | rush 0 / 0 / 4; rec 6 / 15 / 29 | 14.455 |  |  | Usage-driven: no matchup edge fired. |
| J.Johnson (NO) | TE | rec yds 6 / 16 / 32; catches 1 / 2 / 3 | 29.091 |  |  | Usage-driven: no matchup edge fired. |
| C.Donaldson (NO) | RB | rush 1 / 7 / 14; rec 0 / 5 / 16 | 12.286 |  |  | Usage-driven: no matchup edge fired. |
| N.Fant (NO) | TE | rec yds 6 / 16 / 29; catches 1 / 2 / 3 | 14.4 |  |  | Usage-driven: no matchup edge fired. |

## TB @ BAL

**Weather:** NWS forecast; wind 9.0 mph, gust 18.4 mph, temperature low 55 F, precipitation chance 2%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: BAL -2.5, total 43.5. Wind: 9.0 mph (NWS forecast).
- TB: sim points 14 / 20 / 26 (market implied 20.5), plays 51 / 55 / 60, 3rd-down conv 34%, three-and-out rate 28%.
- BAL: sim points 14 / 21 / 27 (market implied 23.0), plays 51 / 56 / 60, 3rd-down conv 37%, three-and-out rate 25%.

### Trench, blitz and QB pressure battle

- TB offense (B.Mayfield): BAL is a balanced front (5+ rushers 32%, 4-man sack/hit 17%, 77.0% zone / 57.3% two-high (Sharp snapshot)); B.Mayfield (pocket, average, 2.826s to throw) stalls vs the blitz. Sim: faces 5+ on 32% of dropbacks, sack/hit 18%, sacks 2 / 3 / 4.
- BAL offense (QB): BAL vs TB: not enough charted dropbacks to describe the matchup. Sim: faces 5+ on 41% of dropbacks, sack/hit 15%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- TB target zones in sim: L_SHORT 18%, R_SHORT 18%, R_INT 10%, L_BLOS 10%. Short/behind-LOS share of throws under stress 60%.
- BAL target zones in sim: R_SHORT 19%, L_SHORT 17%, M_SHORT 11%, R_INT 9%. Short/behind-LOS share of throws under stress 63%.
  - Z.Flowers (BAL): TB creates stress (5+ rush or 4-man sack/hit) on 48% of dropbacks vs league 41%; Z.Flowers (WR) takes 21% of T.Huntley's checkdowns under stress. [NOT_PROVEN, n=11, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| D.Henry (BAL) | RB | rush 27 / 43 / 64; rec 0 / 4 / 13 | 73.0 |  |  | Usage-driven: no matchup edge fired. |
| Z.Flowers (BAL) | WR | rec yds 23 / 42 / 65; catches 2 / 4 / 5 | 81.364 |  | CHECKDOWN_VOLUME (unproven) | TB creates stress (5+ rush or 4-man sack/hit) on 48% of dropbacks vs league 41%; Z.Flowers (WR) takes 21% of T.Huntley's checkdowns under stress. |
| J.Lane (BAL) | WR | rec yds 12 / 30 / 53; catches 1 / 2 / 3 | 30.0 |  |  | Usage-driven: no matchup edge fired. |
| J.Hill (BAL) | RB | rush 8 / 17 / 30; rec 1 / 10 / 22 | 29.5 |  |  | Usage-driven: no matchup edge fired. |
| M.Andrews (BAL) | TE | rec yds 11 / 24 / 42; catches 1 / 2 / 3 | 29.417 |  |  | Usage-driven: no matchup edge fired. |
| R.Bateman (BAL) | WR | rec yds 6 / 22 / 41; catches 1 / 1 / 2 | 33.583 |  |  | Usage-driven: no matchup edge fired. |
| B.Mayfield (TB) | QB | pass 194 / 235 / 279; rush 0 / 0 / 3 | 185.111 |  |  | Usage-driven: no matchup edge fired. |
| B.Irving (TB) | RB | rush 47 / 69 / 97; rec 9 / 20 / 34 | 93.5 |  |  | Usage-driven: no matchup edge fired. |
| E.Egbuka (TB) | WR | rec yds 29 / 47 / 71; catches 3 / 4 / 5 | 42.7 |  |  | Usage-driven: no matchup edge fired. |
| C.Otton (TB) | TE | rec yds 16 / 31 / 52; catches 2 / 3 / 4 | 30.636 |  |  | Usage-driven: no matchup edge fired. |
| T.Hurst (TB) | WR | rec yds 10 / 27 / 51; catches 1 / 2 / 3 | 27.909 |  |  | Usage-driven: no matchup edge fired. |
| C.Godwin (TB) | WR | rec yds 15 / 27 / 48; catches 2 / 3 / 4 | 28.75 |  |  | Usage-driven: no matchup edge fired. |
| T.Johnson (TB) | WR | rec yds 0 / 15 / 32; catches 0 / 1 / 2 | 26.727 |  |  | Usage-driven: no matchup edge fired. |
| S.Tucker (TB) | RB | rush 4 / 10 / 19; rec 0 / 0 / 0 | 20.0 |  |  | Usage-driven: no matchup edge fired. |

## TEN @ DET

**Weather:** indoor; wind 0.0 mph, gust None mph, temperature low None F, precipitation chance None%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: DET -10.0, total 53.5. Wind: 0.0 mph (indoor).
- TEN: sim points 14 / 21 / 27 (market implied 21.8), plays 53 / 57 / 62, 3rd-down conv 36%, three-and-out rate 28%.
- DET: sim points 23 / 28 / 34 (market implied 31.8), plays 57 / 61 / 65, 3rd-down conv 42%, three-and-out rate 20%.

### Trench, blitz and QB pressure battle

- TEN offense (C.Ward): DET is a balanced front (5+ rushers 28%, 4-man sack/hit 15%, 73.0% zone / 48.6% two-high (Sharp snapshot)); C.Ward (pocket, average, 2.812s to throw) shreds the blitz. Sim: faces 5+ on 27% of dropbacks, sack/hit 16%, sacks 1 / 2 / 4.
- DET offense (J.Goff): TEN is a 4-man front (5+ rushers 25%, 4-man sack/hit 11%, 74.7% zone / 47.2% two-high (Sharp snapshot)); J.Goff (pocket, average, 2.847s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 25% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- TEN target zones in sim: L_SHORT 21%, R_SHORT 21%, R_BLOS 9%, R_INT 9%. Short/behind-LOS share of throws under stress 64%.
- DET target zones in sim: L_SHORT 18%, R_SHORT 17%, M_SHORT 13%, L_INT 10%. Short/behind-LOS share of throws under stress 61%.
  - J.Gibbs (DET): TEN leaks in L_SHORT (vuln x1.086), M_SHORT (vuln x1.085); J.Gibbs's observed target locations and the QB's throws both lean into those zones (overlap score 1.12, 1.00 = league-neutral). [NOT_PROVEN, n=68, held-out: too_small]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Goff (DET) | QB | pass 253 / 291 / 329; rush 0 / 0 / 1 | 273.917 |  |  | Usage-driven: no matchup edge fired. |
| J.Gibbs (DET) | RB | rush 62 / 88 / 115; rec 23 / 38 / 56 | 111.417 |  | BREAKOUT_SPOT (unproven) | TEN leaks in L_SHORT (vuln x1.086), M_SHORT (vuln x1.085); J.Gibbs's observed target locations and the QB's throws both lean into those zones (overlap score 1.12, 1.00 = league-neutral). DET is a -10.0 favourite; leading scripts add 4th-quarter clock-killing carries. |
| A.St. Brown (DET) | WR | rec yds 56 / 81 / 110; catches 5 / 6 / 8 | 83.25 |  |  | Usage-driven: no matchup edge fired. |
| J.Williams (DET) | WR | rec yds 26 / 47 / 73; catches 2 / 3 / 4 | 58.167 |  |  | Usage-driven: no matchup edge fired. |
| S.LaPorta (DET) | TE | rec yds 27 / 47 / 71; catches 3 / 4 / 5 | 45.333 |  |  | Usage-driven: no matchup edge fired. |
| S.Vaki (DET) | RB | rush 10 / 20 / 33; rec 0 / 4 / 14 | 19.25 |  |  | Usage-driven: no matchup edge fired. |
| I.TeSlaa (DET) | WR | rec yds 8 / 22 / 40; catches 1 / 2 / 3 | 23.909 |  |  | Usage-driven: no matchup edge fired. |
| C.Ward (TEN) | QB | pass 208 / 251 / 293; rush 0 / 0 / 1 | 208.333 |  |  | Usage-driven: no matchup edge fired. |
| T.Pollard (TEN) | RB | rush 50 / 73 / 99; rec 10 / 21 / 35 | 76.5 |  | SCRIPT_LIMITED (unproven) | TEN is a +10.0 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| C.Tate (TEN) | WR | rec yds 33 / 55 / 82; catches 3 / 4 / 6 | 79.9 |  |  | Usage-driven: no matchup edge fired. |
| E.Ayomanor (TEN) | WR | rec yds 11 / 25 / 46; catches 1 / 2 / 3 | 30.75 |  |  | Usage-driven: no matchup edge fired. |
| G.Helm (TEN) | TE | rec yds 10 / 23 / 39; catches 1 / 2 / 3 | 20.182 |  |  | Usage-driven: no matchup edge fired. |
| X.Restrepo (TEN) | WR | rec yds 7 / 17 / 31; catches 1 / 2 / 3 | 23.0 |  |  | Usage-driven: no matchup edge fired. |
| D.Bellinger (TEN) | TE | rec yds 5 / 13 / 25; catches 1 / 2 / 3 | 8.583 |  |  | Usage-driven: no matchup edge fired. |

## LAC @ LV

**Weather:** indoor; wind 0.0 mph, gust None mph, temperature low None F, precipitation chance None%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: LV -3.0, total 43.5. Wind: 0.0 mph (indoor).
- LAC: sim points 14 / 20 / 27 (market implied 20.2), plays 52 / 57 / 61, 3rd-down conv 33%, three-and-out rate 27%.
- LV: sim points 16 / 20 / 27 (market implied 23.2), plays 53 / 57 / 62, 3rd-down conv 34%, three-and-out rate 27%.

### Trench, blitz and QB pressure battle

- LAC offense (J.Herbert): LV is a balanced front (5+ rushers 29%, 4-man sack/hit 13%, 68.3% zone / 46.0% two-high (Sharp snapshot)); J.Herbert (pocket, average, 2.877s to throw) shreds the blitz. Sim: faces 5+ on 29% of dropbacks, sack/hit 20%, sacks 2 / 3 / 4.
- LV offense (F.Mendoza): LAC is a 4-man front (5+ rushers 25%, 4-man sack/hit 15%, 74.9% zone / 49.9% two-high (Sharp snapshot)); F.Mendoza (pocket, slow, 3.124s to throw) stalls vs the blitz. Sim: faces 5+ on 25% of dropbacks, sack/hit 21%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- LAC target zones in sim: R_SHORT 21%, L_SHORT 12%, R_INT 12%, L_INT 10%. Short/behind-LOS share of throws under stress 58%.
- LV target zones in sim: M_SHORT 16%, L_SHORT 16%, R_SHORT 13%, R_BLOS 11%. Short/behind-LOS share of throws under stress 60%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Herbert (LAC) | QB | pass 187 / 231 / 272; rush 0 / 0 / 2 | 185.455 |  |  | Usage-driven: no matchup edge fired. |
| O.Hampton (LAC) | RB | rush 44 / 63 / 89; rec 0 / 6 / 16 | 59.333 |  |  | Usage-driven: no matchup edge fired. |
| K.Vidal (LAC) | RB | rush 7 / 16 / 27; rec 1 / 10 / 21 | 24.111 |  |  | Usage-driven: no matchup edge fired. |
| L.McConkey (LAC) | WR | rec yds 13 / 28 / 47; catches 1 / 2 / 3 | 52.556 |  |  | Usage-driven: no matchup edge fired. |
| T.Harris (LAC) | WR | rec yds 11 / 25 / 47; catches 1 / 2 / 3 | 40.182 |  |  | Usage-driven: no matchup edge fired. |
| K.Lambert-Smith (LAC) | WR | rec yds 9 / 24 / 42; catches 1 / 2 / 3 | 35.333 |  |  | Usage-driven: no matchup edge fired. |
| K.Mitchell (LAC) | RB | rush 2 / 9 / 18; rec 0 / 10 / 23 | 16.818 |  |  | Usage-driven: no matchup edge fired. |
| Q.Johnston (LAC) | WR | rec yds 2 / 17 / 38; catches 1 / 1 / 2 | 28.727 |  |  | Usage-driven: no matchup edge fired. |
| D.Njoku (LAC) | TE | rec yds 5 / 17 / 32; catches 1 / 2 / 3 | 25.2 |  |  | Usage-driven: no matchup edge fired. |
| O.Gadsden (LAC) | TE | rec yds 5 / 15 / 30; catches 1 / 2 / 2 | 16.273 |  |  | Usage-driven: no matchup edge fired. |
| F.Mendoza (LV) | QB | pass 206 / 247 / 287; rush 0 / 0 / 8 | 158.0 |  |  | Usage-driven: no matchup edge fired. |
| A.Jeanty (LV) | RB | rush 22 / 36 / 54; rec 19 / 33 / 52 | 41.667 |  |  | Usage-driven: no matchup edge fired. |
| B.Bowers (LV) | TE | rec yds 23 / 42 / 68; catches 2 / 3 / 4 | 84.5 |  |  | Usage-driven: no matchup edge fired. |
| T.Tucker (LV) | WR | rec yds 16 / 34 / 55; catches 1 / 2 / 3 | 51.0 |  |  | Usage-driven: no matchup edge fired. |
| M.Washington (LV) | RB | rush 17 / 28 / 44; rec 0 / 0 / 7 | 29.917 |  |  | Usage-driven: no matchup edge fired. |
| M.Mayer (LV) | TE | rec yds 12 / 24 / 41; catches 1 / 2 / 4 | 40.083 |  |  | Usage-driven: no matchup edge fired. |
| J.Bech (LV) | WR | rec yds 9 / 23 / 40; catches 1 / 2 / 3 | 26.333 |  |  | Usage-driven: no matchup edge fired. |
| J.Nailor (LV) | WR | rec yds 7 / 21 / 40; catches 1 / 2 / 3 | 15.222 |  |  | Usage-driven: no matchup edge fired. |

## LA @ SF

**Weather:** NWS forecast; wind 7.0 mph, gust 11.5 mph, temperature low 57 F, precipitation chance 1%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: SF -5.5, total 46.5. Wind: 7.0 mph (NWS forecast).
- LA: sim points 14 / 20 / 27 (market implied 20.5), plays 52 / 57 / 62, 3rd-down conv 37%, three-and-out rate 24%.
- SF: sim points 20 / 26 / 31 (market implied 26.0), plays 53 / 58 / 63, 3rd-down conv 40%, three-and-out rate 21%.

### Trench, blitz and QB pressure battle

- LA offense (M.Stafford): SF is a balanced front (5+ rushers 30%, 4-man sack/hit 15%, 83.5% zone / 42.9% two-high (Sharp snapshot)); M.Stafford (pocket, average, 2.71s to throw) stalls vs the blitz. Sim: faces 5+ on 29% of dropbacks, sack/hit 16%, sacks 1 / 2 / 2.
- SF offense (B.Purdy): LA is a balanced front (5+ rushers 27%, 4-man sack/hit 11%, 70.8% zone / 59.7% two-high (Sharp snapshot)); B.Purdy (pocket, slow, 3.032s to throw) shreds the blitz. Sim: faces 5+ on 27% of dropbacks, sack/hit 11%, sacks 1 / 1 / 2.

### Spatial and route matchup edges

- LA target zones in sim: R_SHORT 21%, L_SHORT 17%, M_SHORT 12%, R_INT 12%. Short/behind-LOS share of throws under stress 61%.
- SF target zones in sim: L_SHORT 20%, R_SHORT 14%, L_INT 14%, M_SHORT 12%. Short/behind-LOS share of throws under stress 58%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| M.Stafford (LA) | QB | pass 204 / 246 / 286; rush 0 / 0 / 2 | 240.75 | pass 198.5 -> 210.4; rush 0.5 -> 0.4 |  | Usage-driven: no matchup edge fired. |
| B.Corum (LA) | RB | rush 25 / 38 / 57; rec 4 / 12 / 22 | 69.833 | rush 76.5 -> 70.7; rec 15.5 -> 14.8 |  | Usage-driven: no matchup edge fired. |
| K.Williams (LA) | RB | rush 11 / 21 / 33; rec 15 / 28 / 43 | 56.333 | rush 24.5 -> 24.0; rec 13.5 -> 16.4 |  | Usage-driven: no matchup edge fired. |
| T.Higbee (LA) | TE | rec yds 14 / 27 / 43; catches 2 / 3 / 4 | 31.909 | rec 27.5 -> 27.4 |  | Usage-driven: no matchup edge fired. |
| K.Mumpfield (LA) | WR | rec yds 6 / 22 / 40; catches 1 / 2 / 3 | 31.364 | rec 51.5 -> 45.6 |  | Usage-driven: no matchup edge fired. |
| R.Rivers (LA) | RB | rush 9 / 18 / 30; rec 0 / 0 / 0 | 50.0 |  |  | Usage-driven: no matchup edge fired. |
| C.Parkinson (LA) | TE | rec yds 8 / 18 / 31; catches 1 / 2 / 3 | 15.5 | rec 19.5 -> 19.2 |  | Usage-driven: no matchup edge fired. |
| B.Purdy (SF) | QB | pass 233 / 273 / 316; rush 0 / 0 / 2 | 266.545 | pass 260.5 -> 263.6; rush 14.5 -> 12.3 |  | Usage-driven: no matchup edge fired. |
| C.McCaffrey (SF) | RB | rush 29 / 44 / 64; rec 16 / 30 / 48 | 59.833 | rush 57.5 -> 55.5; rec 33.5 -> 32.8 |  | Usage-driven: no matchup edge fired. |
| M.Evans (SF) | WR | rec yds 24 / 46 / 71; catches 2 / 3 / 4 | 69.111 | rec 56.5 -> 54.4 |  | Usage-driven: no matchup edge fired. |
| G.Kittle (SF) | TE | rec yds 22 / 39 / 62; catches 2 / 3 / 4 | 58.667 | rec 49.5 -> 47.4 |  | Usage-driven: no matchup edge fired. |
| D.Samuel (SF) | WR | rec yds 12 / 26 / 43; catches 2 / 3 / 4 | 33.0 |  |  | Usage-driven: no matchup edge fired. |
| K.Black (SF) | RB | rush 11 / 20 / 33; rec 0 / 0 / 11 | 32.917 |  |  | Usage-driven: no matchup edge fired. |
| D.Robinson (SF) | WR | rec yds 7 / 19 / 36; catches 1 / 1 / 3 | 35.333 |  |  | Usage-driven: no matchup edge fired. |

## NYG @ SEA

**Weather:** NWS forecast; wind 5.0 mph, gust 9.2 mph, temperature low 47 F, precipitation chance 83%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: SEA -9.5, total 39.5. Wind: 5.0 mph (NWS forecast).
- NYG: sim points 14 / 20 / 27 (market implied 15.0), plays 52 / 57 / 62, 3rd-down conv 32%, three-and-out rate 29%.
- SEA: sim points 14 / 20 / 27 (market implied 24.5), plays 54 / 58 / 63, 3rd-down conv 34%, three-and-out rate 26%.

### Trench, blitz and QB pressure battle

- NYG offense (J.McCarthy): SEA is a 4-man front (5+ rushers 25%, 4-man sack/hit 18%, 85.8% zone / 57.9% two-high (Sharp snapshot)); J.McCarthy (pocket, average, 2.809s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 25% of dropbacks, sack/hit 19%, sacks 1 / 2 / 3.
- SEA offense (S.Darnold): NYG is a blitz-heavy front (5+ rushers 37%, 4-man sack/hit 12%, 71.0% zone / 49.9% two-high (Sharp snapshot)); S.Darnold (pocket, average, 2.95s to throw) shreds the blitz. Sim: faces 5+ on 36% of dropbacks, sack/hit 17%, sacks 2 / 3 / 4.

### Spatial and route matchup edges

- NYG target zones in sim: M_SHORT 15%, R_SHORT 15%, L_SHORT 11%, L_INT 10%. Short/behind-LOS share of throws under stress 52%.
- SEA target zones in sim: R_SHORT 19%, L_SHORT 17%, R_BLOS 11%, M_INT 10%. Short/behind-LOS share of throws under stress 63%.

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.McCarthy (NYG) | QB | pass 205 / 249 / 295; rush 0 / 0 / 5 | 199.25 |  |  | Usage-driven: no matchup edge fired. |
| M.Nabers (NYG) | WR | rec yds 34 / 58 / 86; catches 3 / 4 / 6 | 70.917 |  |  | Usage-driven: no matchup edge fired. |
| C.Skattebo (NYG) | RB | rush 21 / 35 / 50; rec 5 / 14 / 29 | 64.778 |  | SCRIPT_LIMITED (unproven) | NYG is a +9.5 underdog; trailing scripts cut early-down rushing; carries move to passes. |
| I.Likely (NYG) | TE | rec yds 30 / 49 / 72; catches 3 / 4 / 6 | 58.083 |  |  | Usage-driven: no matchup edge fired. |
| M.Fields (NYG) | WR | rec yds 17 / 37 / 63; catches 1 / 2 / 3 | 44.917 |  |  | Usage-driven: no matchup edge fired. |
| D.Mooney (NYG) | WR | rec yds 6 / 23 / 45; catches 1 / 2 / 3 | 23.25 |  |  | Usage-driven: no matchup edge fired. |
| D.Singletary (NYG) | RB | rush 3 / 9 / 17; rec 0 / 8 / 18 | 18.778 |  |  | Usage-driven: no matchup edge fired. |
| N.Harris (NYG) | RB | rush 8 / 15 / 24; rec 0 / 0 / 0 | 19.8 |  |  | Usage-driven: no matchup edge fired. |
| S.Darnold (SEA) | QB | pass 197 / 240 / 287; rush 0 / 0 / 5 | 202.889 |  | BLITZ_BEATER (unproven) | NYG sends 5+ on 36% of dropbacks (league 31%); S.Darnold is +0.08 EPA/dropback better vs 5+ than vs 4 (shrunk, n=101). |
| J.Smith-Njigba (SEA) | WR | rec yds 52 / 79 / 110; catches 4 / 6 / 7 | 114.75 |  |  | Usage-driven: no matchup edge fired. |
| Z.Charbonnet (SEA) | RB | rush 26 / 41 / 60; rec 4 / 14 / 29 | 72.6 |  | BREAKOUT_SPOT (unproven) | SEA is a -9.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| E.Wilson (SEA) | RB | rush 25 / 40 / 59; rec 0 / 7 / 18 | 61.25 |  | BREAKOUT_SPOT (unproven) | SEA is a -9.5 favourite; leading scripts add 4th-quarter clock-killing carries. |
| A.Barner (SEA) | TE | rec yds 15 / 28 / 45; catches 2 / 3 / 4 | 23.25 |  |  | Usage-driven: no matchup edge fired. |
| R.Shaheed (SEA) | WR | rec yds 8 / 22 / 43; catches 1 / 2 / 3 | 19.3 |  |  | Usage-driven: no matchup edge fired. |
| C.Kupp (SEA) | WR | rec yds 10 / 22 / 39; catches 1 / 2 / 3 | 26.833 |  |  | Usage-driven: no matchup edge fired. |
| T.Horton (SEA) | WR | rec yds 3 / 17 / 33; catches 1 / 1 / 2 | 19.167 |  |  | Usage-driven: no matchup edge fired. |

## BUF @ GB

**Weather:** NWS forecast; wind 3.0 mph, gust 10.4 mph, temperature low 27 F, precipitation chance 0%. Adjustment eligibility: none; point-in-time check: True. Other weather fields are context only.

### Game script and drive sustainability

- Market: GB +2.5, total 50.5. Wind: 3.0 mph (NWS forecast).
- BUF: sim points 17 / 21 / 28 (market implied 26.5), plays 55 / 59 / 64, 3rd-down conv 35%, three-and-out rate 25%.
- GB: sim points 16 / 21 / 28 (market implied 24.0), plays 54 / 58 / 63, 3rd-down conv 32%, three-and-out rate 29%.

### Trench, blitz and QB pressure battle

- BUF offense (J.Allen): GB is a blitz-heavy front (5+ rushers 37%, 4-man sack/hit 12%, 78.4% zone / 60.2% two-high (Sharp snapshot)); J.Allen (pocket, average, 2.889s to throw) stalls vs the blitz. Sim: faces 5+ on 37% of dropbacks, sack/hit 14%, sacks 1 / 2 / 3.
- GB offense (J.Love): BUF is a blitz-heavy front (5+ rushers 36%, 4-man sack/hit 18%, 73.6% zone / 48.9% two-high (Sharp snapshot)); J.Love (pocket, quick, 2.622s to throw) is about the same vs 4 or 5+. Sim: faces 5+ on 36% of dropbacks, sack/hit 20%, sacks 1 / 2 / 3.

### Spatial and route matchup edges

- BUF target zones in sim: R_SHORT 19%, L_SHORT 16%, M_SHORT 10%, R_BLOS 10%. Short/behind-LOS share of throws under stress 60%.
- GB target zones in sim: R_SHORT 18%, L_SHORT 14%, M_SHORT 12%, R_BLOS 10%. Short/behind-LOS share of throws under stress 57%.
  - T.Kraft (GB): BUF creates stress (5+ rush or 4-man sack/hit) on 47% of dropbacks vs league 41%; T.Kraft (TE) takes 28% of J.Love's checkdowns under stress. [NOT_PROVEN, n=33, held-out: fails]
  - K.Shakir (BUF): GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; K.Shakir (WR) takes 20% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=25, held-out: fails]
  - J.Cook (BUF): GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Cook (RB) takes 19% of J.Allen's checkdowns under stress. [NOT_PROVEN, n=11, held-out: fails]

### Player projections and takeaways

| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |
|---|---|---|---|---|---|---|
| J.Allen (BUF) | QB | pass 210 / 252 / 297; rush 0 / 0 / 2 | 235.417 |  | PRESSURE_LIMITED (unproven) | GB sends 5+ on 36% of dropbacks (league 31%); J.Allen drops -0.19 EPA/dropback vs 5+ (shrunk, n=136). |
| J.Cook (BUF) | RB | rush 61 / 86 / 115; rec 1 / 11 / 23 | 102.5 |  | CHECKDOWN_VOLUME (unproven) | GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; J.Cook (RB) takes 19% of J.Allen's checkdowns under stress. |
| D.Moore (BUF) | WR | rec yds 28 / 53 / 81; catches 2 / 3 / 5 | 51.6 |  |  | Usage-driven: no matchup edge fired. |
| K.Shakir (BUF) | WR | rec yds 23 / 40 / 62; catches 2 / 4 / 5 | 53.917 |  | CHECKDOWN_VOLUME (unproven) | GB creates stress (5+ rush or 4-man sack/hit) on 44% of dropbacks vs league 41%; K.Shakir (WR) takes 20% of J.Allen's checkdowns under stress. |
| D.Kincaid (BUF) | TE | rec yds 19 / 38 / 60; catches 2 / 3 / 4 | 49.182 |  |  | Usage-driven: no matchup edge fired. |
| K.Coleman (BUF) | WR | rec yds 11 / 27 / 52; catches 1 / 2 / 3 | 30.182 |  |  | Usage-driven: no matchup edge fired. |
| T.Johnson (BUF) | RB | rush 0 / 0 / 4; rec 6 / 16 / 30 | 1.9 |  |  | Usage-driven: no matchup edge fired. |
| J.Love (GB) | QB | pass 220 / 262 / 308; rush 0 / 0 / 1 | 281.667 |  |  | Usage-driven: no matchup edge fired. |
| M.Golden (GB) | WR | rec yds 31 / 56 / 86; catches 2 / 4 / 5 | 85.667 |  |  | Usage-driven: no matchup edge fired. |
| J.Jacobs (GB) | RB | rush 19 / 31 / 48; rec 7 / 18 / 33 | 37.25 |  |  | Usage-driven: no matchup edge fired. |
| C.Watson (GB) | WR | rec yds 24 / 45 / 72; catches 2 / 3 / 4 | 90.333 |  |  | Usage-driven: no matchup edge fired. |
| T.Kraft (GB) | TE | rec yds 13 / 27 / 46; catches 2 / 3 / 4 | 34.25 |  | CHECKDOWN_VOLUME (unproven) | BUF creates stress (5+ rush or 4-man sack/hit) on 47% of dropbacks vs league 41%; T.Kraft (TE) takes 28% of J.Love's checkdowns under stress. |
| K.Johnson (GB) | RB | rush 11 / 21 / 34; rec 0 / 0 / 0 | 26.556 |  |  | Usage-driven: no matchup edge fired. |
| S.Williams (GB) | WR | rec yds 0 / 7 / 25; catches 0 / 1 / 2 | 22.571 |  |  | Usage-driven: no matchup edge fired. |
| M.Lloyd (GB) | RB | rush 1 / 6 / 14; rec 0 / 6 / 14 | 17.2 |  |  | Usage-driven: no matchup edge fired. |
| C.Brooks (GB) | RB | rush 0 / 4 / 9; rec 0 / 2 / 14 | 11.714 |  |  | Usage-driven: no matchup edge fired. |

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
