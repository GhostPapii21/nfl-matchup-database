# Simulation distribution archive

Run from the repository root:

```sh
python tools/sim_quantile_archive.py
```

The importer walks saved `runs/` and `research/` SIM V7, DOOE and case-study
JSON artifacts, reads one artifact at a time, and commits each source as a
checkpoint. The source SHA-256 plus record index is the idempotency key. The
SQLite archive is canonical; gzip JSON and CSV are regenerated views. Re-running is
safe and reports newly inserted rows separately from total rows.

The checked-in point-in-time SQLite snapshot is gzip-compressed to keep the
review branch small. To resume adding sources, expand it first:

```sh
gzip -dk research/simulation_archive/quantiles.sqlite.gz
python tools/sim_quantile_archive.py
gzip -9 -f research/simulation_archive/quantiles.sqlite
```

The archive retains only source-serialized values. It includes p01/p05/p10/
p25/p50/p75/p90/p95/p99 fields, with missing quantiles kept null; means,
standard deviations, trial counts, exact source line probabilities, scenario,
seed, source cutoff, code revision, input checksum, calibration label, source
artifact checksum and the original record. Spatial, SIM MC/GR and DOOE case-study
summaries are also imported when present. Raw simulation draws are marked
`NOT_STORED` when absent. No distributions or timestamps are reconstructed.
Files with no distribution summary are skipped.

This archive is descriptive and research-only. Its presence does not establish
that the source was a prospective pregame forecast, leakage-safe, calibrated,
or suitable for fitting. Use source cutoff and execution evidence checks before
any downstream evaluation; keep `projection_ready=false`.
