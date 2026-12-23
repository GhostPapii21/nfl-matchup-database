# Hypotheses

One line per idea: how it is tested, what we expect, what happened. Failures stay listed. Only a proven idea changes the model.

| # | Idea | Test | Expected | Result |
|---|---|---|---|---|
| H1 | Lessons in memory make graded forecasts better | Walk-forward: each week's grades with and without the lesson shift, against the base rate known before that week (`postgame_review/learning_effectiveness.py`) | Lower Brier score | **No clear effect.** −0.0020, 95% interval −0.0046 to +0.0006 (Dec 23, 2026). Only `short_gain_tackler_limits_explosives` ever moved a forecast |
| H2 | The lesson activation check is too easy because it compares with a flat 50% chance | Re-run every activation against the walk-forward base rate | Fewer active lessons | Open. The check is unchanged until this is tested |
| H3 | `inside_receiving_back_strength_persists` should shrink the opposing offense in the simulator | Fix the units first: `authorized_shift` compares yards with a cap of 0.03, so nearly any gap hits the cap. Then replay weeks 5 to 15 with and without | Small gain on running-back yards | Open. Not used in any forecast |
| H4 | A lesson that failed its holdout works in reverse (`*_comes_back`) | Fresh weeks only, never the weeks that produced the failure | None: this looks like picking the winner after the fact | Withdrawn December 23: the 35 active lessons of this kind are disabled (pull request 378), four active ones remain |
| H5 | Play data through week 15 beats data through week 13 for week 16 on | Score both on the same finished games | Better usage shares | Not tested. Week 15 is in use since pull request 376, without this comparison |
