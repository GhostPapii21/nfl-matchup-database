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
defensive history are play-by-play summaries. Opponent defense values include
an allowed total, a five prior opponent-game average, and a ratio to the
season-to-date league mean; this is a descriptive normalization, not a causal
opponent adjustment. Last-five/ten player features use the player's last
games with a target or carry (the involvement-game count is explicit); they do
not count zero-opportunity roster appearances. Missing yardage/depth remains
null, with observed denominators included, and missing values are not treated
as zero. Scrambles and kneels are separate when source flags exist; designed
rush totals remain unavailable for any group with unclassified attempts.

The source has no route census, route participation, separation, individual
assignments, coverage shell, or measured time-to-pressure. Snap share is also
not joined into this build. Those fields are marked unavailable; add them only
from independently verified sources before any model fitting that requires
them.

`manifest.json` contains source paths, URLs and provenance when available,
checksums, retrieval timestamps, data-through weeks, generated artifact
checksums and row counts. The 2025 input is an existing repository fixture
without verified upstream provenance or licensing; 2024 has no adjacent
source provenance sidecar. Current 2026 PBP ends at Week 12 in the local
snapshot and needs an official-finality check before being called current.
