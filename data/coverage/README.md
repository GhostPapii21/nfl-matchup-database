# data/coverage

Season-to-date public team tables from Sharp Football Analysis (coverage, line, personnel). `sharp_public_team_scouting_2026.json` holds its source addresses and retrieval time. `sharp_coverage_2026.csv` was added on 2026-11-24 from the public coverage table; its exact retrieval time was not recorded. Refresh: `tools/refresh_sharp_public_2026.py`.

## 2026-12-24 refresh audit (Sharp + PFR, Weeks 1–15)

Refreshed copies were added as dated files; the live files above were not overwritten, so point-in-time loaders keep their history.

- `sharp_coverage_2026_pulled_20261224T0431Z.csv`: Sharp coverage schemes, page "Updated December 15" (through Week 14). Week 15 is not published upstream.
- `sharp_public_team_scouting_2026_pulled_20261224T0431Z.json`: Sharp line + personnel, built with `tools/refresh_sharp_public_2026.py` parsing. Personnel matches Week 15 cumulative plays; the line table is "Updated December 15" (through Week 14).
- `data_packages/sharp_advanced_2026_w1_15/`: Sharp advanced box scores, Weeks 1–15, all 224 games.
- `sharp_pfr_refresh_2026_w1_15_manifest.json`: source URLs, HTTP statuses, SHA-256, before/after coverage for every Sharp and PFR table, and the upstream gaps/blocks (PFR direct site HTTP 403 Cloudflare challenge; nflverse PFR advstats missing `2026_15_NE_KC`; Sharp coverage/line not yet updated past Dec 15).
