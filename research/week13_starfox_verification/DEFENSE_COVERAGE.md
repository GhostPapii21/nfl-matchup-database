# Week 13 source coverage audit (through 2026-11-30)

Research only. A play-by-play target location is not a route, receiver alignment, or individual defender assignment.

| Domain | Verified | Boundary |
|---|---|---|
| Defense and QB passing zones | 32/32 defenses in seven windows; pinned manifest contains 82,764 defense-zone and 173,274 QB-zone rows. 91 current-season QB profiles and 474 target profiles span 32 teams. Current targeted-zone availability 99.991%. | Observed target location only; receiver alignment unavailable on 474/474 current target profiles. |
| Explosives and positional allowances | 31,236 unique plays in 179 games; all 32 defenses and 96/96 defense × WR/TE/RB targeted and completion groups. 986 runs of 10+ yards, 209 of 20+, and 1,058 receptions of 20+ yards. For RB-only non-kneel runs: 8,028 eligible, 744 of 10+ and 156 of 20+. | Team/position totals are not assignment evidence. |
| Pressure, blitz, sack and coverage | 32/32 teams have blitz, four-man, sack and pressure proxy rates; current blitz charting 94.225%. Sharp team aggregates cover 32/32 for man/zone and MOFC/MOFO. | No measured pressure, pressure origin/blocker assignment, play-level shell/man assignment, or current targeted-route charting. Do not substitute proxies. |
| Red zone | All 32 offenses and defenses, 3,453 red-zone scrimmage plays, 675 qualifying offensive TDs (376 pass, 299 rush). | No claim of production calibration. |
| Ceilings and overlooked players | Research ceiling rule on available board feeds; previous case review missed Coker and Hubbard. | All-player and all-32 detection are not validated. |

Sources: [exact profile coverage manifest](https://github.com/GhostPapii21/nfl-matchup-database/blob/a38fc3e304a289ca19f41545f23a3910f540930b/research/sim_v7_ext_2026-12-02/profiles/coverage_manifest.json), [pinned PBP provenance](https://github.com/GhostPapii21/nfl-matchup-database/blob/bddb124fdc6528857926a689e1d40daf977b2d27/data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.provenance.json), [Sharp team aggregates](https://github.com/GhostPapii21/nfl-matchup-database/blob/a38fc3e304a289ca19f41545f23a3910f540930b/data/coverage/sharp_coverage_2026.csv), [nflverse release schedule](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html). [PR #200](https://github.com/GhostPapii21/nfl-matchup-database/pull/200) reports 32-team heatmaps across L5/L10/season. Artifacts are not committed; opponent-adjusted 2025 parquet provenance is unverified. No licensed source was pulled or redistributed.
