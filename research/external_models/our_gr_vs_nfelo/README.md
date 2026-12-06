# Our engine vs nfelo vs the market, December 2021 to November 2026

Question: run our projection model over the history nfelo publishes (opening and closing lines with prices since
2009, which our repo lacks before 2026) and see whether it is stronger than nfelo, and whether it beats the market.
Research only. nfelo's code was never run: only its published numbers were read (its license allows that).

## What "our model" is here

The repo's only game projection that does not start from the betting line is the `gr` possession engine in
`engines/sim_v7` (`team_context` + `gr_batch`). It resamples each team's real drives from its last 8 games and
plays out the game. `mc`/`bias` and `dashboard/gamemodel.py` start from the market's implied points, so they
can only repeat the line and were not tested.

- **ours_raw**: the engine's simulated margin distribution, as is. It has no home-field term.
- **ours_cal**: the engine's mean margin recalibrated walk-forward (actual margin on simulated margin, fitted only
  on games before each season; for December 2021, on 2021 games before 2021-12-01), turned into a probability
  distribution with `betmath.keynumbers`. Fitted home edge 1.8-2.2 points; slope 0.56-0.63 (the engine's margins
  are too spread out, so they get shrunk by ~40%).

Walk-forward: every game used drives from before game day only. 1,538 games simulated (2021 week 1 to
2026 week 12, 20,000 sims each, 0 errors); scored on the 1,358 from 2021-12-01 on.
Play-by-play for 2021 and 2023 was downloaded from nflverse's public releases (not committed).

Run: `python3 simulate.py <dir with play_by_play_2021/2023.parquet>` (about 6 minutes on 4 cores), then
`python3 evaluate.py <nfelo clone>`. Output: `sims.csv.gz`, `results.json`.

## Results

**Predicting the final margin (mean absolute error, points; lower is better)**

| Model | All 1,358 games | 2024-2026 (648 games with an nfelo pre-kickoff projection) |
| --- | ---: | ---: |
| Market closing line | **9.49** | **9.64** |
| Market opening line | 9.68 | - |
| nfelo (re-run file) | 9.59 | - |
| nfelo (pre-kickoff) | - | 9.79 |
| Ours, recalibrated | 10.32 | 10.55 |
| Ours, raw | 10.75 | 11.06 |

**Win probability vs the de-vigged closing moneyline (log loss; lower is better)**

| Model | Games | Model | Market | Model minus market (95% CI) |
| --- | ---: | ---: | ---: | --- |
| Ours, raw | 1,354 | 0.688 | 0.605 | +0.083 (+0.062, +0.104) |
| Ours, recalibrated | 1,354 | 0.658 | 0.605 | +0.053 (+0.038, +0.067) |
| nfelo, re-run | 1,186 | 0.611 | 0.608 | +0.003 (-0.002, +0.007) |
| Ours, recalibrated, 2024-26 | 646 | 0.663 | 0.606 | +0.058 (+0.037, +0.079) |
| nfelo, pre-kickoff, 2024-26 | 646 | 0.614 | 0.606 | +0.008 (+0.002, +0.014) |

**Does the model know something the closing line doesn't?** Regress (actual margin - close) on
(model margin - close). A slope above 0 would mean yes.

| Model | Slope (95% CI) |
| --- | --- |
| Ours, raw | -0.01 (-0.12, +0.10) |
| Ours, recalibrated | -0.09 (-0.23, +0.05) |
| nfelo, re-run | -0.12 (-0.80, +0.56) |
| nfelo, pre-kickoff | -0.39 (-1.14, +0.36) |

None. Neither model adds information beyond the close.

**Betting against the spread** (posted prices where nfelo's file has them, else -110)

| Strategy | Bets | Win % | ROI (95% CI) | CLV, points | Close-implied EV |
| --- | ---: | ---: | --- | ---: | --- |
| Ours recal., opening line, gap >= 1 | 978 | 50.7 | -3.0% (-9.0, +2.9) | +0.16 (+0.06, +0.27) | -1.7% |
| Ours recal., opening line, gap >= 3 | 609 | 51.4 | -1.7% (-9.2, +5.8) | +0.22 (+0.07, +0.36) | -0.9% |
| Ours recal., closing line, gap >= 2 | 923 | 49.4 | -5.4% (-11.5, +0.8) | - | - |
| Ours raw, opening line, EV >= 0 | 1,081 | 51.4 | -1.7% (-7.4, +3.9) | +0.09 | -3.6% |
| nfelo re-run, opening line, gap >= 1 | 492 | 55.0 | +4.9% (-3.4, +13.2) | +0.90 | +1.0% |
| nfelo re-run, closing line, gap >= 1 | 437 | 50.5 | -3.3% (-12.2, +5.6) | - | - |
| Ours recal., closing line, 2024-26, gap >= 1 | 546 | 48.7 | -6.8% (-14.8, +1.1) | - | - |
| nfelo pre-kickoff, closing line, 2024-26, gap >= 1 | 241 | 43.9 | -16.0% (-27.9, -4.1) | - | - |

Our CLV at the opening line by season (gap >= 2): 2021 +0.64 (55 bets), 2022 +0.27, 2023 +0.26, 2024 +0.12,
2025 +0.10, 2026 +0.06. Close-implied EV by season went from +2.5% (2021) to -0.6% (2022) and about -2% (2024-2026):
the CLV no longer covers the vig.

## Verdict

- **The market is the strongest model on every measure.** No model here beats the closing line on margin error,
  log loss, or the "information beyond the close" test.
- **Ours vs nfelo:** as a predictor, nfelo is much better than our engine (margin error 9.6-9.8 vs 10.3-10.6;
  log loss gap vs market +0.003 to +0.008 for nfelo vs +0.053 to +0.058 for ours). Our engine was built for
  player props, not for pricing game sides; its game margins are noisy (8-game drive samples, no QB, injury or
  home-field terms).
- **As a bet:** on 2024-2026, where nfelo's projections are real pre-kickoff ones, our recalibrated engine lost
  less (-6.8% vs -16.0% ATS at the close) but neither is profitable and both intervals are wide. nfelo's positive
  opening-line numbers come from its re-run file, which is partly fitted on these games.
- **One real but small signal:** our bets at the opening line gained CLV (+0.16 to +0.22 points, interval above
  zero), so the market did move toward the engine between open and close. It has faded from +0.6 in late 2021
  to +0.06 in 2026, and the close-implied EV has been about -2% since 2024. Not bettable; worth keeping as a
  feature to test in prediction model v1 (HYPOTHESES.md H3).
- Sample: 600-1,100 bets per strategy. ROI intervals are about +/-6 points, so ROI alone cannot separate these
  strategies; the CLV, margin-error and log-loss results are the reliable ones.
