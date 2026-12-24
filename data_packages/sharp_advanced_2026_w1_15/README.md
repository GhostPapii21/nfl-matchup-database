# Sharp Advanced Box Scores: 2026 Weeks 1–15

Parallel refresh of `data_packages/sharp_advanced_2026_w1_10/` through Week 15. The W1-10 package is left unchanged because `data_ingest/validate_sharp_advanced_boxscores.py`, the importer and `.github/workflows/publish-sharp-advanced-snapshot.yml` are pinned to Weeks 1–10 and 150 games. Nothing imports this folder automatically.

## Coverage

- 224 completed games (Weeks 1–15, including `2026_15_NE_KC`)
- 448 team-game records
- 1,822 team-quarter records, including overtime periods
- 43 metric definitions (same catalog as the W1-10 package)

## Source

- Page: https://www.sharpfootballanalysis.com/stats-nfl/nfl-advanced-box-scores/
- Data: https://rmsummerlin.github.io/SFAStatsPages/data/boxscore_2026.json and https://rmsummerlin.github.io/SFAStatsPages/data/boxscore_q_2026.json (HTTP 200, `generated_utc` 2026-12-22 18:00:37, `latest_played_week` 15)
- Retrieved 2026-12-24T04:31Z (2026-12-23 23:31 ET). SHA-256 of both source files is in `manifest.json`.
- Rows were built with the same layout as the W1-10 package. The Weeks 1–10 rows in this package match the W1-10 package exactly (300/300 team-game rows, 1,224/1,224 quarter rows, ignoring `source_generated_utc`).
- Authorization: same as the W1-10 package (repository owner reports written permission for public redistribution; letter kept outside the repository).

Full Sharp + PFR audit: `data/coverage/sharp_pfr_refresh_2026_w1_15_manifest.json` and `data/coverage/README.md`.
