# Odds history (deliverable 3)

Rebuild: `python -m data_ingest.odds_history.build` (about 3 minutes; needs the full git history, because one source
is every committed version of `pregame/direct_lines`). Coverage by week and book: [COVERAGE.md](COVERAGE.md).

| Layer | Path | What it is |
| --- | --- | --- |
| raw | sources listed below, read in place, never modified; `raw/oddsapi_historical/` is written once per snapshot by the backfill | |
| clean | `clean/quotes_game_lines.csv.gz` | one row per outcome per snapshot: moneyline, spread, total (full game), all books |
| clean | `clean/quotes_props.csv.gz` | same for receiving yards, receptions, rushing yards, main and alt rungs |
| clean | `clean/results_2024_2026.csv` | kickoff (UTC) and final score per game, 2024-2026 (nflverse games.csv) |
| features | `features/game_lines_open_close.csv` | first and last pre-kickoff main line per game x book x market, no-vig prob, close lag, `close_final` |

Columns of the quote tables: `game_id, week, kickoff_utc, book, market, player, selection (home/away/over/under),
line (the selection's own line), american, alt, snapshot_utc, ts_kind, source, source_ref, pregame`.

Raw sources: every saved Odds API v4 body (`data/historical/odds_canonical/blitz_v2/raw_oddsapi`, `alt_ladders_wk8_9/raw`), including FanDuel receiving yards, receptions and rushing yards about 14 minutes before kickoff for 536 games of the 2024 and 2025 seasons; Odds API bodies weeks 3-9 (`data/historical/odds_canonical/ghost6_inventory`), Odds API line history week
10 (`pregame/line_history`), FanDuel + Pinnacle direct pulls from 2026-11-16 (git history of `pregame/direct_lines`),
Action Network multi-book price freezes from week 11 (`pregame/price_freezes`), the Odds API historical backfill
(`raw/oddsapi_historical`, empty until the key is reactivated).

Leakage rules:
- `pregame` is `snapshot_utc < kickoff_utc`; the features table uses pregame rows only.
- `ts_kind = book_update` means the time is the book's last-update time, not when we captured it (some weeks 3-9 rows).
- `reported_open_line` (Action Network "open") and `consensus` are kept in the quotes but never used as a quote at
  that time.
- `close_final = False` means the game has not kicked off, so the "close" is only the latest quote.
- "Close" is the last quote this repo saved, not the market close. Check `close_lag_min`: only 18 of 58 played games
  have a Pinnacle spread within 60 minutes of kickoff.
- nflverse's line in `results_2024_2026.csv` is a single consensus snapshot near the close. Never use it as a bet price.

`clean/quotes_*_approved_2026_w14_15.csv.gz` (built 2026-12-23): Weeks 14 and 15 for FanDuel, DraftKings, Pinnacle and BetMGM, pre-kickoff
quotes only, same columns. They come from `pregame/direct_lines` and `pregame/price_freezes` in git, with no Odds API rows. The main tables stop
partway into Week 14, so use these in place of their Week 14 rows.
