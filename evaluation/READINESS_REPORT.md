# Readiness report (report only)

Evaluated 2026-12-03T17:28:22+00:00 UTC by `python -m evaluation.readiness`. projection_ready on main: **False**. May flip: **False**. Nothing here changes a flag.

## Evidence boundary (derived live)

- Stamp: `2026-12-03T17:28:22+00:00` UTC. Counts only committed files on this tree (`derived_live=True`).
- Pristine holdout cited: **19** scored games, weeks **['10', '11', '12']** (revalidated from current LOCK/SCORE artifacts).
- Snapshot LOCKs on tree: **19** game ids, weeks **['10', '11', '12']**.
- Week 12 packets: **16**; with LOCK: **5**; scored: **5**; pre-kickoff without LOCK: **0**; post-kickoff without LOCK (not retroactive): **11**.
- Open drafts / price freezes do **not** count (`price_freeze_dir_count=43`).
- Ceiling if all remaining pre-kickoff W12 packets lock+score: **19+0=19** (shortfall vs min games at ceiling: **11**; min_coverage={'games_scored': 30, 'weeks': 3}).
- Pristine requires: `snapshots/<game_id>/<lock>/LOCK.json scored under the frozen protocol (pre-kickoff, n=100000, code_dirty=false, asof_checks=PASS, intact file hashes, SCORE.json)`.
- Holdout coverage is current protocol-validated unique SCORED games from snapshots/*/*/LOCK.json and SCORE.json: 19 scored, weeks ['10', '11', '12']. Committed snapshot LOCKs cover weeks ['10', '11', '12'] (19 game ids). Week 12 pregame packets on this tree: 16; with LOCK: 5; already scored: 5. Price-freeze directories and open draft PRs never count toward pristine coverage. 11 Week 12 packet(s) already past kickoff without a LOCK (2026_12_ATL_MIN, 2026_12_BAL_HOU, 2026_12_CHI_DET, 2026_12_GB_LA, 2026_12_NO_CIN, 2026_12_NYG_IND, 2026_12_NYJ_MIA, 2026_12_PHI_DAL, 2026_12_SEA_SF, 2026_12_TEN_JAX, 2026_12_WAS_ARI) — cannot be added retroactively. No remaining pre-kickoff Week 12 packets without a LOCK on this tree. Even at that ceiling, shortfall vs min_coverage {'games_scored': 30, 'weeks': 3} is 11 game(s) — later-week eligible LOCKs (e.g. Week 13+) are still required. All readiness flags stay fail-closed.

## NFL-49: FAIL

| Pillar | Result | Evidence / blockers |
| --- | --- | --- |
| NFL-49 P1 source freshness/completeness | PASS | Phase15='AUTO' (known_flags/KNOWN_LIMITATIONS.json); quotes='FREE_FEED_ACCEPTED' (known_flags/KNOWN_LIMITATIONS.json); per-game freshness is checked live by pipeline/freshness.py (publisher as-of time, NFL-56) |
| NFL-49 P2 integrated sim accounting | PASS | entrypoint_enforced=True (known_flags/KNOWN_LIMITATIONS.json); NFL-43 review: ACCEPTED by Ghost6 for SEMANTICS_BOUNDS.md sha256 975e84cc... at 32b9b92 (Nov 12 ~3:05 PM ; still unsupported (bounded, enforced): ['kick-play fouls', 'joint_producer penalties/return yards', 'blocked kicks/onside/fakes']; SHARED_ACCOUNTING: core/possession_engine_v0/shared_accounting.py; contaminated validator superseded by core/possession_engine_v0/runs/dal_ind_invariance_decontam_2026-11-06/validate.py |
| NFL-49 P3 calibration evidence | FAIL | calibration_fitted_claim=False (known_flags/KNOWN_LIMITATIONS.json); no fitted calibration (NFL-45); no market meets Rico's market-readiness rule (see market table) |
| NFL-49 P4 end-to-end acceptance | FAIL | full_integration_acceptance=False (known_flags/KNOWN_LIMITATIONS.json); production_validated=False (known_flags/KNOWN_LIMITATIONS.json); live protocol-validated pristine coverage games=19, weeks=['10', '11', '12'], validation_error=None vs min {'games_scored': 30, 'weeks': 3} (snapshots/*/LOCK.json + SCORE.json); pristine_protocol_complete=False (known_flags/KNOWN_LIMITATIONS.json) |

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

Unseen = week >= 10. Excluded rows: {'push_or_unknown': 1338, 'no_real_price': 20, 'price_after_kickoff': 0, 'seen_week': 0}.

| Market | Spots | Hit | Mean BE | Edge (pts) | 95% CI (pts) | Weeks | Live |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 1459 | 0.4784 | 0.5423 | -6.39 | [-8.93, -3.82] | 10,11,12 | no |
| prop:carries | 3 | 0.0 | 0.5384 | -53.84 | [-54.55, -53.27] | 10 | no |
| prop:passing_yards | 4 | 0.5 | 0.5289 | -2.89 | [-52.94, 47.17] | 10 | no |
| prop:receiving_yards | 605 | 0.4843 | 0.5386 | -5.43 | [-9.36, -1.39] | 10,11,12 | no |
| prop:receptions | 452 | 0.4912 | 0.543 | -5.19 | [-9.67, -0.67] | 10,11,12 | no |
| prop:rushing_yards | 307 | 0.4332 | 0.5398 | -10.66 | [-16.16, -5.14] | 10,11,12 | no |
| team:moneyline | 30 | 0.6 | 0.6694 | -6.94 | [-23.95, 9.88] | 10,11,12 | no |
| team:spread | 28 | 0.6429 | 0.5222 | 12.07 | [-6.01, 29.92] | 10,11,12 | no |
| team:total | 30 | 0.4 | 0.5246 | -12.46 | [-29.14, 4.3] | 10,11,12 | no |
