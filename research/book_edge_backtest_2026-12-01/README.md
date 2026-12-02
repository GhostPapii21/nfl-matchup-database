# Model vs the books: backtest on every stored pregame price (2026-12-01)

Rico asked for the callout ("books have him at 69.5, our model shows 80–90") to be tested on every game with saved
pregame prices. Research only.

## Data
- **Main lines, 2026 weeks 10–12: 30 games** with prop lines committed before kickoff (`pregame/direct_lines`,
  `pregame/grok_lines`, git history).
  - `rebuild_main_lines.py` takes each game's last commit before kickoff and keeps rows retrieved before kickoff.
  - Each book's two-sided line nearest an even no-vig price; median across books, as on the board.
  - Result: 608 player-lines. 487 settle against walk-forward engine rows across 28 games, after removing pushes and
    unmatched names.
- **FanDuel alt-over ladders, weeks 8–9: 29 games** at T−90 minutes. These are `data/odds_history/alt_ladders_wk8_9`,
  4,686 rungs across 394 player-games.
- **Engines:** walk-forward rows only, so every input comes from before that week's first kickoff:
  - sim_v7 mc: `runs/simv7_wf/bt26_fresh.parquet`
  - spatial: `runs/spatial_wf/rows_hinge.parquet`
  - The blend is their mean.

## Results (`score.py` → `results.json`)

| Main lines, wk10–12 | n | Won | Books said | Flat return at best price |
|---|---|---|---|---|
| Over leans (engine +8 to +25 pts over the books) | 50 | 29 (58%) | 50% | **+11.9%** (90% CI −6% to +30%) |
| – receiving | 20 | 65% | | |
| – rushing | 30 | 53% | | |
| Under leans (−8 to −25) | 168 | 85 (51%) | 50% | −3.5% |
| Gaps of 25+ ("check the news") | 51 | overs hit 48%; engines said 8% | | the books were right |

- **Accuracy at the line:** the books' no-vig Brier was **0.250**. The engine blend scored 0.270, sim_v7 alone 0.280
  and spatial 0.269. The books are better overall.
- **Engines run low:** they said over 42% of the time on average, and overs hit 50%. Most "under" leans are just that
  bias.
- **FanDuel alt-over rungs:** where the engines' chance beat FanDuel's break-even by 8+ points, the rungs went
  28.7% vs 31.8% needed, **−13% flat**. One rung per player-game went −8% (n=40). Not an edge.

## What changed on the board
- **Over leans only.** Under leans are hidden because they were a coin flip.
- **Check the news.** 25+ point gaps stay listed under "check the news".
- **Record on the card.** The card prints this record in full.

Over leans are worth tracking, but 50 bets cannot separate +12% from 0. That needs roughly 3–4x more games. Every new
week with stored pregame lines adds to this test: re-run both scripts after it settles.
