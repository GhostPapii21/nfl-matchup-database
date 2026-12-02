# Local-input research workflow

This is a standalone Python entry point that can be used as a Render cron command
without Cursor or GitHub Actions:

```sh
python -m research_workflow --season 2026 --week 13 --as-of 2026-12-02T12:00:00-05:00
```

It reads `pregame/packets/latest.json` and the selected packet JSON files already
present in the checkout. It does not make network requests. It checks packet game
identity, checks agreement with indexed kickoff when available, and rejects a
post-kickoff as-of, result-bearing packets, and sources newer than `--as-of`.
The kickoff check is against local evidence, not a live official schedule lookup. Each selected
game is processed independently; immutable attempt checkpoints are written under
`runs/research_workflow/<run-id>/`. A repeated completed run returns its immutable
result. An interrupted run can be resumed with the same inputs and `--resume`.
Use a persistent Render disk or external durable artifact store before relying on
checkpoints across cron instances; this command does not configure storage.

Supported stages are limited to existing packet-local adapters:

* `game_identity`
* `matchup_edges`
* `rain_adjustment`

The output explicitly records that no engine was invoked and leaves
`projection_ready=false`. Slate refresh, PBP/roster/snap/injury/transaction pulls,
QB/RB resolution, weather refresh, charting, shared personnel snapshots, SIM V7,
Spatial, DOOE, execution-evidence checks, quantile archives, and full readiness
manifests remain unimplemented. Missing or malformed packet/provenance inputs fail
closed; no missing metric is filled with zero.

The `--resume` flag is recorded as an explicit operator acknowledgement; stable
run IDs and checkpoints are always used. A checkpoint is append-only per attempt.
Errors use stable classifications such as `MISSING_LOCAL_INPUT`,
`SCHEMA_MISMATCH`, `AS_OF_VIOLATION`, `MODULE_EXCEPTION`, and
`CHECKPOINT_WRITE_FAILED`.


## Checkpoint safety and operating limits

The run ID pins the source bytes, code, cutoff and retry budget. Writers serialize
through one bounded file lock; `RUN_BUSY` is actionable by a later operator retry.
Completed result reuse checks the immutable attempts against the result summary.
Unknown or duplicate game IDs are refused before writing any game checkpoint.
The loader caps a JSON file at 16 MiB; game attempts are serial, with a maximum
configured budget of 10. Use `--resume` for your scheduled invocation to recover
after a process interruption with the same inputs. This does not imply retries
across workers on separate ephemeral disks, that stages have resource isolation,
or that remaining nonlocal stages are implemented.
