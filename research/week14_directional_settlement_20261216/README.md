# Week 14 directional settlement supplement

This independent research addendum recovers 51 of 78 previously unknown directional settlements (40 wins, 11 losses, zero pushes) using exact agreement among the pinned nflverse weekly release, saved ESPN final box score, and official final-scope NFL gamebook. Every recovered row cites the original grade ID and original content hash. The 27 without an explicit, uniquely corroborated stat remain unknown (16 Tre Harris, 11 Darren Waller). Another 1,420 original rows without a directional side are not eligible. No missing row is treated as zero or a loss.

This does not alter original forecasts, grades, either durable ledger, readiness or weight. It has no automatic importer and adds no production or game-learning-completion credit. The alternate saved ESPN source was not byte-identical to the older recorded source hash; its exact bytes are pinned independently and every value also had to match nflverse and official gamebook. Never sum the addendum as new independent predictions.

Inputs and hashes are recorded in input_manifest.v1.json; the bundled NFL gamebook bytes are individually verified against the pinned Git blob IDs. Recreate the isolated audited ledger via the #327 importer from the stated durable-state SHA. From a checkout with the original grading sources, run:

```sh
python research/week14_directional_settlement_20261216/reproduce.py \
  --checkout . --ledger /path/to/copy-with-original-grades.json \
  --nflverse /path/to/stats_player_week_2026.csv \
  --gamebook-inputs research/week14_directional_settlement_20261216/week14-directional-gamebook-inputs.v1.json \
  --output /tmp/week14-directional-settlement-addendum.v1.json
python -m pytest -q tests/test_week14_directional_settlement_addendum.py
```

Expected addendum SHA-256: `0286843a145ecb04453b9687860bcad73d35ab972b76afd3ec5d7fc072a2d305`.
