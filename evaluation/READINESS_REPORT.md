# Readiness report (report only)

Evaluated 2026-12-10T02:32:15+00:00 UTC by `python -m evaluation.readiness`. projection_ready on main: **False**. May flip: **False**. Nothing here changes a flag.

## Evidence boundary (derived live)

- Stamp: `2026-12-10T02:32:15+00:00` UTC. Counts only committed files on this tree (`derived_live=True`).
- Pristine holdout cited: **31** scored games, weeks **['10', '11', '12', '13']** (revalidated from current LOCK/SCORE artifacts).
- Snapshot LOCKs on tree: **31** game ids, weeks **['10', '11', '12', '13']**.
- Week 12 packets: **16**; with LOCK: **15**; scored: **15**; pre-kickoff without LOCK: **0**; post-kickoff without LOCK (not retroactive): **1**.
- Open drafts / price freezes do **not** count (`price_freeze_dir_count=58`).
- Ceiling if all remaining pre-kickoff W12 packets lock+score: **31+0=31** (shortfall vs min games at ceiling: **0**; min_coverage={'games_scored': 30, 'weeks': 3}).
- Pristine requires: `snapshots/<game_id>/<lock>/LOCK.json scored under the frozen protocol (pre-kickoff, n=100000, code_dirty=false, asof_checks=PASS, intact file hashes, SCORE.json)`.
- Holdout coverage is current protocol-validated unique SCORED games from snapshots/*/*/LOCK.json and SCORE.json: 31 scored, weeks ['10', '11', '12', '13']. Committed snapshot LOCKs cover weeks ['10', '11', '12', '13'] (31 game ids). Week 12 pregame packets on this tree: 16; with LOCK: 15; already scored: 15. Price-freeze directories and open draft PRs never count toward pristine coverage. 1 Week 12 packet(s) already past kickoff without a LOCK (2026_12_GB_LA) — cannot be added retroactively. No remaining pre-kickoff Week 12 packets without a LOCK on this tree. Ceiling 31 meets games_scored floor 30; week floor still checked separately. All readiness flags stay fail-closed.

## NFL-49: FAIL

| Pillar | Result | Evidence / blockers |
| --- | --- | --- |
| NFL-49 P1 source freshness/completeness | PASS | Phase15='AUTO' (known_flags/KNOWN_LIMITATIONS.json); quotes='FREE_FEED_ACCEPTED' (known_flags/KNOWN_LIMITATIONS.json); per-game freshness is checked live by pipeline/freshness.py (publisher as-of time, NFL-56) |
| NFL-49 P2 integrated sim accounting | PASS | entrypoint_enforced=True (known_flags/KNOWN_LIMITATIONS.json); NFL-43 review: ACCEPTED by Ghost6 for SEMANTICS_BOUNDS.md sha256 975e84cc... at 32b9b92 (Nov 12 ~3:05 PM ; still unsupported (bounded, enforced): ['kick-play fouls', 'joint_producer penalties/return yards', 'blocked kicks/onside/fakes']; SHARED_ACCOUNTING: core/possession_engine_v0/shared_accounting.py; contaminated validator superseded by core/possession_engine_v0/runs/dal_ind_invariance_decontam_2026-11-06/validate.py |
| NFL-49 P3 calibration evidence | FAIL | calibration_fitted_claim=False (known_flags/KNOWN_LIMITATIONS.json); no fitted calibration (NFL-45); no market meets Rico's market-readiness rule (see market table) |
| NFL-49 P4 end-to-end acceptance | FAIL | full_integration_acceptance=False (known_flags/KNOWN_LIMITATIONS.json); production_validated=False (known_flags/KNOWN_LIMITATIONS.json); pristine_protocol_complete=False (known_flags/KNOWN_LIMITATIONS.json) |

## NFL-56: PASS

| Criterion | Result | Evidence | Note |
| --- | --- | --- | --- |
| 1 runnable phase workflows with explicit MISSING/NOT_YET | PASS | pipeline/phases.py statuses; .github/workflows/nfl-gameday-gate.yml runs python -m pipeline.window | pipeline/workflow_to_install/nfl-source-of-truth.yml is still not installed (workflow changes need Rico) |
| 2 news/weather adapters documented with freshness windows | PASS | docs/DATA_FRESHNESS.md (windows) + pipeline/freshness.py POLICY |  |
| 2b freshness dated by publisher as-of time | PASS | pipeline/freshness.py + pipeline/source_asof.py |  |
| 3 100k entrypoint exists and fails closed | PASS | pipeline/sim100k.py (no override; G0-G7 gates) |  |
| 4 routine bootstrap without continuous sessions | PASS | workflow_dispatch on nfl-gameday-gate.yml / nfl-pregame-packets.yml, dispatched by external cron-job.org jobs (not verifiable from the repo; last verified dispatch run 44943361282 on main, success) |  |
| 5 README distinguishes goal vs current readiness | PASS | README.md 'Projection pipeline: goal vs current status (NFL-56)' |  |

## Market readiness (Rico's rule: 30+ real-price graded spots on unseen games, >= +3 pts over break-even, CI > 0, >= 4 weeks)

Unseen = week >= 10. Excluded rows: {'push_or_unknown': 1585, 'no_real_price': 20, 'price_after_kickoff': 0, 'seen_week': 0}.

| Market | Spots | Hit | Mean BE | Edge (pts) | 95% CI (pts) | Weeks | Live |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 1680 | 0.478 | 0.5438 | -6.59 | [-8.93, -4.2] | 10,11,12,13 | no |
| prop:carries | 3 | 0.0 | 0.5384 | -53.84 | [-54.55, -53.27] | 10 | no |
| prop:passing_yards | 4 | 0.5 | 0.5289 | -2.89 | [-52.94, 47.17] | 10 | no |
| prop:receiving_yards | 696 | 0.4741 | 0.5381 | -6.4 | [-10.03, -2.75] | 10,11,12,13 | no |
| prop:receptions | 522 | 0.5211 | 0.5496 | -2.85 | [-7.01, 1.31] | 10,11,12,13 | no |
| prop:rushing_yards | 355 | 0.4169 | 0.5405 | -12.36 | [-17.51, -7.17] | 10,11,12,13 | no |
| team:moneyline | 34 | 0.5588 | 0.6498 | -9.1 | [-24.54, 6.66] | 10,11,12,13 | no |
| team:spread | 32 | 0.5625 | 0.5224 | 4.01 | [-14.51, 20.03] | 10,11,12,13 | no |
| team:total | 34 | 0.4118 | 0.5237 | -11.2 | [-26.06, 6.28] | 10,11,12,13 | no |
