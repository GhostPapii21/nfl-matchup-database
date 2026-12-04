# Prior personnel + opponent suppression: historical second look

This supplement uses the same strict depth/outcome census for completed 2024–25 games.
It does **not** change that census or the 400-game headline. Only earlier team games
enter the replay features. Actual on-field membership is taken from enhanced public
participation data and matched to 11/12/13 by play ID; denominator requires a labeled
package and 11 unique offensive players. A prior secondary needs at least 10 observed
eligible-personnel snaps and 25% participation over at least 20 charted pass snaps
in the prior three team games, plus a top-quartile opposing WR1/TE1 target-share
suppression signal. Membership is not routes run, nor a causal effect. Original file
publication times are not independently verified as of those game dates; these
results are **retrospective sensitivity only**, not live qualified evidence.
Do not deploy, re-rank, change probabilities, or count this toward acceptance.

[Results and matching Legacy alert-budget comparator](RESULT.json).

```sh
PYTHONPATH=. python research/breakout_radar_sensitivity_2026-12-04/evaluate.py
```

Final replay: 271 games, 3,813 depth player-games, 727 contextual flags. It found 40
of 112 60+ outcomes (5.50% precision, 35.71% recall) and 14 of 42 80+ outcomes
(1.93% precision, 33.33% recall). On the 2,287 Legacy-supported rows at the same
603-flag budget, Legacy found 54 vs 39 at 60+, and 19 vs 14 at 80+. The extra
personnel signal did not beat Legacy ranking at comparable alert workload.
