# HYPOTHESES

One line per idea: what it is, how to test it, the effect we expect, and the result. Nothing here moves into the
model or the stake sizing until its result says it passed out of sample. Failures stay in the table.

| ID | Idea | Source | How to test | Expected effect | Status / result |
| --- | --- | --- | --- | --- | --- |
| H1 | Blending the model with the de-vigged sharp price on the log-odds scale (`betmath.blend_log_odds`) beats the sharp price alone; a fixed model weight (0.4 to 0.5 was proposed) is right. | User-supplied code, 2026-12-06 | Walk-forward: for each week, pick w on earlier weeks only, score blend vs de-vigged Pinnacle close on log loss and Brier, and CLV of bets it triggers. Needs deliverables 3, 5, 6. | Small: w near 0 for main lines; maybe > 0 on soft markets (props, alts). | Untested. Default weight is 0 (market only) until this passes. |
| H2 | The public nfelo model's projections (or a blend with the market) beat the de-vigged close on NFL sides. | nfeloapp.com claim: 56.6% ATS vs open since 2009 | Rebuilt nfelo's pre-kickoff projections from its git history (2024-2026, 646 games); graded ATS, CLV and log loss vs de-vigged close (research/external_models/nfelo). | Small positive if the claim holds. | **Failed (2026-12-06).** Real-time: 43.4% ATS on 238 bets, close-implied EV -4.1% (CI -5.0 to -3.2), log loss worse than market by 0.0083 (CI excludes 0). Claim reproduces only on the retroactive backtest. Re-test after 2026 season if a blend weight is tried. |

Earlier in-sample thresholds that are hypotheses, not edges, are listed in AUDIT.md section 3 (L6).
