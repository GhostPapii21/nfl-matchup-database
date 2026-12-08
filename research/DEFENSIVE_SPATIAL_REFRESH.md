# Defensive spatial refresh

`defensive_spatial_refresh.py` builds reproducible all-team defensive summaries from nflverse play-by-play and ESPN's official scoreboard final status. It uses only Python's standard library, writes checkpoints and emits machine-readable JSON/CSV plus SVG heatmaps.

## Render command

Mount a persistent disk at `/var/data`, then run:

```sh
python research/defensive_spatial_refresh.py \
  --season 2026 --refresh \
  --source-sqlite nfl_matchups.sqlite.gz \
  --cache /var/data/defensive-spatial/cache \
  --output /var/data/defensive-spatial
```

For offline/reproducible reruns, provide an existing compressed PBP file and a cached ESPN final-game JSON instead of `--refresh`:

```sh
python research/defensive_spatial_refresh.py \
  --season 2026 --pbp /var/data/source/play_by_play_2026.csv.gz \
  --source-sqlite /var/data/source/nfl_matchups.sqlite \
  --source-sqlite /var/data/source/nfl_matchups.sqlite \
  --finals-json /var/data/source/espn_finals_2026.json \
  --cache /var/data/defensive-spatial/cache \
  --output /var/data/defensive-spatial
```

The checkpoint hash binds the accumulated game summaries to the input PBP. It resumes completed games and replays an interrupted, uncheckpointed game. Keep the cache/output disk between runs. A changed input hash requires a fresh output directory or manual checkpoint archival.

## Outputs and definitions

- `defensive_profiles.{json,csv}`: WR/TE/RB targets, catches, receiving yards, catch rate, YPT, 20+ yard completions, receiving TDs and EPA across 12 known zones plus unknown. Zone = left/middle/right target endpoint × behind LOS, 0–9, 10–19, 20+ air yards. A missing side or air-yard value stays unknown.
- `opponent_adjusted_profiles.{json,csv}`: target-weighted YPT residual vs that opponent offense's other-game same-position/zone YPT, with season, last-10, and last-5 windows. This is descriptive and leave-one-game-out, not a predictive coefficient. Catch-rate Wilson intervals and residual standard errors expose sample uncertainty.
- `pressure_ol_profiles.{json,csv}`: sacks/dropbacks, QB-hit-or-sack event proxy, and scrambles. A proxy is not a charted pressure rate. Pressure origin, defender assignment and blocker loss remain unknown unless a verified charting source supplies them.
- `rush_profiles.{json,csv}` and `rush_lane_profiles.{json,csv}`: rusher-position carries, yards, 10+ yard runs and TDs allowed, plus charted run_location/run_gap splits.
- `qb_direction_profiles.{json,csv}`: each QB's target endpoint shares; no alignment-to-target substitution. Pressure-conditioned directions remain unavailable without play-linked charting.
- `ngs_route_overlay.{json,csv}`: linked published NGS targeted-route chart images where team/week joins are unique. These charts are not complete route participation; route labels are never inferred from pixels.
- `*_heatmap.svg`: per-team season catch-rate displays with target/reception denominators and unknowns shown in gray.
- `coverage_manifest.json`: teams/games/data-through date, source URLs, hashes, available and unavailable measures.
- `checkpoint.json`: resumable input-hash-bound team-game summaries.

Explosive pass is defined here as a completed reception of at least 20 receiving yards; explosive rush is at least 10 yards. Targets use nflverse intended-receiver IDs and include incomplete targets. Counts from unverified/non-final games are excluded via ESPN `STATUS_FINAL` scoreboard events. The script expects NFLverse `receiver_player_position`, `pass_location`, `air_yards`, and outcome fields; it stops on missing structural columns instead of guessing.

## Current execution limits (2026-11-30)

The local SQLite has 149 ESPN-final games through 2026-11-15, and the public repository manifest checked on 2026-11-30 reports 150 games through 2026-11-16 but its `plays` rows are event descriptions, not the full nflverse target-level PBP schema needed to populate exact air-yard zones. The locally stored NGS targeted route charts cover weeks 1–7 (189 rows, last retrieval Oct. 27). FTN chart rows are also only present for weeks 1–6 and do not identify which offensive lineman lost a pass-rush rep. The local FTN chart rows cover weeks 1–6 (15,904 rows, latest date_pulled Oct. 22). This local workspace cannot resolve GitHub from shell; the GitHub connector returns text but not the large compressed PBP asset. Therefore no full all-team current-season run is certified from this workspace. `coverage_manifest.json` must be checked for `teams_with_verified_final_pbp`, `data_through_date`, and source freshness before interpreting exports.

For an offline partial baseline from stored ESPN boxscores, run `python research/defensive_spatial_refresh.py --season 2026 --source-sqlite outputs/nfl_matchups.sqlite --cache /var/data/defensive-spatial/cache --output /var/data/defensive-spatial --boxscore-only`. This produces `boxscore_position_profiles.{json,csv}` for the stored final games. These totals are explicitly non-spatial; missing player rows are not zero, exact explosive-play counts are not inferred from `longReception`, and unmatched player positions remain unknown.

Issue links: [#174](https://github.com/GhostPapii21/nfl-matchup-database/issues/174), [#177](https://github.com/GhostPapii21/nfl-matchup-database/issues/177).
