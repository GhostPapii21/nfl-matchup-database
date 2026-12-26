# Play-by-play log coverage (2026-12-26T03:24:10+00:00)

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

| week | scheduled | final | nflverse | ESPN provisional | missing | FTN charting | snap counts | PFR adv |
|---|---|---|---|---|---|---|---|---|
| 1 | 16 | 16 | 16 | 0 | - | 16 | 16 | 16 |
| 2 | 16 | 16 | 16 | 0 | - | 16 | 16 | 16 |
| 3 | 16 | 16 | 16 | 0 | - | 16 | 16 | 16 |
| 4 | 16 | 16 | 16 | 0 | - | 16 | 16 | 16 |
| 5 | 15 | 15 | 15 | 0 | - | 15 | 15 | 15 |
| 6 | 14 | 14 | 14 | 0 | - | 14 | 14 | 14 |
| 7 | 14 | 14 | 14 | 0 | - | 14 | 14 | 14 |
| 8 | 14 | 14 | 14 | 0 | - | 14 | 14 | 14 |
| 9 | 15 | 15 | 15 | 0 | - | 15 | 15 | 15 |
| 10 | 14 | 14 | 14 | 0 | - | 14 | 14 | 14 |
| 11 | 13 | 13 | 13 | 0 | - | 13 | 13 | 13 |
| 12 | 16 | 16 | 16 | 0 | - | 16 | 16 | 16 |
| 13 | 14 | 14 | 14 | 0 | - | 14 | 14 | 14 |
| 14 | 15 | 15 | 15 | 0 | - | 15 | 15 | 15 |
| 15 | 16 | 16 | 16 | 0 | - | 16 | 16 | 16 |
| 16 | 16 | 3 | 1 | 2 | - | 0 | 1 | 0 |

ESPN provisional = parsed from ESPN's play log the same night; no EPA, air yards or FTN charting until nflverse posts the game (usually overnight), then the nflverse file replaces it automatically.
PFR adv = games with Pro Football Reference advanced stats (nflverse `pfr_advstats`: yards after contact, broken tackles, per-defender coverage allowed, missed tackles). Usually posted 1-2 days after the game.
Not reachable: nflverse `pbp_participation_2026` (404, not published), so 2026 has no per-play coverage/route/pressure charting. 2023-2025 participation is stored under `data/historical/nflverse/charting/`.

## Pro Football Reference advanced stats (one row per player per game)

Loader: `postgame_review.pfr_adv` (`offense_games`, `defense_games`, `team_defense_games`). Files: `data/historical/nflverse/pfr_advstats/`.

| season | rushing (contact yds, broken tackles) | receiving (broken tackles, drops) | defense (coverage allowed, missed tackles) | passing |
|---|---|---|---|---|
| 2018 | 256 games, wk1-17 | 256 games, wk1-17 | 256 games, wk1-17 | 256 games, wk1-17 |
| 2019 | 256 games, wk1-17 | 256 games, wk1-17 | 256 games, wk1-17 | 256 games, wk1-17 |
| 2020 | 256 games, wk1-17 | 256 games, wk1-17 | 256 games, wk1-17 | 256 games, wk1-17 |
| 2021 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 |
| 2022 | 271 games, wk1-18 | 271 games, wk1-18 | 271 games, wk1-18 | 271 games, wk1-18 |
| 2023 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 |
| 2024 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 |
| 2025 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 | 272 games, wk1-18 |
| 2026 | 224 games, wk1-15 | 224 games, wk1-15 | 224 games, wk1-15 | 224 games, wk1-15 |
