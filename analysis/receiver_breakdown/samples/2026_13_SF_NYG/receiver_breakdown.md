# Receiver / TE breakdown: 2026_13_SF_NYG

**RESEARCH ONLY - NOT A PICK.** projection_ready = false. Cutoff 2026-12-06 (only games before it; prior weeks through 12). Generated 2026-12-05 06:50 PM ET.

> RESEARCH ONLY - NOT A PICK. Weeks 6-12 walk-forward (817 FanDuel lines): FanDuel's line beat these projections (MAE 21.62 vs ~23.4); the 60% ranges held only ~46% of actuals (1.5x widened ~62%); higher-alt line+10 calls hit ~38-39% vs a 35.1% base rate, CI includes the base rate. Not proven. The call column must not feed slips or projection numbers.

- FanDuel lines: pregame/direct_lines/2026_13_SF_NYG.json retrieved_utc 2026-12-05T22:13:37+00:00
- Coverage shell (team tendency): data/coverage/sharp_coverage_2026.csv (page 'Updated December 1', pulled 2026-12-02T11:01:53+00:00); source date 2026-12-01 < cutoff 2026-12-06
- Game-level man coverage faced: data_packages/sharp_advanced_2026_w1_10/team_games.jsonl (prior games through week 10)
- Tier definition: Volume index = mean of (target share / ref, rec yds per game / ref, offense snap share / ref) over the last <=6 prior 2026 games, each capped at 1.5x; refs WR 20% / 60 yds / 85%, TE 15% / 40 yds / 70%. A >= 1.00, B 0.60-1.00, C < 0.60.
- Defense rank basis: Raw 2026 yards allowed per game to the position (WR or TE), prior games only, shrunk 4 pseudo-games toward the league mean; rank 1 = allows the most. NOT opponent-adjusted (opponent-adjusted values exist only on unmerged PR #144).
- Pressure: PROXY. QB card: pressure = QB hit or sack (nflverse pbp; no 2026 play-level was_pressure). Defense: PFR charted pressures / pbp dropbacks (def_pressure_rate) and hit-or-sack rate (def_pressure_proxy_rate).
- Game context: spread -6.5 (home favored by; nflverse schedule spread_line (home favored by, + = home favorite)), weather flags [], stale none
- Distribution: no sim draws passed; p10/p90 and P(over) are a labelled range approximation

## SF receivers vs NYG defense

**QB:** M.Jones (dropback leader in SF's last prior game (week 12); verify inactives). EPA/db clean -0.064 vs pressured 0.401 (drop rank unknown of 39, 1 = most resilient); pressured cmp 75%, YPA 6.25 on 4 att; blitzed EPA/db 0.808 vs not -0.190. Pressure = QB hit or sack (proxy). Season dropback leader differs: B.Purdy (304 db, EPA/db clean 0.382 vs pressured -0.224).

**NYG defense:** pressure 22% (#27) (PFR), blitz 38% (#4) (FTN), man 24.0% / zone 71.0%, one-high 47.2% / two-high 49.9% (Sharp snapshot). Ranks: 1 = highest.

**Primary coverage defenders** (PFR targets-in-coverage leaders (prior games) + snap share in last prior game; not a verified assignment): Deonte Banks CB 55 tgt, 4.0 yds/tgt, last snaps 100%, Questionable; Andru Phillips CB 45 tgt, 6.5 yds/tgt, last snaps n/a; Arvell Reese LB 42 tgt, 5.0 yds/tgt, last snaps 100%; Greg Newsome II CB 39 tgt, 6.5 yds/tgt, last snaps n/a

**NYG defensive starters, last game 2026_12_NYG_IND** (gamebook lineups): A.Carter OLB, K.Thibodeaux OLB, M.McFadden LB, A.Reese LB, N.Jones CB, D.Banks CB, P.Adebo CB, J.Holland S, A.Washington S

**Scheme (SF):** play-action 22%, shotgun 49%, pass rate 55%.

| Player | Pos | Tier (idx) | Def rank vs pos | Plain med | Tiered med | 60% range | 1.5x range | p10/p50/p90 | FD line (price) | Gap | P>line / +10 / +20 | Call (research) | aDOT | Deep% | Top zones vs D | Flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| George Kittle | TE | A (1.41) | #22 Mid (46.2/g) | 69.0 | 66.6 | 32.8–77.2 | 15.9–82.5 | 15.9/66.6/117.3 | 51.5 (-113) | 15.1 | 65% / 55% / 45% | higher_alt | 8.2 | 7% | L1 19% of tgts, NYG allows 4.9 YPA vs lg 6.0; M1 19% of tgts, NYG allows 6.2 YPA vs lg 6.6 | sample_qb_mismatch:11%_of_targets_from_M.Jones, qb_injury:Questionable |
| Mike Evans | WR | A (1.06) | #24 Mid (134.5/g) | 65.0 | 61.9 | 40.9–98.0 | 30.5–116.1 | 0.0/61.9/127.1 | 59.5 (-113) | 2.4 | 52% / 44% / 36% | agree | 14.4 | 22% | L2 22% of tgts, NYG allows 8.5 YPA vs lg 9.0; M2 19% of tgts, NYG allows 13.9 YPA vs lg 11.2 | injury:Questionable, sample_qb_mismatch:15%_of_targets_from_M.Jones, qb_injury:Questionable |
| Jordan Watkins | WR | B (0.68) | #24 Mid (134.5/g) | 52.5 | 51.2 | 21.5–58.5 | 6.6–62.2 | 8.9/51.2/93.5 | 20.5 (-113) | 30.7 | 82% / 74% / 63% | higher_alt | 16.5 | 29% | L2 29% of tgts, NYG allows 8.5 YPA vs lg 9.0; M3 18% of tgts, NYG allows 12.3 YPA vs lg 15.0 | sample_qb_mismatch:0%_of_targets_from_M.Jones, qb_injury:Questionable |
| Keenan Allen | WR | B (0.73) | #24 Mid (134.5/g) | 38.0 | 37.1 | 25.4–61.5 | 19.5–73.7 | 0.0/37.1/78.4 | 32.5 (-113) | 4.6 | 56% / 43% / 32% | agree | 8.3 | 7% | L1 33% of tgts, NYG allows 4.9 YPA vs lg 6.0; R1 19% of tgts, NYG allows 5.5 YPA vs lg 6.0 | sample_qb_mismatch:4%_of_targets_from_M.Jones, qb_injury:Questionable |
| Deebo Samuel Sr. | WR | B (0.71) | #24 Mid (134.5/g) | 31.0 | 30.2 | 22.4–65.6 | 18.5–83.2 | 0.0/30.2/79.5 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 1.6 | 0% | R0 26% of tgts, NYG allows 3.7 YPA vs lg 4.6; L1 20% of tgts, NYG allows 4.9 YPA vs lg 6.0 | injury:Out, sample_qb_mismatch:26%_of_targets_from_M.Jones, qb_injury:Questionable, no_fd_yards_line |
| Luke Farrell | TE | C (0.33) | #22 Mid (46.2/g) | 0.0 | 0.0 | 0.0–8.4 | 0.0–12.6 | 0.0/0.0/9.6 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 7.6 | 11% | L1 56% of tgts, NYG allows 4.9 YPA vs lg 6.0; R1 22% of tgts, NYG allows 5.5 YPA vs lg 6.0 | sample_qb_mismatch:22%_of_targets_from_M.Jones, qb_injury:Questionable, no_fd_yards_line |

Strengths / weaknesses vs defense types (2026 prior games, descriptive only, small n) and 2023-25 route / coverage history:
- **George Kittle**: + vs_weak_yds_def 70 ypg (n=2); vs_one_high_lean_def 72 ypg (n=4) | − vs_strong_yds_def 40 ypg (n=5); vs_pressure_light 47 ypg (n=2) (all 2026 games 58.7 ypg, n=11).
  2023-25 (2023,2024,2025, 253 tgts): routes QUICK OUT 22%; IN/DIG 16%; POST 10%; CORNER 9%; HITCH/CURL 8%; SHALLOW CROSS/DRAG 8%; YPT vs man 10.58 (n=105) / zone 10.99 (n=147); one-high 10.82 (n=154) / two-high 10.60 (n=91); coverage fit vs NYG -0.02 yds/tgt.
- **Mike Evans**: + vs_pressure_heavy 84 ypg (n=4); vs_blitz_heavy 93 ypg (n=3) | − vs_pressure_light 42 ypg (n=2) (all 2026 games 71.0 ypg, n=8).
  2023-25 (2023,2024,2025, 309 tgts): routes DEEP OUT 15%; GO 14%; SLANT 14%; HITCH/CURL 14%; CORNER 11%; POST 11%; YPT vs man 7.65 (n=148) / zone 9.01 (n=160); one-high 8.82 (n=200) / two-high 7.01 (n=97); coverage fit vs NYG -0.08 yds/tgt.
- **Jordan Watkins**: + vs_weak_yds_def 64 ypg (n=3); vs_one_high_lean_def 64 ypg (n=3); vs_man_lean_def 64 ypg (n=3); in_high_man_games 68 ypg (n=2) | − vs_blitz_heavy 20 ypg (n=2); vs_two_high_lean_def 34 ypg (n=3); vs_zone_lean_def 34 ypg (n=3); in_low_man_games 41 ypg (n=2) (all 2026 games 48.7 ypg, n=6).
  2023-25 (2025, 3 tgts): routes DEEP OUT 33%; QUICK OUT 33%; POST 33%; YPT vs man unknown (n=0) / zone 8.67 (n=3); one-high unknown (n=0) / two-high 8.67 (n=3); coverage fit vs NYG unknown yds/tgt.
- **Keenan Allen**: + vs_weak_yds_def 55 ypg (n=6); vs_blitz_light 49 ypg (n=5); vs_one_high_lean_def 58 ypg (n=4) | − vs_strong_yds_def 22 ypg (n=4); vs_pressure_light 25 ypg (n=2); vs_blitz_heavy 34 ypg (n=2); vs_two_high_lean_def 33 ypg (n=7); in_high_man_games 33 ypg (n=2) (all 2026 games 42.1 ypg, n=11).
  2023-25 (2023,2024,2025, 395 tgts): routes HITCH/CURL 25%; QUICK OUT 18%; IN/DIG 11%; SLANT 10%; GO 9%; DEEP OUT 8%; YPT vs man 5.58 (n=183) / zone 8.26 (n=211); one-high 6.80 (n=239) / two-high 6.96 (n=134); coverage fit vs NYG -0.14 yds/tgt.
- **Deebo Samuel Sr.**: + vs_pressure_light 64 ypg (n=2) | − vs_blitz_heavy 23 ypg (n=2); vs_one_high_lean_def 28 ypg (n=2); vs_man_lean_def 35 ypg (n=3) (all 2026 games 43.0 ypg, n=8).
  2023-25 (2023,2024,2025, 270 tgts): routes SCREEN 21%; IN/DIG 18%; SLANT 12%; HITCH/CURL 11%; QUICK OUT 8%; SHALLOW CROSS/DRAG 7%; YPT vs man 8.51 (n=110) / zone 8.46 (n=160); one-high 8.72 (n=151) / two-high 8.86 (n=102); coverage fit vs NYG 0.00 yds/tgt.
- **Luke Farrell**: + vs_strong_yds_def 8 ypg (n=4); vs_pressure_light 10 ypg (n=2); vs_man_lean_def 8 ypg (n=4) | − vs_weak_yds_def 0 ypg (n=2); vs_blitz_heavy 2 ypg (n=3); vs_zone_lean_def 2 ypg (n=6); in_low_man_games 3 ypg (n=6) (all 2026 games 4.5 ypg, n=10).
  2023-25 (2023,2024,2025, 46 tgts): routes QUICK OUT 54%; SHALLOW CROSS/DRAG 13%; HITCH/CURL 11%; SCREEN 4%; POST 4%; GO 4%; YPT vs man 2.33 (n=12) / zone 8.21 (n=34); one-high 6.81 (n=21) / two-high 6.54 (n=24); coverage fit vs NYG -0.32 yds/tgt.

## NYG receivers vs SF defense

**QB:** J.McCarthy (dropback leader in NYG's last prior game (week 12); verify inactives). EPA/db clean 0.226 vs pressured -0.757 (drop rank 28 of 39, 1 = most resilient); pressured cmp 31%, YPA 5.00 on 16 att; blitzed EPA/db 0.055 vs not 0.058. Pressure = QB hit or sack (proxy). Season dropback leader differs: J.Winston (185 db, EPA/db clean 0.019 vs pressured -0.465).

**SF defense:** pressure 27% (#8) (PFR), blitz 30% (#16) (FTN), man 10.8% / zone 83.5%, one-high 53.2% / two-high 42.9% (Sharp snapshot). Ranks: 1 = highest.

**Primary coverage defenders** (PFR targets-in-coverage leaders (prior games) + snap share in last prior game; not a verified assignment): Deommodore Lenoir DB 63 tgt, 7.0 yds/tgt, last snaps 100%; Renardo Green CB 58 tgt, 7.0 yds/tgt, last snaps 72%; Fred Warner LB 42 tgt, 6.5 yds/tgt, last snaps 100%; Dre Greenlaw LB 39 tgt, 4.3 yds/tgt, last snaps 82%

**SF defensive starters, last game 2026_12_SEA_SF** (gamebook lineups): D.Greenlaw LB, J.Dugger LB, F.Warner LB, D.Lenoir DB, R.Green CB, J.Brown S, M.Mustapha S

**Scheme (NYG):** play-action 21%, shotgun 63%, pass rate 58%.

| Player | Pos | Tier (idx) | Def rank vs pos | Plain med | Tiered med | 60% range | 1.5x range | p10/p50/p90 | FD line (price) | Gap | P>line / +10 / +20 | Call (research) | aDOT | Deep% | Top zones vs D | Flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Malik Nabers | WR | A (1.26) | #15 Mid (148.8/g) | 69.0 | 70.3 | 43.8–114.2 | 30.6–136.1 | 0.0/70.3/150.6 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 11.3 | 21% | R1 21% of tgts, SF allows 5.7 YPA vs lg 6.0; L1 15% of tgts, SF allows 7.1 YPA vs lg 6.0 | injury:Questionable, sample_qb_mismatch:44%_of_targets_from_J.McCarthy, no_fd_yards_line, underdog:+6.5 |
| Isaiah Likely | TE | A (1.30) | #17 Mid (51.5/g) | 53.0 | 52.8 | 29.9–93.7 | 18.4–114.1 | 0.0/52.8/125.7 | 50.5 (-113) | 2.3 | 52% / 45% / 38% | agree | 7.3 | 7% | M1 26% of tgts, SF allows 4.9 YPA vs lg 6.6; R1 16% of tgts, SF allows 5.7 YPA vs lg 6.0 | sample_qb_mismatch:31%_of_targets_from_J.McCarthy, underdog:+6.5 |
| Malachi Fields | WR | A (1.00) | #15 Mid (148.8/g) | 30.0 | 30.6 | 20.4–63.2 | 15.3–79.5 | 0.0/30.6/79.5 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 15.2 | 27% | L2 17% of tgts, SF allows 7.8 YPA vs lg 9.0; L3 13% of tgts, SF allows 9.9 YPA vs lg 11.6 | no_2023_25_route_coverage_history, sample_qb_mismatch:58%_of_targets_from_J.McCarthy, no_fd_yards_line, underdog:+6.5 |
| Theo Johnson | TE | C (0.41) | #17 Mid (51.5/g) | 10.0 | 10.0 | 8.0–15.0 | 7.0–17.5 | 2.0/10.0/18.0 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 10.2 | 8% | R1 23% of tgts, SF allows 5.7 YPA vs lg 6.0; L2 23% of tgts, SF allows 7.8 YPA vs lg 9.0 | sample_qb_mismatch:31%_of_targets_from_J.McCarthy, no_fd_yards_line, underdog:+6.5 |
| Darnell Mooney | WR | C (0.45) | #15 Mid (148.8/g) | 8.0 | 8.0 | 0.0–27.1 | 0.0–36.7 | 0.0/8.0/35.9 | 18.5 (-113) | -10.5 | 32% / 17% / 8% | lower_alt | 15.3 | 30% | L2 22% of tgts, SF allows 7.8 YPA vs lg 9.0; L1 14% of tgts, SF allows 7.1 YPA vs lg 6.0 | sample_qb_mismatch:46%_of_targets_from_J.McCarthy, underdog:+6.5 |
| Thomas Fidone II | TE | C (0.32) | #17 Mid (51.5/g) | 8.0 | 8.0 | 2.8–19.4 | 0.2–25.2 | 0.0/8.0/27.0 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 10.0 | 0% | L2 33% of tgts, SF allows 7.8 YPA vs lg 9.0; L1 33% of tgts, SF allows 7.1 YPA vs lg 6.0 | no_2023_25_route_coverage_history, range_blended_small_n, no_fd_yards_line, underdog:+6.5 |
| Xavier Gipson | WR | C (0.04) | #15 Mid (148.8/g) | 3.0 | 3.0 | 0.0–8.3 | 0.0–11.0 | 0.0/3.0/11.4 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 6.0 | 0% | R1 100% of tgts, SF allows 5.7 YPA vs lg 6.0 | range_blended_small_n, no_fd_yards_line, underdog:+6.5 |
| Jalin Hyatt | WR | C (0.09) | #15 Mid (148.8/g) | 0.0 | 0.0 | 0.0–3.8 | 0.0–5.7 | 0.0/0.0/4.3 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 28.7 | 67% | M3 33% of tgts, SF allows 3.0 YPA vs lg 15.0; M1 33% of tgts, SF allows 4.9 YPA vs lg 6.6 | range_blended_small_n, no_fd_yards_line, underdog:+6.5 |
| Chris Manhertz | TE | C (0.18) | #17 Mid (51.5/g) | 0.0 | 0.0 | 0.0–5.6 | 0.0–8.3 | 0.0/0.0/6.3 | unknown (unknown) | unknown | unknown / unknown / unknown | n/a | 11.0 | 0% | M2 100% of tgts, SF allows 12.8 YPA vs lg 11.2 | sample_qb_mismatch:50%_of_targets_from_J.McCarthy, range_blended_small_n, no_fd_yards_line, underdog:+6.5 |

Strengths / weaknesses vs defense types (2026 prior games, descriptive only, small n) and 2023-25 route / coverage history:
- **Malik Nabers**: + vs_pressure_heavy 90 ypg (n=2); vs_blitz_heavy 110 ypg (n=3); vs_zone_lean_def 96 ypg (n=6) | − vs_weak_yds_def 61 ypg (n=5); vs_pressure_light 58 ypg (n=4); vs_man_lean_def 49 ypg (n=5); in_high_man_games 56 ypg (n=5) (all 2026 games 74.9 ypg, n=11).
  2023-25 (2024,2025, 207 tgts): routes HITCH/CURL 24%; GO 20%; QUICK OUT 12%; SCREEN 9%; DEEP OUT 8%; IN/DIG 7%; YPT vs man 6.37 (n=103) / zone 7.88 (n=104); one-high 6.69 (n=134) / two-high 7.84 (n=68); coverage fit vs SF 0.05 yds/tgt.
- **Isaiah Likely**: + vs_weak_yds_def 107 ypg (n=3); vs_blitz_heavy 107 ypg (n=3); vs_two_high_lean_def 71 ypg (n=5); vs_zone_lean_def 68 ypg (n=6); in_high_man_games 77 ypg (n=5) | − vs_strong_yds_def 40 ypg (n=6); vs_pressure_heavy 45 ypg (n=2); vs_pressure_light 46 ypg (n=4); vs_blitz_light 37 ypg (n=5); vs_one_high_lean_def 48 ypg (n=6); vs_man_lean_def 46 ypg (n=5); in_low_man_games 40 ypg (n=2) (all 2026 games 58.2 ypg, n=11).
  2023-25 (2023,2024,2025, 134 tgts): routes QUICK OUT 25%; HITCH/CURL 20%; SHALLOW CROSS/DRAG 9%; IN/DIG 9%; CORNER 7%; SCREEN 7%; YPT vs man 9.91 (n=53) / zone 8.27 (n=81); one-high 8.19 (n=88) / two-high 9.86 (n=42); coverage fit vs SF -0.22 yds/tgt.
- **Malachi Fields**: + vs_pressure_heavy 54 ypg (n=2); vs_pressure_light 66 ypg (n=4); vs_blitz_light 61 ypg (n=5); vs_one_high_lean_def 54 ypg (n=6) | − vs_weak_yds_def 38 ypg (n=5); vs_strong_yds_def 24 ypg (n=2); vs_blitz_heavy 34 ypg (n=3); vs_two_high_lean_def 38 ypg (n=5); in_high_man_games 35 ypg (n=5); in_low_man_games 36 ypg (n=2) (all 2026 games 46.8 ypg, n=11).
  2023-25 route / coverage history: none (no charted targets).
- **Theo Johnson**: + vs_weak_yds_def 22 ypg (n=2); vs_blitz_heavy 22 ypg (n=2); vs_zone_lean_def 18 ypg (n=3) | − vs_strong_yds_def 8 ypg (n=3); vs_pressure_light 6 ypg (n=2); vs_man_lean_def 8 ypg (n=3) (all 2026 games 13.0 ypg, n=6).
  2023-25 (2024,2025, 117 tgts): routes QUICK OUT 26%; HITCH/CURL 12%; IN/DIG 11%; SCREEN 9%; SHALLOW CROSS/DRAG 9%; GO 9%; YPT vs man 7.77 (n=43) / zone 7.09 (n=74); one-high 7.60 (n=70) / two-high 7.32 (n=44); coverage fit vs SF -0.04 yds/tgt.
- **Darnell Mooney**: + vs_weak_yds_def 21 ypg (n=5); vs_strong_yds_def 24 ypg (n=2); vs_pressure_light 25 ypg (n=4); vs_blitz_light 21 ypg (n=5); vs_man_lean_def 25 ypg (n=5); in_high_man_games 30 ypg (n=5) | − vs_blitz_heavy 7 ypg (n=3); vs_zone_lean_def 8 ypg (n=6); in_low_man_games 10 ypg (n=2) (all 2026 games 15.7 ypg, n=11).
  2023-25 (2023,2024,2025, 239 tgts): routes DEEP OUT 17%; QUICK OUT 16%; HITCH/CURL 16%; IN/DIG 10%; GO 8%; SCREEN 7%; YPT vs man 7.09 (n=104) / zone 8.24 (n=135); one-high 7.83 (n=139) / two-high 7.56 (n=87); coverage fit vs SF 0.10 yds/tgt.
- **Thomas Fidone II**: + vs_blitz_light 18 ypg (n=2); vs_zone_lean_def 14 ypg (n=2) | − none flagged (all 2026 games 12.3 ypg, n=3).
  2023-25 route / coverage history: none (no charted targets).
- **Xavier Gipson**: + none flagged | − none flagged (all 2026 games 3.0 ypg, n=2).
  2023-25 (2023,2024,2025, 51 tgts): routes QUICK OUT 20%; GO 18%; SCREEN 16%; SLANT 10%; HITCH/CURL 8%; SWING 6%; YPT vs man 6.37 (n=30) / zone 3.95 (n=21); one-high 5.17 (n=30) / two-high 7.50 (n=16); coverage fit vs SF -0.32 yds/tgt.
- **Jalin Hyatt**: + vs_weak_yds_def 2 ypg (n=2) | − vs_pressure_light 0 ypg (n=2); vs_blitz_light 0 ypg (n=2); vs_one_high_lean_def 0 ypg (n=2) (all 2026 games 1.3 ypg, n=3).
  2023-25 (2023,2024,2025, 73 tgts): routes GO 32%; HITCH/CURL 23%; POST 12%; SLANT 8%; QUICK OUT 8%; SHALLOW CROSS/DRAG 7%; YPT vs man 6.73 (n=26) / zone 6.28 (n=47); one-high 6.80 (n=40) / two-high 6.63 (n=27); coverage fit vs SF -0.03 yds/tgt.
- **Chris Manhertz**: + vs_two_high_lean_def 5 ypg (n=3) | − vs_weak_yds_def 0 ypg (n=2); vs_blitz_heavy 0 ypg (n=2); vs_zone_lean_def 0 ypg (n=3) (all 2026 games 3.5 ypg, n=4).
  2023-25 (2023,2024,2025, 10 tgts): routes QUICK OUT 50%; CORNER 20%; IN/DIG 10%; SHALLOW CROSS/DRAG 10%; SLANT 10%; YPT vs man 5.00 (n=5) / zone 5.60 (n=5); one-high 4.00 (n=7) / two-high 8.33 (n=3); coverage fit vs SF -0.20 yds/tgt.

## Columns that are null on purpose

- `route_tree_2026`: No 2026 play-level route data (nflverse participation_2026 not published; engines/sim_v7/ngs_route_matchups.py: licensed NGS route stream not in repo). Player route tree comes from 2023-25 FTN participation (hist_* columns, targeted routes only) and the 2026 target-location zones (zone_* columns).
- `alignment_slot_rate`: No alignment data in the repo or free data for any season used here (participation has no receiver alignment; Sharp slot/outside file is only on unmerged PR #143). Not derivable without leakage.
- `coverage_play_level_2026`: Per-play 2026 man/zone and shell are not public. Defense side uses 2026 Sharp team tendencies (snapshot dated before cutoff) and Sharp per-team-game man faced (Weeks 1-10 package); receiver side uses 2023-25 splits.
