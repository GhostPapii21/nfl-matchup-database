# 30-zone research display

This view renders an existing zero-weight fine-grid JSON payload, such as one
produced by `display_grid` from PR #317. It does not pull data, fit a model,
or alter the existing 12-zone projections or publication logic.

```sh
python -m research.matchup30.render --grid /path/to/grid.json \
  --source 'nflverse, file/commit and pull timestamp' --before-week 15 \
  --out research-map.html
```

The source and bounds are operator assertions; the displayed SHA-256 binds
the exact JSON input bytes, not independent publisher authentication. Use a
single-season, pre-week dataset with independently known provenance. Keep
unknown destinations in the overall denominator. In each cell, observed
targets and catches are separate from yards per target. Where the source
does not supply league target counts, the chart reports that as unavailable.
No cells or totals are synthesized from the 12-zone output. The input and
existing output files are never edited.

Descriptive colors derive from observed relative YPT: green (≤0.85×), yellow
(>0.85× and <1.15×), orange (1.15× to <1.35×), red (≥1.35×). Cells with fewer
than 12 targets or missing baseline/ratio are gray. These display categories
are not model parameters. Static HTML has no team or position dropdown.
