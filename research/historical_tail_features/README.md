# Historical tail feature datasets

Rebuild the compressed CSV/JSON datasets from repository-root inputs with:

```sh
python tools/historical_tail_features.py
```

Current pregame predictors are strictly lagged: only records with a game date
earlier than the current game's date contribute, and same-day games are held
out of one another. Current-game opportunity/outcome fields are labels. 2026
Weeks 4–12 are explicitly marked exploratory, not untouched evaluation. There
are no prospective labeled rows in the archived source set.

Explosive definitions in this dataset are 20+ yards for a completed reception,
20+ air yards for a deep target, and 10+ yards for a designed rush. Role and
defensive history are basic play-by-play summaries, not opponent-adjusted
causal estimates. The source has no route census, snap share in this build,
separation, individual assignments, coverage shell, or time-to-pressure. Those
fields are marked unavailable; they must be added from independently verified
sources before any model fitting that requires them.

`manifest.json` contains source paths, checksums, available rows and week
coverage. The 2025 input is the existing repository fixture parquet; its
upstream licensing/provenance should be confirmed before republication.
