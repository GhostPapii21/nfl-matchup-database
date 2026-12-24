# Next Gen Stats data (previously held back per data/historical/MANIFEST.md "NGS weekly caches ... held back (rights)")

refs NFL-49, NFL-56. Pushed 2026-11-26 on repo-owner (Rico) authorization, 4:54 AM ET; owner states publishing permission was obtained.

- `nflverse_ngs_raw/ngs_{passing,receiving,rushing}.csv.gz`: nflverse-data release `nextgen_stats` (2016-2026, REG/POST, weekly + week 0 season rows). Covers 2026 Weeks 1-15. Release dated 2026-12-23 07:01Z, pulled 2026-12-24 04:42Z. Hashes, counts and checks are in `nflverse_ngs_raw/PROVENANCE.json`; the same release as dated parquet is in `data/historical/nflverse/charting/`. This replaces the 2026-11-07 pull, which had only the first few Week 9 rows.
- `charts/ngs_chart_index_2026.csv`: every route and carry chart listed on nextgenstats.nfl.com for 2026 Weeks 1-15 (450 route, 445 carry), with player, team, yards and the public image address. The images are the NFL's and are not stored here.
- `COVERAGE_2026.csv`: how many rows and charts each team has each week. A 0 beside `played` means nothing was published for that team-week.
- To refresh: `python -m tools.refresh_ngs stats`, then `charts`, `coverage`, `verify` (see the file's header).
- `NGS_WEEKLY_W1_8.csv.gz`: 2026 Weeks 1-8 weekly NGS rows for 162/187 selected players (passing 26, receiving 95, rushing 41), built 2026-11-07 07:27 ET from the files above. Absence != zero (NGS only publishes qualifying players). Box source: `research/nfl_week9_usage_2026-11-07/v2/NGS_WEEKLY_W1_8.csv`.
- `ngs_public_ui/`: nextgenstats.nfl.com public UI evidence (screenshots, cutoff/receiving check, evidence CSV) from `research/week9_defensive_matchups_2026-11-07/ngs_public/` (2026-11-07), plus route-chart notes viewed 2026-11-05 ~7:35-7:40 ET (`ngs_routes_notes_2026-11-05.txt`).

## Gaps
- No routes run, route participation, slot/outside or RB alignment fields; route charts show receiver paths only, no defenders.
- NGS receiving lists WR and TE only, in every season since 2016. Running backs have no NGS receiving rows (separation, cushion, YAC over expected); they appear in rushing.
- A player appears only with at least 5 targets, 10 carries or 15 pass attempts in the game (one 2026 receiver is listed with 5 targets where play-by-play has 4).
- NGS draws charts for selected players only: 21 of 448 team-games have no route chart and 11 have no carry chart.
- Between the older pulls and this one the publisher changed the Rams from `LAR` to `LA`, renumbered the Super Bowl week one lower (2025: 23 to 22), and revised some 2026 Week 1-6 tracking values.
- Week 0 rows run through Week 15. Do not use them when replaying an earlier week.
- Excluded: `ngs_2026_{passing,receiving,rushing}.parquet` (9-byte files; the per-season asset returned HTTP 404 at pull time).
