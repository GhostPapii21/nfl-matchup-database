# SIM V7 archive and historical-feature verification — 2026-12-02

Implementation baseline: `a38fc3e304a289ca19f41545f23a3910f540930b`; current
main at PR preparation additionally contains `7af01f02a5b38c6187e3ca485d6b447872f044ff`.

The idempotent, per-artifact checkpointed quantile importer read saved SIM V7,
DOOE and case-study artifacts. The generated archive has 96,572 records and
separate method labels for MC, GR, spatial, DOOE variants and the recorded bias
recalibration. The accompanying SQLite, compressed JSON and compressed CSV
passed a SQLite integrity check and row-count/JSON parse checks.

Source artifacts do not contain the requested p01 or p99 quantiles or trial
draws: all 96,572 archive rows preserve those values as null and mark raw draws
`NOT_STORED`. No quantiles or timestamps were reconstructed. Their availability
requires new runs that archive the underlying samples or those additional
percentiles. This archival work alone is not a leakage-safe training set.

The historical tail builder emitted 11,864 receiver-game rows and 6,154
rusher-game rows. Pregame fields use only earlier game dates; same-date games
are excluded from history. 2026 Weeks 4–12 are labeled exploratory. It does
not provide untouched prospective labels. The 2025 parquet is a local fixture
whose upstream retrieval/provenance is unverified; that status is recorded in
the manifest and must be resolved before treating those rows as validated
training data. 2026 coverage ends at Week 12.

Unavailable from the PBP build and explicitly left unavailable: complete
routes-run, snap share, separation, individual coverage, coverage shell and
measured time-to-pressure. Current PBP has only partial hit/pressure indicators.

Commands executed:

```sh
/private/tmp/nfl-simv7-test-venv/bin/python -m pytest -q tools/test_historical_tail_features.py tools/test_sim_quantile_archive.py
/private/tmp/nfl-simv7-test-venv/bin/python tools/historical_tail_features.py
/private/tmp/nfl-simv7-test-venv/bin/python tools/sim_quantile_archive.py
```

Result: `4 passed`. The baseline integrated suite independently completed at
`436 passed, 1 skipped`. No defaults, weights or `projection_ready` state were
changed.
