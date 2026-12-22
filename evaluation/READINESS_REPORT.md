# Readiness report (report only)

Evaluated 2026-12-21T22:44:24+00:00 UTC by `python -m evaluation.readiness`. projection_ready on main: **False**. May flip: **False**. Nothing here changes a flag.

## Evidence boundary (derived live)

- Stamp: `2026-12-21T22:44:24+00:00` UTC. Counts only committed files on this tree (`derived_live=True`).
- Pristine holdout cited: **36** scored games, weeks **['10', '11', '12', '13', '14']** (revalidated from current LOCK/SCORE artifacts).
- Snapshot LOCKs on tree: **39** game ids, weeks **['10', '11', '12', '13', '14', '15']**.
- Week 12 packets: **16**; with LOCK: **15**; scored: **15**; pre-kickoff without LOCK: **0**; post-kickoff without LOCK (not retroactive): **1**.
- Open drafts / price freezes do **not** count (`price_freeze_dir_count=74`).
- Ceiling if all remaining pre-kickoff W12 packets lock+score: **36+0=36** (shortfall vs min games at ceiling: **0**; min_coverage={'games_scored': 30, 'weeks': 3}).
- Pristine requires: `snapshots/<game_id>/<lock>/LOCK.json scored under the frozen protocol (pre-kickoff, n=100000, code_dirty=false, asof_checks=PASS, intact file hashes, SCORE.json)`.
- Holdout coverage is current protocol-validated unique SCORED games from snapshots/*/*/LOCK.json and SCORE.json: 36 scored, weeks ['10', '11', '12', '13', '14']. Committed snapshot LOCKs cover weeks ['10', '11', '12', '13', '14', '15'] (39 game ids). Week 12 pregame packets on this tree: 16; with LOCK: 15; already scored: 15. Price-freeze directories and open draft PRs never count toward pristine coverage. 1 Week 12 packet(s) already past kickoff without a LOCK (2026_12_GB_LA) — cannot be added retroactively. No remaining pre-kickoff Week 12 packets without a LOCK on this tree. Ceiling 36 meets games_scored floor 30; week floor still checked separately. All readiness flags stay fail-closed.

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

## Market readiness

- **Full live** (Rico's rule, unchanged): 30+ real-price graded spots on unseen games, >= +3 pts over break-even, game-clustered 95% CI > 0, >= 4 weeks.
- **Pilot** (capped small-stake tier below full live sizing, added 2026-12-21): 30+ real-price graded spots on unseen games, >= +2 pts over break-even, game-clustered 90% CI > 0, >= 3 weeks.
- **Fail**: clears neither tier. Pilot never flips NFL-49 P3 or projection_ready; only full live counts there.
- Evidence binding: elected, scored pre-kickoff LOCK; approved books only (FanDuel, DraftKings, Pinnacle, BetMGM); quote verified pulled strictly before kickoff (a pull after the LOCK second is allowed); selection and price reproduced from the LOCK packet or the immutable pre-kickoff packet the grading row cites; result reproduced from the saved official ESPN final.

Unseen = week >= 10. Exact evidence exclusions: {'no_real_price': 20, 'result_not_reproduced_from_final': 319, 'push_or_unknown': 3825, 'duplicate_exact_wager': 20, 'unapproved_book': 1032, 'no_elected_scored_priced_lock': 2512}.
Loose price grading rows (research only, no gate credit): 4516. Exact evidence error: None.

| Market | Spots | Games | Hit | Mean BE | Edge (pts) | Game-clustered 90% CI (pts) | Game-clustered 95% CI (pts) | Weeks | Tier | Live |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 633 | 19 | 0.5008 | 0.54 | -3.92 | [-9.6, 2.17] | [-10.61, 3.35] | 10,11,12,14 | FAIL | no |
| prop:carries | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| prop:passing_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| prop:receiving_yards | 256 | 13 | 0.5352 | 0.531 | 0.41 | [-8.02, 8.64] | [-9.83, 10.07] | 11,12,14 | FAIL | no |
| prop:receptions | 236 | 13 | 0.4915 | 0.553 | -6.15 | [-15.3, 4.18] | [-16.82, 6.16] | 11,12,14 | FAIL | no |
| prop:rushing_yards | 95 | 12 | 0.4211 | 0.5304 | -10.93 | [-25.81, 2.24] | [-28.56, 4.53] | 11,12,14 | FAIL | no |
| team:moneyline | 12 | 11 | 0.5 | 0.6017 | -10.17 | [-30.88, 9.43] | [-34.79, 12.8] | 10,11,12,14 | FAIL | no |
| team:spread | 22 | 15 | 0.6364 | 0.5211 | 11.53 | [1.97, 23.05] | [0.09, 26.23] | 10,11,12,14 | FAIL | no |
| team:total | 12 | 10 | 0.3333 | 0.5242 | -19.09 | [-35.78, -2.44] | [-42.71, 1.92] | 10,11,14 | FAIL | no |
