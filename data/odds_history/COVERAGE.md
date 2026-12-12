# Odds history coverage

Built 2026-12-08 01:00Z by `python -m data_ingest.odds_history.build`. Pre-kickoff quotes only. Cells = games with at least one main-line quote.

## Game lines (moneyline / spread / total), games covered

| Week | pinnacle | fanduel | draftkings | williamhill_us | betmgm | circasports | bet365 | betrivers | bovada |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026 wk 6 | 13 | 14 | 14 | 14 | 14 |  |  | 14 | 14 |
| 2026 wk 7 |  | 14 | 14 | 14 | 14 |  |  | 14 | 14 |
| 2026 wk 8 | 13 | 14 | 14 | 14 | 14 |  |  | 14 | 14 |
| 2026 wk 9 | 1 | 15 | 15 | 15 | 15 |  |  | 15 | 9 |
| 2026 wk 10 | 14 | 14 | 14 | 13 |  |  |  |  |  |
| 2026 wk 11 | 13 | 13 | 12 | 12 | 12 |  | 12 | 12 |  |
| 2026 wk 12 | 16 | 16 | 16 | 16 | 16 |  | 16 | 16 |  |
| 2026 wk 13 | 14 | 14 | 14 | 14 | 14 |  | 14 | 14 |  |
| 2026 wk 14 | 14 | 15 | 15 | 15 | 15 |  | 15 | 15 |  |

## Pinnacle spread: snapshots per game and how close to kickoff the last one is

| Week | games (kicked off) | median snapshots | median close lag (min) |
|---|---:|---:|---:|
| 2026 wk 6 | 1 | 1 | 450 |
| 2026 wk 8 | 13 | 8 | 63 |
| 2026 wk 9 | 1 | 8 | 2 |
| 2026 wk 10 | 14 | 10 | 1367 |
| 2026 wk 11 | 13 | 26 | 163 |
| 2026 wk 12 | 16 | 21 | 56 |
| 2026 wk 13 | 13 | 25 | 17 |

## Player props (receiving yards, receptions, rushing yards), games covered

| Week | pinnacle | fanduel | draftkings | alt rungs (all books) |
|---|---:|---:|---:|---:|
| 2024 wk 1 |  | 16 |  | 0 |
| 2024 wk 2 |  | 16 |  | 0 |
| 2024 wk 3 |  | 16 |  | 0 |
| 2024 wk 4 |  | 16 |  | 0 |
| 2024 wk 5 |  | 14 |  | 0 |
| 2024 wk 6 |  | 14 |  | 0 |
| 2024 wk 7 |  | 15 |  | 0 |
| 2024 wk 8 |  | 16 |  | 0 |
| 2024 wk 9 |  | 15 |  | 0 |
| 2024 wk 10 |  | 14 |  | 0 |
| 2024 wk 11 |  | 13 |  | 0 |
| 2024 wk 12 |  | 13 |  | 0 |
| 2024 wk 13 |  | 16 |  | 0 |
| 2024 wk 14 |  | 13 |  | 0 |
| 2024 wk 15 |  | 16 |  | 0 |
| 2024 wk 16 |  | 16 |  | 0 |
| 2024 wk 17 |  | 16 |  | 0 |
| 2024 wk 18 |  | 15 |  | 0 |
| 2025 wk 1 |  | 16 |  | 0 |
| 2025 wk 2 |  | 16 |  | 0 |
| 2025 wk 3 |  | 16 |  | 0 |
| 2025 wk 4 |  | 16 |  | 0 |
| 2025 wk 5 |  | 14 |  | 0 |
| 2025 wk 6 |  | 14 |  | 0 |
| 2025 wk 7 |  | 14 |  | 0 |
| 2025 wk 8 |  | 13 |  | 0 |
| 2025 wk 9 |  | 14 |  | 0 |
| 2025 wk 10 |  | 14 |  | 0 |
| 2025 wk 11 |  | 15 |  | 0 |
| 2025 wk 12 |  | 14 |  | 0 |
| 2025 wk 13 |  | 16 |  | 0 |
| 2025 wk 14 |  | 14 |  | 0 |
| 2025 wk 15 |  | 16 |  | 0 |
| 2025 wk 16 |  | 16 |  | 0 |
| 2025 wk 17 |  | 16 |  | 0 |
| 2025 wk 18 |  | 12 |  | 0 |
| 2026 wk 3 |  | 16 | 16 | 0 |
| 2026 wk 4 |  | 16 | 16 | 0 |
| 2026 wk 5 |  | 15 | 15 | 0 |
| 2026 wk 6 | 13 | 14 | 14 | 22338 |
| 2026 wk 7 | 1 | 14 | 14 | 22447 |
| 2026 wk 8 | 13 | 14 | 14 | 96837 |
| 2026 wk 9 | 1 | 14 | 1 | 5089 |
| 2026 wk 10 |  | 1 |  | 212 |
| 2026 wk 11 | 13 | 13 | 13 | 46622 |
| 2026 wk 12 | 16 | 16 | 16 | 42093 |
| 2026 wk 13 | 14 | 14 | 14 | 41416 |
| 2026 wk 14 |  | 2 |  | 1635 |

Weeks with no row have no saved named-book quotes (2026 weeks 1-2: none; 2026 game lines weeks 1-5: none). The Odds API historical backfill (`data_ingest/odds_backfill`) fills weeks 1-11 once the API key is active.
