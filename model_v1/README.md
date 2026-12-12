# Model v1: game sides, totals and moneylines scored against the closing line (deliverable 6)

```
python -m model_v1.team_epa     # team-game and QB EPA from nflverse play-by-play 2015-2026 (downloads missing seasons to /tmp)
python -m model_v1.features     # pre-kickoff features -> data/model_v1/features/game_features.csv
python -m model_v1.run          # walk-forward backtest -> model_v1/out/
```

**What it is.** A market-anchored ridge regression for home margin and total points:
- Inputs: the closing line, power ratings from scores, EPA/play (offense and defense), prior closing lines
  (market-implied ratings), QB EPA/dropback of the actual starter and a QB-change flag, rest difference, and for totals
  points/EPA/pace ratings, wind, cold and dome.
- Coefficients are shrunk toward "the line is right", so a feature only moves the number as far as earlier seasons justify.
- The predicted mean goes through the key-number pmf (betmath) to give P(cover), P(push), P(over) and P(win).
- Every rating uses only games that kicked off before the week's first kickoff. The model is refit every week on
  earlier games only. The harness leakage checks run on every split.

**Splits.**
- 2017-2020 validation: the only place the EV threshold is chosen.
- 2021-2025 hold-out.
- 2026 live: also scored against the de-vigged Pinnacle close and open we saved.
- The 2015-2025 "market" is nflverse's closing consensus line and price, not Pinnacle.

## Results (2026-12-06)

| split | market | n | log loss model | log loss market | model - market (95% CI) |
|---|---|---:|---:|---:|---|
| validation 2017-20 | spread | 1,042 | 0.6942 | 0.6922 | +0.0020 (-0.0017 to +0.0058) |
| validation 2017-20 | total | 1,060 | 0.6949 | 0.6935 | +0.0014 (-0.0037 to +0.0066) |
| validation 2017-20 | moneyline | 1,065 | 0.6047 | 0.6032 | +0.0015 (-0.0018 to +0.0049) |
| hold-out 2021-25 | spread | 1,391 | 0.6943 | 0.6927 | +0.0016 (-0.0017 to +0.0051) |
| hold-out 2021-25 | total | 1,411 | 0.6944 | 0.6926 | +0.0018 (-0.0027 to +0.0060) |
| hold-out 2021-25 | moneyline | 1,420 | 0.6121 | 0.6103 | +0.0019 (-0.0017 to +0.0051) |
| 2026 vs nflverse close | spread | 172 | 0.6923 | 0.6930 | -0.0006 (-0.0100 to +0.0083) |
| 2026 vs nflverse close | total | 179 | 0.6913 | 0.6935 | -0.0022 (-0.0114 to +0.0071) |
| 2026 vs Pinnacle close | spread | 57 | 0.6988 | 0.6987 | +0.0001 (-0.0154 to +0.0146) |
| 2026 vs Pinnacle close | moneyline | 45 | 0.5792 | 0.5802 | -0.0010 (-0.0205 to +0.0177) |

- **The closing line is as good as or better than the model everywhere it can be measured.** Positive numbers mean
  the market wins. None of the gaps is significant.
- **No EV threshold made money in validation.** All of 1-7.5% lost about 2-3%, so v1 recommends **no bets**.
  - The bet files use 2% only to show what would have happened.
  - Hold-out at 2%: 1,896 bets, -3.2% (CI -9.5% to +3.0%).
  - The quarter-Kelly bankroll falls from 100 to 66, with a 61% max drawdown.
- **Ratings without the line are worse than the line.** Mean absolute error on 2021-25 margins:
  - independent ratings: 10.11
  - closing line: 9.76
  - anchored model: 9.79
- **Lead for the champion/challenger step, not proven.** On the 58 games of 2026 with a Pinnacle open and close:
  - The model's lean against the OPENING spread correlates with the later line move: r = 0.37 (95% CI 0.12 to 0.57).
    It is still 0.31 with the QB features removed. The QB features use the actual starter, which may not be known at
    the open.
  - But betting the open at EV ≥ 2% (24 bets) beat the close only 46% of the time.
  - The edge, if any, is in early lines, and needs far more opens than we have (the paid backfill would add weeks 1-11).

Feature coefficients at the last fold (per standard deviation, home margin points): see `out/results.json`
`last_fold_coefficients`. Market-implied ratings carry the most weight. Raw score ratings come in negative once the line
and the market ratings are in, which is typical shrinkage of recent scoring luck.
