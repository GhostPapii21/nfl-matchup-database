# Odds history coverage

Built 2026-12-05 23:55Z by `python -m data_ingest.odds_history.build`. Pre-kickoff quotes only. Cells = games with at least one main-line quote.

## Game lines (moneyline / spread / total), games covered

| Week | pinnacle | fanduel | draftkings | williamhill_us | betmgm | circasports | bet365 | betrivers | bovada |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 6 | 13 | 14 | 14 | 14 | 14 |  |  | 14 | 14 |
| 7 |  | 14 | 14 | 14 | 14 |  |  | 14 | 14 |
| 8 | 13 | 14 | 14 | 14 | 14 |  |  | 14 | 14 |
| 9 | 1 | 15 | 15 | 15 | 15 |  |  | 15 | 9 |
| 10 | 14 | 14 | 14 | 13 |  |  |  |  |  |
| 11 | 13 | 13 | 12 | 12 | 12 |  | 12 | 12 |  |
| 12 | 16 | 16 | 16 | 16 | 16 |  | 16 | 16 |  |
| 13 | 14 | 14 | 14 | 14 | 14 |  | 14 | 14 |  |
| 14 |  | 15 |  |  |  |  |  |  |  |

## Pinnacle spread: snapshots per game and how close to kickoff the last one is

| Week | games (kicked off) | median snapshots | median close lag (min) |
|---|---:|---:|---:|
| 8 | 13 | 8 | 63 |
| 9 | 1 | 8 | 2 |
| 10 | 14 | 10 | 1367 |
| 11 | 13 | 26 | 163 |
| 12 | 16 | 21 | 56 |
| 13 | 1 | 22 | 9 |

## Player props (receiving yards, receptions, rushing yards), games covered

| Week | pinnacle | fanduel | draftkings | alt rungs (all books) |
|---|---:|---:|---:|---:|
| 3 |  | 16 | 16 | 0 |
| 4 |  | 16 | 16 | 0 |
| 5 |  | 15 | 15 | 0 |
| 6 | 13 | 14 | 14 | 19212 |
| 7 |  | 14 | 14 | 20040 |
| 8 | 13 | 14 | 14 | 78475 |
| 9 | 1 | 14 | 1 | 2840 |
| 10 |  | 1 |  | 212 |
| 11 | 13 | 13 | 13 | 46622 |
| 12 | 16 | 16 | 16 | 42093 |
| 13 | 14 | 14 | 14 | 20216 |

Weeks with no row have no saved named-book quotes. Weeks 1-2: none anywhere. The Odds API historical backfill (`data_ingest/odds_backfill`) fills weeks 1-11 once the API key is active.
