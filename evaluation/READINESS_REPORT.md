# Readiness report (report only)

Evaluated 2026-12-23T23:41:32+00:00 UTC by `python -m evaluation.readiness`. projection_ready on main: **False**. May flip: **False**. Nothing here changes a flag.

## Evidence boundary (derived live)

- Stamp: `2026-12-23T23:41:32+00:00` UTC. Counts only committed files on this tree (`derived_live=True`).
- Pristine holdout cited: **40** scored games, weeks **['10', '11', '12', '13', '14', '15']** (revalidated from current LOCK/SCORE artifacts).
- Snapshot LOCKs on tree: **40** game ids, weeks **['10', '11', '12', '13', '14', '15']**.
- Week 12 packets: **16**; with LOCK: **15**; scored: **15**; pre-kickoff without LOCK: **0**; post-kickoff without LOCK (not retroactive): **1**.
- Open drafts / price freezes do **not** count (`price_freeze_dir_count=90`).
- Ceiling if all remaining pre-kickoff W12 packets lock+score: **40+0=40** (shortfall vs min games at ceiling: **0**; min_coverage={'games_scored': 30, 'weeks': 3}).
- Pristine requires: `snapshots/<game_id>/<lock>/LOCK.json scored under the frozen protocol (pre-kickoff, n=100000, code_dirty=false, asof_checks=PASS, intact file hashes, SCORE.json)`.
- Holdout coverage is current protocol-validated unique SCORED games from snapshots/*/*/LOCK.json and SCORE.json: 40 scored, weeks ['10', '11', '12', '13', '14', '15']. Committed snapshot LOCKs cover weeks ['10', '11', '12', '13', '14', '15'] (40 game ids). Week 12 pregame packets on this tree: 16; with LOCK: 15; already scored: 15. Price-freeze directories and open draft PRs never count toward pristine coverage. 1 Week 12 packet(s) already past kickoff without a LOCK (2026_12_GB_LA) — cannot be added retroactively. No remaining pre-kickoff Week 12 packets without a LOCK on this tree. Ceiling 40 meets games_scored floor 30; week floor still checked separately. All readiness flags stay fail-closed.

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

Unseen = week >= 10. Exact selected-lock exclusions: {'no_real_price': 96, 'no_elected_scored_priced_lock': 3347, 'push_or_unknown': 6190, 'packet_not_bound_to_elected_lock': 407, 'result_not_reproduced_from_final': 22, 'duplicate_exact_wager': 13, 'unverified_pregame_timing': 2926}.
Loose price grading rows (research only, no gate credit): 7409. Exact evidence error: None.

| Market | Spots | Games | Hit | Mean BE | Edge (pts) | Game-clustered 95% CI (pts) | Weeks | Live |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 694 | 7 | 0.4769 | 0.5414 | -6.45 | [-15.29, 3.16] | 11,12 | no |
| prop:carries | 0 | 0 | unknown | unknown | unknown | unknown | - | no |
| prop:passing_yards | 0 | 0 | unknown | unknown | unknown | unknown | - | no |
| prop:receiving_yards | 313 | 7 | 0.5272 | 0.5368 | -0.96 | [-12.56, 8.98] | 11,12 | no |
| prop:receptions | 225 | 7 | 0.44 | 0.5432 | -10.32 | [-22.32, 2.49] | 11,12 | no |
| prop:rushing_yards | 127 | 7 | 0.4016 | 0.5435 | -14.19 | [-32.26, 2.7] | 11,12 | no |
| team:moneyline | 9 | 7 | 0.6667 | 0.6644 | 0.23 | [-19.73, 16.75] | 11,12 | no |
| team:spread | 10 | 7 | 0.6 | 0.5275 | 7.25 | [-12.28, 33.56] | 11,12 | no |
| team:total | 10 | 7 | 0.4 | 0.5246 | -12.46 | [-37.85, 7.7] | 11,12 | no |
