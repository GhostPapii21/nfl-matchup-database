# NFL V7.3 single-trigger game-day orchestra (2026-11-29)

**Canonical entrypoint:** `bash tools/run_sunday_v72_scheduled.sh`.

**One trigger runs the entire research slate.** The existing Render cron
`crn-dc5kqbt6e07s73b58tm0` is configured at `0 13 29 11 *` (November 29,
2026 at 08:00 US Eastern). GitHub Actions is not used. There must not be a
second duplicate Sunday research cron. The separate noon market-price
collector `crn-dc5vu9kipgvc73bb7im0` is a **data source capture**, not a
second NFL model run, and does not certify closing-line value.

## Stages

1. Run regression tests and deterministic NO–CIN smoke simulation.
2. Refresh game-specific National Weather Service context.
3. Attempt up-to-date Sharp public scouting import. Missing status must
   stay visible and cannot be silently substituted from older seasons.
4. Attempt FanDuel and DraftKings quote refresh, preserve original timestamps.
   An error or rejected provider means stale/unavailable, NOT fresh odds.
5. Capture timestamped market snapshots and attempt optional PostgreSQL
   append-only persistence. A missing DB secret yields NOT_CONFIGURED.
6. Run `python -m engines.sim_v7.cli run --slate 2026-11-29` for every
   game, executing all three methods, four cells per method, with default
   `V72_N=100000` accepted trials per cell.
7. Per game, the CLI invokes: named QB starter validation; defense and
   opportunity; weather and matchup; Sharp/NGS/PFF source checks; NGS
   receiver aDOT/separation and unassigned defender candidates;
   quarterback hit-target destinations; actual per-play FTN blitz and
   charted CHK checkdown destinations; sportsbook line comparisons;
   historical home/favorite/spread rates; and probability calibration
   eligibility checks.
8. `tools.finalize_sunday_orchestra` emits a single slate manifest, with
   an execution receipt for **every** game and **every one of 14 modules**.
   `tools.verify_v72_slate` independently checks trial counts, starter
   IDs, all module invocations, filenames, and source-cutoff integrity.
9. `tools.audit_missing_feeds` logs missing or stale sources in the
   full research package, never calling an unavailable proprietary feed
   complete.

## Execution receipts and status

The **same trigger** generates `orchestra_manifest.json`,
`verification.json`, `missing_feeds.json`, `weather_refresh.json`,
`book_refresh.json`, `market_snapshot.json` and
`market_storage.json`, plus per-game `sim_v7.json`,
`matchup.md`, and bookmaker-research receipts.

`ALL_MODULES_TRIGGERED` means the module executed or explicitly checked
for its source. `EXECUTED_WITH_SOURCE_GAPS` means the module was attempted
and truthfully found incomplete data. `FAILED_MODULE_OMISSION` or
`FAILED_MISSING_GAME_OUTPUT` must cause a non-zero exit. A missing game
must never be reinterpreted as a passing count-only response.

**Research-only rules:** `projection_ready=false`; no certified live
betting edge or probability calibration without independent holdout
outcomes. Actual pressure and receiver/defender man/zone assignments still
require a licensed and verified play-level source. FTN `n_blitzers`
and `read_thrown=CHK` are verified separately from quarterback hits.

**Noon price locking** is sourced separately. Six-hour-old pregame odds
may be retained under the user-defined age policy only with bookmaker and
original source timestamps; they are not a verified closing price.

## How to reproduce the full trigger

```bash
V72_FORCE=1 V72_N=2000 V72_OUT=/tmp/nfl-orchestra-rehearsal \
  bash tools/run_sunday_v72_scheduled.sh
```

The scheduled research run omits `V72_FORCE` and defaults to 100000 trials
per cell. To verify an existing output without re-running the simulator:

```bash
python -m tools.finalize_sunday_orchestra --dir /tmp/nfl-orchestra-rehearsal/out \
  --games 2026_12_NO_CIN 2026_12_SEA_SF --out /tmp/sample_orchestra_manifest.json
python -m tools.verify_v72_slate --dir /tmp/nfl-orchestra-rehearsal/out \
  --games 2026_12_NO_CIN 2026_12_SEA_SF --n 2000 \
  --summary /tmp/sample_verification.json
```

Replace the two sample game IDs above with all slate game IDs for a full
slate check. Do not claim a full-slate result from an abbreviated command.

## Starter identity repair

The historical roster can have several people named Josh Johnson
(quarterback, running back, receiver, defensive back), so `data.team_context`
requires exact full name **and QB position**. The 2026-11-29 Patriots board
was corrected to named starter Tommy DeVito after injury status and the
Patriots' own preview showed Drake Maye OUT. Both starter updates are
traceable in Git history, and mismatch is a fail-closed verification error.
