# Future-known ranking diagnostics (research only)

Reproduce with `git show 908cd0aaf9596e9d640774b628b7dafd2046c785:runs/matchup12/features_2026.parquet > /tmp/exact-features.parquet`, then `python oracle.py /tmp/exact-features.parquet rankings.csv.gz /tmp/oracle.json` (pandas and PyArrow). Verified CLI exit 0 and all six score/recovery/loss totals. Output includes exact hashes, join verification, weekly and positional breakdowns.

Against the deduplicated 31/60 baseline, actual targets gave 28/60 (18 recovered, 21 lost); carries 27 (13,17); sum 29 (14,16); position-native opportunities 31 (16,16); actual combined yards 55 (33,9); actual PPR 60 (39,10). None are prospective estimates or causal effects. All select from a retrospective universe conditioned on actual offensive snaps; original score breaks ties. No change to production, existing receipts, or readiness.
