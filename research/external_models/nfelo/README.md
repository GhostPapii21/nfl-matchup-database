# Independent test of the nfelo NFL model (2026-12-06)

nfelo ([nfeloapp.com](https://www.nfeloapp.com), [github.com/greerreNFL/nfelo](https://github.com/greerreNFL/nfelo)) is
the most prominent open NFL betting model: 538-style Elo plus QB, rest, home-field and "market regression" toward the
line. Its site claims **56.6% ATS vs the open, 54.6% vs the close, +184.6 units, ~5K games since 2009**.

We only read nfelo's published CSVs (its license allows reading, analysing and republishing outputs; it forbids
running its code, which we did not do). Research only.

## How it was tested

1. **Reproduce the claim.** Grade the current `output_data/nfelo_games.csv` (today's model re-run over 2009-2026):
   bet the side nfelo's line prefers over the market line, -110, results from nflverse.
2. **Point-in-time test.** `extract.py` walks all 739 versions of nfelo's append-only ledger
   (`historic_projected_spreads.csv`) and keeps, per game, the last projection **committed before kickoff**.
   Only 2024-2026 qualify (668 games; 646 with results). 2021-2023 rows first appeared after the games were played
   (the 2021 season was backfilled on 2021-12-27), so they can't be checked as forecasts.
3. **Grade** at the line shown when nfelo posted (-110), at the near-close line with real juice, and at the
   opening line (not bettable, because the projection was posted later; shown only to compare with the claim).
   CLV: points vs the close, and expected return implied by the close (our key-number margin distribution).
4. **Probability accuracy.** nfelo win probability vs the de-vigged closing moneyline, on log loss and Brier.

Run: `python3 extract.py <nfelo clone with full history>` then `python3 evaluate.py <clone>`. Output: `results.json`.

## Results

| Test | Bets | Win % | ROI (95% CI) | Close-implied EV |
| --- | ---: | ---: | --- | --- |
| Retro (current model re-run), vs open, 2009-2026 | 1,865 | **56.6** | +7.8% (+3.6, +12.1) | - |
| Retro, vs close, 2009-2026 | 1,786 | **54.6** | +4.2% (-0.2, +8.5) | - |
| Retro, vs open, 2009-2023 only | 1,600 | 57.4 | +9.4% (+4.8, +14.0) | - |
| Retro, vs open, 2024-2026 only | 265 | 51.6 | -1.5% (-12.8, +9.8) | - |
| **Real-time, line when posted, all disagreements** | 238 | **43.4** | **-16.9% (-28.9, -4.9)** | **-4.1% (-5.0, -3.2)** |
| Real-time, nfelo's own EV>0 flag | 174 | 45.0 | -13.8% (-27.8, +0.2) | -3.5% (-4.6, -2.5) |
| Real-time, gap >= 2 points | 77 | 42.9 | -18.2% (-39.4, +3.1) | -4.6% (-6.3, -2.8) |
| Real-time, closing line + real juice | 397 | 46.3 | -11.8% (-21.0, -2.5) | - |
| Real-time, opening line (not bettable) | 468 | 52.1 | -0.5% (-9.0, +8.0) | - |

By season (real-time, line when posted): 2024 44.8% (107 bets), 2025 38.8% (85), 2026 47.4% (39).

Win probability vs de-vigged closing moneyline (lower log loss is better):

| Sample | Games | nfelo | Market | Difference (95% CI) |
| --- | ---: | ---: | ---: | --- |
| Retro 2009-2023 | 3,428 | 0.6036 | 0.6070 | -0.0034 (-0.0060, -0.0008): nfelo better |
| Retro 2024-2026 | 632 | 0.6097 | 0.6049 | +0.0047 (-0.0010, +0.0104) |
| **Real-time 2024-2026** | 646 | 0.6140 | 0.6056 | **+0.0083 (+0.0023, +0.0143): market better** |

## What it means

- **The published record is reproduced exactly (56.6% / 54.6%), but it is a backtest of today's model**, which was
  re-tuned on history several times in 2026 (v4.1-v4.3.1, CHANGELOG). Its edge sits almost entirely in the
  years it was tuned on (2009-2023). The units differ (+146 at -110 here vs +184.6 claimed); the site may use
  other prices or stake sizes.
- **Real-time projections did not beat the market.** At the line available when nfelo posted, bets lost 16.9%.
  The steadier measure, the return implied by the closing line, is -4.1% with a tight interval. That is roughly
  the vig, meaning the picks had no closing-line value: half the bets closed at the same number, and the rest
  moved for and against about equally (+0.09 points on average).
- **Its win probabilities were worse than the de-vigged closing moneyline in real time**, and the interval
  excludes zero. Retroactively they look better than the market: the classic sign of in-sample fit.
- **Sample:** 238 real-time bets is small; the ROI interval is wide. The close-implied EV and log-loss results are
  the more reliable signals, and both say no edge.

## Versus our model

We have no game-side model yet (AUDIT.md section 2, item 7), so there is no "ours" to compare on sides. Our current
default for game lines is the de-vigged market itself (`blend_log_odds` weight 0), and **nfelo did not beat that in
real time**, on log loss or on CLV. Blending nfelo in is logged as HYPOTHESES.md H2.
