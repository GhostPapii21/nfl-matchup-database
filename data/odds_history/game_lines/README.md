# 2026 game-line history (spread, total, moneyline) with results

Deliverable 3 of the market-aware upgrade (see CLAUDE.md, AUDIT.md). Research only.

Rebuild: `git fetch --unshallow origin main` (once), then `python3 data/odds_history/game_lines/build.py` from the
repo root (about a minute). Tests: `python3 -m pytest -q data/odds_history/game_lines`.

Every file here is **derived** and can be deleted and rebuilt. The raw sources are only read, never written:

| Source | Weeks | What it gives |
| --- | --- | --- |
| `data/historical/odds_canonical/ghost6_inventory/sportsbook_observations.csv.gz` | 6-9 | Odds API exports, 11-12 books incl. Pinnacle (weeks 6 and 8), lowvig, offshore and US retail |
| `pregame/line_history/*.jsonl` | 10 | Odds API snapshots, DraftKings, FanDuel, Caesars, Hard Rock, Pinnacle |
| every committed version of `pregame/direct_lines/<game>.json` (git history) | 11-14 | Pinnacle and FanDuel direct pulls each scheduled run; Action Network's multi-book feed (bet365, BetMGM, BetRivers, DraftKings, Caesars, consensus, reported open) |
| `data/historical/nflverse/games.csv` | all | schedule, kickoff time (ET to UTC), final scores, nflverse's one pre-game line |

## Files

- **`snapshots.csv.gz`**: one row per quoted side. `game_id, captured_utc, time_basis, source, book, market,
  side (home/away/over/under), line (that side's handicap or the total), american, kickoff_utc, week,
  mins_to_kick, pregame`.
- **`open_close.csv`**: per game x book x market, the first and last **pre-kickoff** two-way pair, with
  `line, price_a, price_b, overround, fair_a_mult, fair_a_power, mins_to_kick, n_snapshots`. Side `a` is home for
  spread and moneyline, over for totals.
- **`games.csv`**: 2026 schedule and results (`home_margin`, `total_points`) with the Pinnacle open/close line,
  close fair probability and how long before kickoff the close was taken.
- **`summary.json`**: row counts and quotes by week and book.

## Coverage (pre-kickoff quotes, built 2026-12-06)

| Week | Games | Quotes | Pinnacle games | Pinnacle "close" taken, median hours before kickoff |
| --- | ---: | ---: | ---: | ---: |
| 1-5 | 0 | 0 | 0 | no timestamped named-book quotes exist (AUDIT gap) |
| 6 | 14 | 5,550 | 13 | 17.6 |
| 7 | 14 | 6,026 | 0 | - |
| 8 | 14 | 6,626 | 13 | 1.0 |
| 9 | 15 | 3,274 | 1 | 0.0 |
| 10 | 14 | 3,392 | 14 | 22.8 |
| 11 | 13 | 18,525 | 13 | 2.7 |
| 12 | 16 | 32,916 | 16 | 1.6 |
| 13 | 14 | 23,080 | 14 | 19.8 |
| 14 | 15 | 990 | 0 | in progress, FanDuel only so far |

84 games have a Pinnacle spread close. Only 8 of them were taken within 60 minutes of kickoff and 38 within
3 hours.

## Rules and caveats (read before using for CLV or backtests)

1. **"close" means the last quote we saved before kickoff, not the market close.** Use `close_mins_to_kick` to
   filter. For CLV, prefer closes taken 60 minutes or less before kickoff. A close taken 20 hours early makes CLV
   noisy and biased toward zero (AUDIT L5).
2. **Pinnacle main line.** The Pinnacle scraper keeps alternate spreads and totals but drops their flag. Where a
   snapshot has several lines, the pair with the lowest overround is taken as the main line
   (`main_rule = min_overround`). Chosen pairs carry 2.2-4.0% vig, which is normal for Pinnacle's main lines;
   alternates run higher. They agree with nflverse's line to within 1.5 points in 79 of 84 games. The other 5 are
   real moves or early closes (for example, KC@LA moved from LA +2.5 to LA -1 in the last day).
3. **`time_basis`.** `capture` means we saw the price at that time. `book_update` (3,222 rows, weeks 6-9) means
   the book's own last-update stamp: the price was posted then, and we don't know when it was captured.
   `reported_open` is Action Network's opening line, read at that time. It is not when the line opened, and it is
   excluded from `open_*`.
4. **Dropped rows.** 1,804 weeks 6-9 quotes with no timestamp at all were dropped, as were quotes after kickoff
   for open and close (3,090 post-kick rows remain in `snapshots` with `pregame = False`).
5. **Leakage.** Results (`home_margin`, `total_points`) are only for grading. A backtest must take entry prices
   from snapshots captured before its decision time and must never use `close_*` as the entry price.
6. **Season history.** For 2010-2025 the only line is nflverse's single pre-game snapshot (no timestamp, no
   named book). It is fine for key-number distributions (`betmath.keynumbers`) but not for CLV.
