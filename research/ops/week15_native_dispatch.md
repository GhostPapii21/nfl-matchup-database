# Week 15 guarded native research dispatch

The existing Render learning cron will not launch simulations without
`GHOST6_NATIVE_PLAN`, `GHOST6_NATIVE_PLAN_SHA256`, and `GHOST6_NATIVE_OUT`.
The last path is a new, external, retained per-run directory. Do not point
it at a checkout, learning-state branch, or a previously used run. Verify
actual durable publication independently; a local Render file is not
evidence it survived the job. A missing plan is reported as NOT_CONFIGURED.

Plan interface (illustrative values, not live evidence):

```json
{
  "schema": "ghost6-week15-native-plan/1",
  "stage": "pregame_research",
  "games": [{
    "game": "2026_15_BAL_PIT",
    "kickoff_utc": "2026-12-20T18:00:00Z",
    "forecast_at": "2026-12-20T17:00:00Z",
    "cutoff": "2026-12-20",
    "board_sha256": "<SHA-256 of reviewed board bytes>",
    "n": 300,
    "timeout_seconds": 600,
    "restore_overlay": true
  }]
}
```

`restore_overlay` allows the native launcher to read its explicitly allowed,
hash-pinned durable learning overlay. The runner still refuses changes to
tracked source or schedule. Use 1–1,000 trials for an explicit smoke,
or 100,000 for acceptance. The dispatcher checks each game again after
prior games and isolates refusals. It is serial and bounds each game with
GNU timeout, including child engine processes. Size the run against the
remaining kickoff window and existing Render limits; do not start a full
slate on the basis of a smoke duration alone.

The native CLI checks the exact scheduled start, cutoff and recall. For an
explicit `postinactive_research` plan see
[the official inactive bridge](../../personnel/OFFICIAL_INACTIVES_BRIDGE.md).
It needs an independently verified both-club Phase 15 record and a
same-game canonical roster envelope with separate SHA-256 pins. The plan
does not fetch or manufacture those inputs. The frozen SIM output is
checked for every official inactive GSIS ID and the applied roster
fingerprint before Spatial or DOOE can consume it. This path passed
offline handoff tests; it is not live acceptance.

Keep rendered statuses separate: explicit not configured, refusal, execution,
full acceptance, and production readiness. Bias remains a recalibration
layer; the run reports its refusal separately. Do not turn a failed or
low-trial smoke into an accepted cell, or send a search price as a live book
quote with verified publisher time.

With `NATIVE_ARCHIVE_ENABLE=1` and the service's existing authorized token,
the plan invokes the append-only transport against the separate
`data/native-run-archive` branch. Check the exact returned archive commit 
and manifest SHA; no force pushes or retries on concurrent writes. Logs,
credentials and learning-state are excluded. If the archive was requested
but delivery fails, the plan does not exit successfully.

The separate diagnostic marks true convergence untested without independent
seed replications. It records same-script MC versus GR mean-total disagreement,
accepted counts and approximate sampling error. Spatial or DOOE variants
aren't silently mapped to those script labels.
