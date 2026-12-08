# Simulation distribution archive

Run from the repository root:

```sh
python tools/sim_quantile_archive.py
```

The importer walks saved `runs/` and `research/` SIM V7, DOOE and case-study
JSON artifacts, reads one artifact at a time, and commits each source as a
checkpoint. The source SHA-256, source collection, and record index form the
idempotency key. `records`, `residual_records`, and `unconditional_records` are
archived separately, preserving residual distributions and unconditional
mixture summaries. Mixture weights are retained as JSON; a mapping is never
coerced to the scalar probability field. The SQLite archive is canonical;
gzip JSON and CSV are regenerated views. Re-running is safe and reports newly
inserted rows separately from total rows.

The checked-in point-in-time SQLite snapshot is gzip-compressed to keep the
review branch small. To resume adding sources, expand it first:

```sh
gzip -dk research/simulation_archive/quantiles.sqlite.gz
python tools/sim_quantile_archive.py
gzip -9 -f research/simulation_archive/quantiles.sqlite
```

The archive retains only source-serialized values. `median` is mapped to P50
when a source lacks an explicit `p50`; no other percentile is derived. It
includes p01/p05/p10/p25/p50/p75/p90/p95/p99 fields, with missing quantiles
kept null; means, standard deviations, trial counts, exact source line
probabilities, scenario, seed, source cutoff, code revision only when
explicitly present in the source, input checksum, calibration label, source
artifact checksum and the original record. Missing execution revisions remain
null; the archive builder's current revision is not used as a substitute.
Spatial, SIM MC/GR and DOOE case-study summaries are also imported when
present. Raw simulation draws are marked `NOT_STORED` when absent. No
distributions or timestamps are reconstructed. Files with no distribution
summary are skipped.

The validated 2026-12-02 rebuild contains 121,658 rows: 96,572 `records`
(including case-study summaries), 13,071 residual summaries and 12,015
unconditional summaries. The regenerated local compressed views were checked
against the SQLite row count; `PRAGMA integrity_check` returned `ok`. The
snapshot is reproducible from source artifacts with the command above; these
compressed bulk views are kept out of the code review PR.

This archive is descriptive and research-only. Its presence does not establish
that the source was a prospective pregame forecast, leakage-safe, calibrated,
or suitable for fitting. Use source cutoff and execution evidence checks before
any downstream evaluation; keep `projection_ready=false`.
