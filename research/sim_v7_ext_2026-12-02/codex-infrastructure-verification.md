# SIM V7 archive and historical-feature verification — 2026-12-02

Implementation baseline: `a38fc3e304a289ca19f41545f23a3910f540930b`; current
main at PR preparation additionally contains `7af01f02a5b38c6187e3ca485d6b447872f044ff`.

The idempotent, per-artifact checkpointed quantile importer read saved SIM V7,
DOOE and case-study artifacts. The corrected archive contains 121,658 records:
96,572 `records`, 13,071 `residual_records` and 12,015
`unconditional_records`. Its composite key includes source checksum, source
section and index, preserving separately indexed collections. The accompanying
SQLite, compressed JSON and compressed CSV passed SQLite integrity, JSON parse
and row-count checks. Source p50 values are preserved from either p50 or median;
source git commits remain null unless the artifact recorded them.

Source artifacts do not contain the requested p01 or p99 quantiles or trial
draws: all 96,572 archive rows preserve those values as null and mark raw draws
`NOT_STORED`. No quantiles or timestamps were reconstructed. Their availability
requires new runs that archive the underlying samples or those additional
percentiles. This archival work alone is not a leakage-safe training set.

The historical tail builder emitted 11,864 receiver-game rows and 6,154
rusher-game rows. Pregame fields use only earlier game dates; same-date games
are excluded from history. Last-five/ten windows explicitly count prior
involvement games, not zero-opportunity roster appearances. Missing yards/depth
remain JSON null with observation denominators; scrambles and kneels are
separate from designed rushes, and designed totals are withheld when any rush
classification is missing. 2026 Weeks 4–12 are labeled exploratory. It does
not provide untouched prospective labels. The 2025 parquet is a local fixture
whose upstream retrieval/provenance is unverified; that status is recorded in
the manifest and must be resolved before treating those rows as validated
training data. The current local 2026 snapshot ends at Week 12.

Unavailable from the PBP build and explicitly left unavailable: complete
routes-run, snap share, separation, individual coverage, coverage shell and
measured time-to-pressure. Current PBP has only partial hit/pressure indicators.

Focused commands executed:

```sh
/private/tmp/nfl-simv7-test-venv/bin/python -m pytest -q tools/test_sim_quantile_archive.py tools/test_historical_tail_features.py
/private/tmp/nfl-simv7-test-venv/bin/python tools/historical_tail_features.py
/private/tmp/nfl-simv7-test-venv/bin/python -c 'from pathlib import Path; from tools.sim_quantile_archive import export; print(export(Path("/private/tmp/nfl_quantiles_v2.sqlite"), Path("research/simulation_archive/quantiles.json.gz"), Path("research/simulation_archive/quantiles.csv.gz")))'
```

Result: focused archive/tail tests `10 passed`; AST syntax check passed. The
baseline integrated suite independently completed at `436 passed, 1 skipped`;
a second full integrated run on this changed branch is in progress. No defaults,
weights or `projection_ready` state were changed.
