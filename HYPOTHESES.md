# Hypotheses

One line per idea: how it is tested, what we expect, what happened. Failures stay listed. Only a proven idea changes the model.

| # | Idea | Test | Expected | Result |
|---|---|---|---|---|
| H1 | Lessons in memory make graded forecasts better | Walk-forward: each week's grades with and without the lesson shift, against the base rate known before that week (`postgame_review/learning_effectiveness.py`) | Lower Brier score | **No clear effect.** −0.0020, 95% interval −0.0046 to +0.0006 (Dec 23, 2026). Only `short_gain_tackler_limits_explosives` ever moved a forecast |
| H2 | The lesson activation check is too easy because it compares with a flat 50% chance | Re-run every activation against the walk-forward base rate | Fewer active lessons | Open. The check is unchanged until this is tested |
| H3 | `inside_receiving_back_strength_persists` should shrink the opposing offense in the simulator | Fix the units first: `authorized_shift` compares yards with a cap of 0.03, so nearly any gap hits the cap. Then replay weeks 5 to 15 with and without | Small gain on running-back yards | Open. Not used in any forecast |
| H4 | A lesson that failed its holdout works in reverse (`*_comes_back`) | Fresh weeks only, never the weeks that produced the failure | None: this looks like picking the winner after the fact | Withdrawn December 23: the 35 active lessons of this kind are disabled (pull request 378), four active ones remain |
| H5 | Play data through week 15 beats data through week 13 for week 16 on | Score both on the same finished games | Better usage shares | Not tested. Week 15 is in use since pull request 376, without this comparison |
| H6 | Game script (margin mix) improves player forecasts | Remove it and compare error; developed on 2025, scored on 2026 weeks 4 to 15 (`engines/intelligence/backtest.py`) | Lower error with it | **Not proven.** Removing it raised error by 0.19%, interval −0.16 to 0.56. Shown as context |
| H7 | A coach's pass and backfield habits improve forecasts | Same | Lower error with it | **Not proven.** Opposite signs in 2025 and 2026 |
| H8 | Personnel adjustments (new starting quarterback) improve forecasts | Same | Lower error with it | **Not proven.** Slightly worse with it in both years |
| H9 | Recent opportunity shares, added up to the team, improve forecasts | Same | Lower error with it | **Held up.** Removing it raised error 3.4% in 2025 and 1.9% in 2026 (0.1 to 3.7). Best for carries and rushing yards; receiving yards were slightly worse in 2026 |
| H10 | Defense-against-position adjustment improves forecasts | Same | Lower error with it | **Not proven.** +0.12%, interval −0.13 to 0.39 |
| H11 | Rain and wind adjustments improve forecasts | Same | Lower error with it | **Not proven** for forecasts. Rain did lower catch rate by 4 to 5 points in both periods |
| H12 | Checking a pick in several game scripts makes better picks | Closing prices, 2026 | Better return | **No effect.** It removed about 1% of picks |
| H13 | Limiting picks that share a team's volume makes better picks | Same | Better return, less concentration | **Less concentration, no proven gain.** Picks per team and pool fell from 6.2 to 1.4; return −3.5%, interval −14.5 to 7.3 |
| H14 | Teammates who share a volume pool lose together more often | 17,772 pairs, 2026 | Clearly above unrelated | **Not seen across all pairs.** +0.7 points, interval −1.7 to 3.0. The same player in two markets: +8.4 (6.2 to 10.8) |
| H15 | Fitted decision weights beat the price alone | Fit on weeks 4 to 9, score on 10 to 15 | Lower log loss | **Failed.** Worse by 0.0066 (0.0029 to 0.0104). Weights not promoted |
| H16 | Something known before kickoff (defense against the position, workload trend, spread, total, teammates out) tells us who beats his line | 21 patterns learned on 2024 and 2025, checked on 2026, about 19,000 real lines (`engines/intelligence/line_results.py`, rechecked daily) | At least one holds in both | **None held** (Dec 24, 2026). What decides it is chances in the game: 40% more than usual beat the line 84% of the time, 30% fewer 16% |
| H17 | Our projection above the line plus a rising workload is a strong read on the over | Real lines, 2025 against 2026 | Above 53% in both | **Did not repeat.** 2026 hit 58% (238 lines), 2025 hit 45% (164) |
| H18 | A player who has been beating his line keeps doing it | 60% or better through week 9, then week 10 on | Clearly above 50% later | **No.** 44%, 44% and 52% later in 2024, 2025 and 2026 |
| H19 | Our forecast can tell before kickoff who will get far more chances than usual | Forecast targets and carries against the player's average, in fifths, 2025 and 2026 (scratch check, not yet a saved script) | Top fifth clearly above the bottom | **Held in both.** Top fifth got 40% more than usual 38% and 37% of the time, bottom fifth 12% and 17%. The top fifth beat the line only 50% and 52%, so the line already holds most of it |
