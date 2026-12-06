# HYPOTHESES

One line per idea: what it is, how to test it, the effect we expect, and the result. Nothing here moves into the
model or the stake sizing until its result says it passed out of sample. Failures stay in the table.

| ID | Idea | Source | How to test | Expected effect | Status / result |
| --- | --- | --- | --- | --- | --- |
| H1 | Blending the model with the de-vigged sharp price on the log-odds scale (`betmath.blend_log_odds`) beats the sharp price alone; a fixed model weight (0.4 to 0.5 was proposed) is right. | User-supplied code, 2026-12-06 | Walk-forward: for each week, pick w on earlier weeks only, score blend vs de-vigged Pinnacle close on log loss and Brier, and CLV of bets it triggers. Needs deliverables 3, 5, 6. | Small: w near 0 for main lines; maybe > 0 on soft markets (props, alts). | Untested. Default weight is 0 (market only) until this passes. |

Earlier in-sample thresholds that are hypotheses, not edges, are listed in AUDIT.md section 3 (L6).
