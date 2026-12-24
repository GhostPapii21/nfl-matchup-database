# Readiness report (report only)

Evaluated 2026-12-24T13:31:37+00:00 UTC by `python -m evaluation.readiness`. projection_ready on main: **False**. May flip: **False**. Nothing here changes a flag.

## Evidence boundary (derived live)

- Stamp: `2026-12-24T13:31:37+00:00` UTC. Counts only committed files on this tree (`derived_live=True`).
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
| NFL-49 P3 calibration evidence | FAIL | calibration_fitted_claim=False (known_flags/KNOWN_LIMITATIONS.json); no fitted calibration (NFL-45); no market meets Rico's market-readiness rule on frozen SIM V7 forecasts (see market table) |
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
- What is graded: SIM V7's own picks, from snapshots frozen 60 to 90 minutes before kickoff after both official inactive lists and committed before kickoff. One spot per game, market and player. Prices: FanDuel, DraftKings, Pinnacle and BetMGM, from the snapshot. Results: saved official ESPN finals.

Snapshots stored: **0**. Games that count: **0**. Stored but not counted: none. Waiting for a final: 0. Played since the first counted snapshot without one of their own: none. Picks with an unproven result: 0. Other exclusions: none.
Blocked: no. Unseen = week >= 10.

| Market | Spots | Games | Hit | Mean BE | Edge (pts) | Game-clustered 90% CI (pts) | Game-clustered 95% CI (pts) | Weeks | Tier | Live |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:receiving_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:receptions | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:rushing_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:rush_rec_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:passing_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:total | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:spread | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:receiving_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:receptions | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:rushing_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:rush_rec_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:passing_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:total | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| alt:spread | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |
| main:moneyline | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | FAIL | no |

### Frozen SIM V7 projection accuracy

The 80% and 90% ranges should hold at least 75% and 85% of results. CRPS and the last-5, last-10 and season baselines are unknown: a snapshot stores percentiles and one packet baseline.

| Market | Results | Games | MAE | In 80% range | In 90% range | MAE minus packet baseline, 95% CI |
| --- | --- | --- | --- | --- | --- | --- |
| receiving_yards | 0 | 0 | unknown | unknown | unknown | unknown |
| receptions | 0 | 0 | unknown | unknown | unknown | unknown |
| rushing_yards | 0 | 0 | unknown | unknown | unknown | unknown |
| rush_rec_yards | 0 | 0 | unknown | unknown | unknown | unknown |
| passing_yards | 0 | 0 | unknown | unknown | unknown | unknown |

## Packet baseline (reference only, no readiness credit)

How the packet's baseline side did on listed lines. This is not SIM V7 and says nothing for or against it.
Exclusions: {'no_real_price': 96, 'result_not_reproduced_from_final': 78, 'push_or_unknown': 6190, 'duplicate_exact_wager': 41, 'unapproved_book': 2151, 'no_elected_scored_priced_lock': 3296, 'cited_packet_committed_after_kickoff': 178}. Loose rows not joined to a lock: 7409. Evidence error: None.

| Market | Spots | Games | Hit | Mean BE | Edge (pts) | Game-clustered 90% CI (pts) | Game-clustered 95% CI (pts) | Weeks | Tier | Live |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 1665 | 36 | 0.4925 | 0.5362 | -4.37 | [-8.16, -0.52] | [-8.88, 0.19] | 10,11,12,13,14,15 | REFERENCE ONLY | no |
| prop:carries | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | REFERENCE ONLY | no |
| prop:passing_yards | 0 | 0 | unknown | unknown | unknown | unknown | unknown | - | REFERENCE ONLY | no |
| prop:receiving_yards | 667 | 35 | 0.4948 | 0.5311 | -3.64 | [-9.39, 2.02] | [-10.52, 3.1] | 11,12,13,14,15 | REFERENCE ONLY | no |
| prop:receptions | 608 | 35 | 0.4819 | 0.5455 | -6.36 | [-11.62, -0.85] | [-12.52, 0.2] | 11,12,13,14,15 | REFERENCE ONLY | no |
| prop:rushing_yards | 315 | 35 | 0.5016 | 0.5301 | -2.85 | [-11.23, 5.43] | [-12.79, 7.0] | 11,12,13,14,15 | REFERENCE ONLY | no |
| team:moneyline | 24 | 22 | 0.5417 | 0.555 | -1.33 | [-15.98, 13.22] | [-18.71, 15.94] | 10,11,12,13,14,15 | REFERENCE ONLY | no |
| team:spread | 33 | 26 | 0.5455 | 0.5195 | 2.6 | [-8.11, 13.7] | [-10.31, 15.85] | 10,11,12,13,14,15 | REFERENCE ONLY | no |
| team:total | 18 | 16 | 0.4444 | 0.5217 | -7.73 | [-24.37, 9.07] | [-28.4, 12.54] | 10,11,12,13,14,15 | REFERENCE ONLY | no |
