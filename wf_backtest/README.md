# wf_backtest: walk-forward backtest harness (deliverable 5)

One call scores any model or strategy on every metric the brief requires:

```python
from wf_backtest.harness import evaluate
rep = evaluate("name", rows=predictions, bets=bets, out_dir="wf_backtest/out")
```

- `leakage.check` runs first on predictions and bets: bet after kickoff, model or feature stamped after the bet, model
  trained on this game or later, a "close" that is not later than the bet. Failing rows are dropped and counted; a check
  whose columns are missing is reported as "not checked", never assumed passed.
- Probability: log loss and Brier for the model and for the de-vigged close on the same rows, the model-minus-market
  log-loss gap with a game-clustered 95% CI, calibration tables for both.
- Bets: flat-stake ROI with a game-clustered bootstrap 95% CI, sample-size warning under 1,000, CLV (prob points, %,
  share beating the close), quarter-Kelly bankroll path (2% per-bet cap, 10% per kickoff slot; bets in one slot are
  staked from the bankroll at slot start), max drawdown, and the same path without the slot cap.
- Output: `<name>.json`, `.md`, `.html` (calibration and bankroll charts), `<name>_bankroll.csv`.
- `walkforward.walk_forward(df, fit, predict)` refits per fold (week) on rows that kicked off before the fold.

Runs:

| command | what |
|---|---|
| `python -m wf_backtest.run_scanner_replay` | scores `market_scanner/out/replay_bets.csv` (run the replay first) |
| `python -m wf_backtest.demo_fanduel_props` | walk-forward logistic on 2024-25 FanDuel props vs FanDuel's no-vig price |

Results 2026-12-06:

| run | graded bets | ROI (95% CI, by game) | CLV | beat close | Kelly bankroll 100 -> | max DD |
|---|---:|---|---:|---:|---:|---:|
| Scanner replay, all | 394 | -2.4% (-19.4% to +15.2%) | +1.40 pts | 77% (n=250) | 92.5 | 12.1% |
| Scanner replay, props | 343 | +0.3% (-17.1% to +19.0%) | +1.30 pts | 76% | 96.1 | 10.6% |
| Scanner replay, spreads | 42 | -24.2% (-72.1% to +19.9%) | +1.51 pts | 83% | 93.3 | 7.6% |
| FanDuel props walk-forward 2024-25 | 1,037 | -3.9% (-9.7% to +2.2%) | n/a | n/a | 71.5 | 39.3% |

- Without the 10% slot cap the scanner replay ends at 76.8 with a 27.6% drawdown: the 11-29 1 PM slot had 96 bets and
  put 95% of the bankroll at risk.
- The harness found that 101 replay flags had been graded against a "close" that was the same Pinnacle snapshot the bet
  was priced from, which re-counts the flagged edge as CLV. `clv_tracker.grade_clv` now gives those
  `close_not_after_bet` and no CLV. Corrected: 77% beat the close (was 83%), control 26%.
- FanDuel props model: log loss 0.6878 vs FanDuel 0.6878 (gap +0.0000, CI -0.0008 to +0.0009) on 11,835 lines. Trailing
  stats add nothing to FanDuel's price; the bets it makes lose. It stays a demo, not a challenger.
