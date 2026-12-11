# Week 14 recall repair and execution report

Date: 2026-12-11  
PR: [#269](https://github.com/GhostPapii21/nfl-matchup-database/pull/269)  
Repair workflow: [run 48823769967](https://github.com/GhostPapii21/nfl-matchup-database/actions/runs/48823769967)  
Workflow head: `2028a73e94947d980f11f2efe9a9f4f3c6b9aac5`  
Forecast cutoff: `2026-12-11T15:51:00Z`  
Kickoff authority: cutoff-validated captured NFL schedule

## Recall blocker

Run 48818766773 failed only for `2026_14_TEN_DET`. The CLI reached `receipt_for_board`; kickoff resolution read only `board.weather.kickoff_utc`. The indoor TEN–DET board has no weather kickoff field, so it raised the misleading `mandatory pregame lesson recall missing` before loading the ledger. The exact checkout had the game board and official schedule capture, and LFS fetch succeeded.

The repair resolves operational kickoff from the official schedule packet, requires a successful pregame capture with `as_of` and `retrieved_utc` no later than the forecast cutoff, and rejects malformed, unavailable, future-dated or board-conflicting schedule evidence. Receipt generation still reads the persistent ledger; it does not fabricate a receipt or lesson. The CLI now supplies its repository root.

## Verification

Local command:

```sh
/private/tmp/nfl-intel-venv/bin/python -m pytest -q engines/sim_v7/tests/test_lesson_gate.py engines/sim_v7/tests/test_lesson_draw.py
```

Result: **5 passed**. Python compilation and `git diff --check` passed on the isolated worktree at `8360d15c86897302643337bc2ac7b8248627a445`; the changed engine and data-layer blobs matched PR #269. The local TEN–DET board blob differed from the PR board, so its local simulation is diagnostic only.

## Repaired native run

Run 48823769967 completed all nine matrix jobs successfully. For every game, the native CLI log reports MC and GR each accepted 100,000 trials in `favorite_controls`, `competitive`, and `underdog_chases`. Each also reports a separate residual bucket of 100,000; it is not one of the three requested named scripts. “Raw” below is the CLI's logged raw draw count, not accepted count.

| Game | MC raw | GR raw | Records | Actions artifact |
|---|---:|---:|---:|---|
| 2026_14_ATL_CLE | 900,000 | 1,200,000 | 1,180 | `breakout-2026_14_ATL_CLE` |
| 2026_14_DEN_NYJ | 1,100,000 | 1,200,000 | 1,450 | `breakout-2026_14_DEN_NYJ` |
| 2026_14_HOU_WAS | 700,000 | 700,000 | 1,288 | `breakout-2026_14_HOU_WAS` |
| 2026_14_IND_PHI | 900,000 | 1,100,000 | 1,288 | `breakout-2026_14_IND_PHI` |
| 2026_14_TEN_DET | 800,000 | 700,000 | 1,180 | `breakout-2026_14_TEN_DET` |
| 2026_14_CHI_MIA | 1,100,000 | 600,000 | 1,234 | `breakout-2026_14_CHI_MIA` |
| 2026_14_NO_CAR | 700,000 | 700,000 | 1,126 | `breakout-2026_14_NO_CAR` |
| 2026_14_TB_BAL | 700,000 | 1,000,000 | 1,072 | `breakout-2026_14_TB_BAL` |
| 2026_14_BUF_GB | 1,300,000 | 2,200,000 | 1,342 | `breakout-2026_14_BUF_GB` |

The artifacts were available and unexpired at inspection. The workflow log does not provide a per-player extract, calibration receipt, or a verified Bias accepted-trial count. Bias is therefore **not certified/executed for acceptance**. No calibration bypass or substitute was used. The separate local TEN–DET diagnostic output explicitly refused Bias with `MISSING` calibration and `REFUSED_INELIGIBLE_CALIBRATION_ARTIFACT`, 0 trials.

The independent `Offline test suites` workflow later completed successfully on code head `2028a73e94947d980f11f2efe9a9f4f3c6b9aac5`: `bash scripts/test_offline.sh`, exit 0, 1,815 passed and 49 skipped across 20 separate suite invocations. The NFL provider connector boundary tests and rocket validation workflow also completed successfully on that head. The later report-only commits do not change executable code.

## Board and equation status

The PR already contains a 26-row native comparison board. At intake it has 26 research projections and the `mc`, `gr`, and `bias` fields are null; it is marked `quarantined_unvalidated` with production activation false. The five supporting intake files contain 45 rows / 36 distinct names and 36 distinct players after deduplication against that comparison board; 14 names appear only in those intake boards. All five mark production activation false. The separate touchdown scope remains a hypothesis.

Source blob SHAs at inspection:

- `week14_friday_learning_intake_20261211.json`: `7cb2193ebfae0a61b351685d1ed9596604454613`
- `week14_friday_bal_tb_learning_intake_20261211.json`: `834f1fde113ccc670a7a249b3215dbdf44c7ea1a`
- `week14_friday_ten_det_learning_intake_20261211.json`: `62c17d72ad85b95cbfd0d37ff2f2114ca0cabdf2`
- `week14_friday_ten_det_td_scope_20261211.json`: `b396502ec07a09137e0891e9dbb84aebde2ded7f`
- `week14_friday_no_car_learning_intake_20261211.json`: `4f595e43277aa67c00150e221fdf2064395266a1`
- `week14_breakout_native_comparison_20261211.json`: `370f7f9e92d2adc2e042bf41e91e8fa928743ab7`

A source disagreement is retained: the Friday intake lists Cade Otton at 46 receiving yards, while the TB–BAL and native-comparison versions use 38; the TB–BAL record labels 46 as the prior external estimate. These are research revisions, not model outputs. Do not overwrite either.

This run proves matchup-level MC/GR execution, not four-part breakout validation. Player-level statistical ledgers, verified identity/role/injury evidence, connected equation calculations, tactical counterarguments, per-player distribution extraction, baseline/enhanced/ablation arms, postgame grading and durable learning-memory ingestion are still outstanding. Source JSONs and Actions artifacts are not evidence of persistent memory ingestion. No breakout hypothesis is activated; `projection_ready` remains false.

## Status

- Recall root cause and fail-closed repair: **PASS**
- Kickoff/cutoff regression tests: **PASS (5)**; repository offline suite **PASS (1,815 passed, 49 skipped)**
- Nine-game MC and GR named-script execution: **PASS** (2,700,000 accepted trials per method across nine games × three named scripts; an additional 900,000 accepted residual draws per method are separate)
- Bias acceptance: **BLOCKED** pending valid calibration and inspectable calibration/receipt evidence
- Per-player four-part validation: **BLOCKED / incomplete**
- Canonical board reconciliation and durable recall ingestion: **PARTIAL**; source records preserved, but no complete validated ingestion adapter exists
- Production activation/readiness: **NOT PROMOTED**
