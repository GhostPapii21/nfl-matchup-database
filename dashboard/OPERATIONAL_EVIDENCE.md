# Ghost6 operational evidence panel

The existing game board now displays evidence status separately from projection
values. A generated board, source response, and successful cron are not
simulation acceptance. This panel cannot enable production or change weights.

Point the board build at an append-only run directory with
`GHOST6_OPERATIONAL_EVIDENCE_DIR`. For a standalone read:

```sh
python -m dashboard.operational_status --game 2026_15_BAL_PIT --evidence-dir RUN_DIR
```

Use one canonical game-ID directory per game:

- `native_receipt.json`: native launcher receipt with game/kickoff/cutoff, per
  family artifact paths and full-file SHA-256 hashes, and native acceptance
  details. Artifact paths must be files within this game directory. The board
  refuses late clocks and missing/changed artifacts. Smoke runs do not qualify
  as 100,000-trial acceptance. Calibrated Bias, if valid, is reported as
  recalibration and not as an independent simulation family.
- `market_audit.json`: one per-game object returned by
  `tools/market_coverage_audit.mjs`. Collected labels are shown even when no
  direct quote timestamp or authenticated source bytes exist. The current
  market collector does not independently verify source bytes, so its offers
  remain unverified in the panel. Missing rows are not modeled quotes.
- `intelligence_receipt.json`: optional evidence envelope for a machine-readable
  research artifact, with game_id, as_of_utc, kickoff_utc, research_only=true
  and a relative path and SHA-256. The referenced JSON must identify the same
  game. Do not create this envelope for a narrative alone, retrospective
  feature reconstruction, or unresolved source timestamps. No intelligence
  modules or weights are changed by this reader.

The panel is a read-only view of separately produced receipts, not a
publisher, scheduler, or trust root. Publication authorization and final
inactive evidence must still be checked by the native launcher.
