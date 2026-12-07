# Play-by-play log coverage (2026-12-07T02:30:36+00:00)

Written by `python -m postgame_review.pbp_log coverage`. Loader: `postgame_review.pbp_log.load_season(season)`.

## Completed seasons (full nflverse files)

| season | file | regular-season games logged / scheduled | plays (incl. playoffs) |
|---|---|---|---|
| 2018 | pbp_2018.parquet | 256 / 256 | 47,109 |
| 2019 | pbp_2019.parquet | 256 / 256 | 47,260 |
| 2020 | pbp_2020.parquet | 256 / 256 | 47,705 |
| 2021 | pbp_2021.parquet | 272 / 272 | 49,922 |
| 2022 | pbp_2022.parquet | 271 / 271 | 49,434 |
| 2023 | pbp_2023.parquet | 272 / 272 | 49,665 |
| 2024 | play_by_play_2024.parquet | 272 / 272 | 49,492 |
| 2025 | pbp_2025.parquet | 272 / 272 | 48,771 |

## 2026 by week

| week | scheduled | final | nflverse | ESPN provisional | missing | FTN charting | snap counts |
|---|---|---|---|---|---|---|---|
| 1 | 16 | 16 | 16 | 0 | - | 16 | 16 |
| 2 | 16 | 16 | 16 | 0 | - | 16 | 16 |
| 3 | 16 | 16 | 16 | 0 | - | 16 | 16 |
| 4 | 16 | 16 | 16 | 0 | - | 16 | 16 |
| 5 | 15 | 15 | 15 | 0 | - | 15 | 15 |
| 6 | 14 | 14 | 14 | 0 | - | 14 | 14 |
| 7 | 14 | 14 | 14 | 0 | - | 14 | 14 |
| 8 | 14 | 14 | 14 | 0 | - | 14 | 14 |
| 9 | 15 | 15 | 15 | 0 | - | 15 | 15 |
| 10 | 14 | 14 | 14 | 0 | - | 14 | 14 |
| 11 | 13 | 13 | 13 | 0 | - | 13 | 13 |
| 12 | 16 | 16 | 16 | 0 | - | 16 | 16 |
| 13 | 14 | 12 | 1 | 11 | - | 1 | 1 |

ESPN provisional = parsed from ESPN's play log the same night; no EPA, air yards or FTN charting until nflverse posts the game (usually overnight), then the nflverse file replaces it automatically.
Not reachable: nflverse `pbp_participation_2026` (404, not published), so 2026 has no per-play coverage/route/pressure charting. 2023-2025 participation is stored under `data/historical/nflverse/charting/`.
