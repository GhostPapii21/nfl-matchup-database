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
Use an external durable artifact store before relying on checkpoints across
Render cron instances. [Render cron jobs cannot mount persistent disks](https://render.com/docs/cronjobs).
On a disk-capable worker, pass its persistent mount as `--out`. This command
does not configure a store or sync artifacts to one.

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

The `--resume` flag acts as an explicit operator acknowledgement; stable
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


## Verified local replay and remaining orchestration work

Run the offline stage after selecting a reviewed checkout and a durable output
directory:

```sh
python -m research_workflow --season 2026 --week 13 \
  --as-of 2026-12-02T18:00:00Z --resume --out /path/to/durable/artifacts
```

The command only verifies the packet's schedule fields and temporal ordering.
It cannot prove a live source is still fresh or that the local index is the
complete official slate. Before scheduling an end-to-end job, connect verified
schedule and feed refresh, canonical personnel and opportunity snapshots, and
isolated engine commands; require research-only stage receipts with content
hashes before archive or dashboard writes. Cross-instance recovery also requires
durable, atomically published artifacts, not a local file lock. Neither this
workflow nor a successful offline run authorizes deployment or production use.

## Opt-in local engine adapter

The packet-only command above never launches an engine. After the reviewed
engine checkout exposes SIM V7's `--as-of` and `--personnel`, a separate command
can run one pinned game's explicit scenario locally:

```sh
python -m research_workflow.engine_adapter --execute-local-engines \
  --engine-root /path/to/clean-reviewed-engine-checkout --revision "$ENGINE_SHA" \
  --game-id 2026_13_KC_LA --cutoff 2026-12-03 \
  --as-of 2026-12-02T21:52:00Z --kickoff-utc 2026-12-04T01:15:00Z \
  --board-sha256 "$BOARD_SHA256" --personnel /path/to/pinned-scenario.json \
  --personnel-sha256 "$PERSONNEL_SHA256" --out /path/to/durable/artifacts
```

Supply a kickoff already independently verified, a clean engine commit, and one
explicit and evidenced player scenario. The older engine CLI on PR #197 alone
does not meet the contract and is refused. The adapter checks the exact checkout
and local input hashes, calls the real canonical SIM V7, Spatial and DOOE
commands as separate serial subprocesses with a deadline and one numerical
thread, and resumes only hash-verified committed stages. SIM V7 requires 100,000
accepted trials in each primary MC/GR cell. Spatial and DOOE validate 100,000
trials in their own output and the exact frozen SIM V7 artifact. Bias recalibration
is listed separately from independent simulation methods. The adapter verifies
workload binding and explicit player exclusions; it never manufactures missing
outputs or publishes a dashboard. It has no independent live publisher check,
automatic scheduling, cross-service storage or hard memory ceiling.

Tests simulate failures and fixture outputs to test the acceptance checks; they
do not stand in for real simulation runs.
