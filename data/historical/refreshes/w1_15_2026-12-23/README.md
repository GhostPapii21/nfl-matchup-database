# Weeks 1-15 data catch-up, December 23, 2026

Research only; `projection_ready` stays false. Covers every 2026 feed except NGS, PFF, Sharp and PFR, which are handled separately.
Built from `main` at `b6ec8029d`. No paid Odds API call was made. Nothing is filled in or estimated.

Rebuild: `python data/historical/refreshes/w1_15_2026-12-23/build.py --pulls <dir>` (inputs are listed at the top of the script).
The model v1 tables were rebuilt with `python -m model_v1.team_epa`. Each new data file has a `.provenance.json` beside it.

| Source | Repo path(s) | Previous max week | Updated max week | W1-15 coverage | Status and gaps | Provenance |
|---|---|---|---|---|---|---|
| nflverse play-by-play | `data/historical/nflverse/pbp_2026_w1_15_pulled_20261222T1406ET.parquet`; `data/historical/pbp_log/2026/` | 15 | 15 (no change) | 224 of 224 games, 38,996 rows | Complete. nflverse has since corrected one play (NE@KC, play 4462, an aborted snap). Not re-pinned here | nflverse release; sidecar in repo |
| nflverse snap counts | `.../snaps_2026_pulled_20261222T1258Z.parquet` | 15 | 15 (no change) | 224 games, 20,917 rows | Complete; byte-identical to upstream | nflverse release |
| nflverse weekly rosters | `.../roster_weekly_2026_pulled_20261223T1756Z.parquet` | 16 | 16 (no change) | Weeks 1-15 all present, 39,241 rows with Week 16 | Complete; byte-identical to upstream. Old `ros_2026.parquet` (Week 8) is still the default in `pipeline/rush_dist.py` and `postgame_review/data.py` | nflverse release |
| Player weekly stats | `.../stats_player_week_2026_pulled_20261224T0433Z.parquet` | 5 | **15** | 224 games, 15,504 rows | Refreshed | nflverse release, pulled Dec 23 11:33 PM ET |
| FTN charting | `.../ftn_charting_2026_pulled_20261223T1200Z.parquet` | 15 | 15 (no change) | 224 games, 37,857 rows | Complete. **The engine pin in `engines/current_inputs.json` is one pull older and lacks NE@KC (Week 15)** | nflverse release (CC-BY-SA) |
| Participation (2026) | none | none | none | 0 | **Upstream block:** nflverse has no 2026 file (HTTP 404). 2023-25 are in the repo | checked Dec 23 |
| Depth charts | `.../depth_charts_2026_pulled_20261224T0433Z.parquet` | Oct 9 (Week 5) | **Dec 23 (Week 16)** | 362 snapshots, 947,637 rows | Refreshed | nflverse release |
| Starting-QB snapshots (learning loop) | `.../derived_pit/depth_qb1_snapshots_2025_2026_pulled_20261224T0433Z.csv` | Nov 13 (Week 10) | **Dec 23 (Week 16)** | 11,572 rows for 2026 | New file written; **the loop still reads the old one**, which is pinned by hash | built from the depth charts above |
| Injuries | `.../injuries_2026_pulled_20261224T0433Z.parquet` | 13 | **15** (Week 16 partial) | Every playing team, Weeks 1-15; 4,991 rows with Week 16 | Refreshed | nflverse release |
| Schedule and scores | `.../games_2026_pulled_20261223T1941Z.csv`; base `games.csv` | 15 (base file 12) | 15 (no change) | 224 finals | Complete. Base `games.csv` has 179 finals and is pinned by hash in a frozen study, so it was left alone | nflverse release |
| Official NFL game books | `data/gamebooks/2026/` | 15 | 15 (no change) | 224 of 224 parsed | Complete; repo audit shows 0 quarter-score disagreements with play-by-play | NFL PDFs, per-game provenance |
| ESPN box scores | `data/historical/espn/espn_team_box_2026_w1_15.csv`, `espn_player_box_2026_w1_15.csv.gz` | No season table; saved game files mostly Weeks 11-15 | **15** | 224 games: 448 team rows, 115,043 player stats | New. Final scores, passing, rushing and receiving yards and receptions match nflverse in all 448 team-games; targets match in 439 | ESPN public JSON; raw bodies hash-only |
| ESPN win rates | `data/historical/espn/espn_win_rates_2026_through_w15.csv` | 14 (SQLite snapshot) | **15** | 32 teams, 122 ranked players | Refreshed. Season to date only; ESPN publishes no week-by-week history. SQLite snapshot not rebuilt | ESPN article, "Through Week 15 games" |
| Penalty logs (ESPN) | `data/historical/penalties/`; `data/redistributable/teams/*_w1_15.csv` | 8 | **15** | 224 games; 3,450 and 3,503 flags | Refreshed. The possession engine still reads the Week 8 log because its tests pin it. 16 of 448 team-games differ from ESPN's box count | same ESPN pull |
| SumerSports | none | none | none | 0 | **Terms block:** the pages are public and current, but the terms bar automated collection and copying. Nothing was saved | terms read Dec 23 |
| Weather, observed | `data/historical/weather/game_weather_observed_2026_w1_15.csv` | 4 (45 games) | **15** | 224 games: 202 with temperature and wind, 22 indoor games where none is printed | New. Matches nflverse text in 202 of 202. Postgame only, not a pregame input | official game books |
| Weather, pregame forecasts | `pregame/packets/*/packet.json` | 16 | 16 (no change) | Weeks 10-15 only | **Hard gap Weeks 1-9** as a packet archive: the weather service's forecast feed cannot be pulled after the fact | National Weather Service |
| Learning ledger | branch `data/learning-state` | 15 | 15 (no change) | Weeks 2-15, every game graded (Week 1 has no prior data) | Current as of Dec 23 7:50 PM ET. The copy on `main` stops in Week 13 by design. Original-forecast grades there cover Week 14 only | Render and GitHub jobs |
| Lesson store and fits | `learning/`; branch `data/learning-state` | Store rebuilt Dec 23; fit rows 13 | same | Fit rows Weeks 4-13 | **Behind:** `registry_fit_rows.parquet` comes from a model run outside this repo. Not refit here | repo |
| Team and QB EPA (model v1) | `data/model_v1/features/team_game_epa.csv`, `qb_game_epa.csv` | 12 | **15** | 448 team-games | Refreshed; older rows unchanged. `game_features.csv` and predictions not rebuilt | repo script on the pinned play-by-play |
| Game lines, four approved books | `data/odds_history/clean/` | 14 (partial) | **15** | Weeks 6-15. Week 14: 15 of 15 games, Week 15: 16 of 16, all four books | **Hard gap Weeks 1-5.** Pinnacle missing in Week 7 and has 1 game in Week 9; BetMGM missing in Week 10 | free pulls already in git history |
| Player props, four approved books | `data/odds_history/clean/` | 14 (1 partial day) | **15** | Weeks 3-15. Weeks 14 and 15 complete for all four books | **Hard gap Weeks 1-2;** Pinnacle none in Weeks 3-5; Weeks 9-10 nearly empty outside FanDuel's Week 9 | free pulls already in git history |
| Direct book pulls and price freezes | `pregame/direct_lines/`, `pregame/price_freezes/` | 17 and 16 | no change | Every game Weeks 12-15; Week 11 direct pulls 13 of 13, freezes 12 of 13 | Current. Nothing before Week 10 | book sites and Action Network |
| Season context and defensive role cards | `research/season_context_2026/`, `research/defense_role_cards/` | 15 | 15 (no change) | 224 games | Complete | repo builders |
| Team scheme profiles | `data/scheme_profiles/2026/` | 9 (plus one Week 10 game) | not refreshed | Weeks 1-9 | **Behind:** the builder has dates, hashes and one game hard-coded, so it needs a code change | repo |
| Older context tables | `data/historical/derived_tables/`, `playlogs/`, `period_w1_8/`, `usage_w1_8/` | 5 to 8 | not refreshed | Weeks 1-5 or 1-8 | **Behind:** no builder in the repo for the derived tables. SIM V7 still reads the personnel table | Nov 11 backfill |
| StatRankings, Raiders Rundown | SQLite snapshot | Unverified; none | not refreshed | Partial | StatRankings shows no week cutoff. Raiders Rundown returned HTTP 429 on Dec 21 | `DATA_GAPS.md` |

"Previous" is what `main` held before this change. Week 15 has 16 games; Weeks 1-15 have 224.

## Read before using

- New files sit beside older ones that are pinned by hash or by a test. Nothing that reads the older files was repointed.
- The Week 14-15 quote files replace the Week 14 rows in the main tables. Do not add the two together.
- The last saved quote is typically 209 minutes before kickoff in Week 14 and 110 in Week 15, so these are not closing lines.
