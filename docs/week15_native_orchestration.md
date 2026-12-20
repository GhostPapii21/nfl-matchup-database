# Week 15 native engine research runner

Run from an exact, clean source checkout. The output directory must be outside
that checkout, must contain no directory for the requested game yet, and
must have sufficient scratch space. Example for a bounded research smoke:

```sh
python -m tools.week15_native_sim --game 2026_15_BAL_PIT --cutoff 2026-12-20 \
  --forecast-at 2026-12-20T13:00:00Z --n 300 --out /tmp/native-week15
```

The input must be the existing native board and authenticated captured Week 15
NFL schedule; the forecast cutoff cannot be after kickoff or in the future.
SIM V7 computes its native receipt. Distinct downstream CLI commands may run
only after the frozen exact bytes and same-game lesson recall verify and MC/GR
primary evidence is complete. Missing calibration is reported independently;
Bias is not an independent method. There is no fabricated fallback.

`<out>/<gid>/native_receipt.json` retains per-stage status, native artifact
path relative to `<out>`, artifact SHA-256, recall ID, and native SIM V7
primary-cell acceptance evidence. Full acceptance additionally requires the
native literal EXECUTED result for 9 exact 100,000-trial SIM V7 cells and all
three native artifact verifications before real kickoff. Smoke success is
never full acceptance. Model outputs and status are always research-only.
This runner does not attest sportsbook freshness or official inactive status.

For a hosted research worker that uses the existing durable-state restore
script before modeling, pass `--allow-restored-state`. Only explicitly scoped
state paths may differ from Git; record their byte hashes before the first
launch and reject drift around every native stage. Source code, schedule and
board changes still cause refusal. This opt-in does not attest the external
storage or imply that an inactive report was consumed by the native board.
