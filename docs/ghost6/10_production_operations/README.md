# Production operations

[Command center](../../GHOST6_COMMAND_CENTER.md)

| Item | Value |
|---|---|
| Render service | `nfl-autonomous-learning-research` (cron, `0 12 * * *` UTC), deploys on every commit to `main` |
| Build | `pip install -r requirements-test.txt -r requirements-ghost6.txt 'psycopg[binary]'` |
| Start | `bash tools/run_autonomous_research.sh` |
| Memory | 2 GB. Simulations peak near 1.5 GB, so they run one at a time, and the three methods inside each run one after another |
| Secret names on Render | `LEARNING_STATE_TOKEN`, `WEEK14_ORIGINAL_GRADES` |
| Secret names in GitHub Actions | `GEMINI_API_KEY`, `YOUTUBE_API_KEY` for film (not set), plus the odds keys the workflows name |

**Did a run succeed?** A green deploy only means the code was installed. Look for these lines in the run log:

- `LEARNING_PERSIST=PUSHED`: memory saved
- `PRODUCTION_CERTIFICATION=ELIGIBLE` or `BLOCKED`, with the reason for each blocked part
- Exit codes are listed at the top of the script. 8 means research finished but continuity, the lesson store or saving artifacts failed

Each run also saves `research/learning_state/execution_receipts/<run>.json` on `data/learning-state`: every stage with status, attempts, input and output hashes, commit and failure reason. It never holds a command line or a secret.

**Order protects memory.** Lessons are saved before boards, boards before simulations, so a run that is killed late loses only the late part.

**Retries.** State restore 3 attempts, lesson store 3, publishing 3 with a fresh restore each time. Finals are retried by the watcher; games with no progress are listed by `python -m tools.verify_durable_store stalled`.

**Full intelligence.** The daily job builds each game with `--full-intelligence`. The log line `INTELLIGENCE <game> stages=23/23` shows the chain finished; `certification=BLOCKED` is expected while evidence is missing or probabilities are uncalibrated.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `execution_receipts` | ACTIVE | [tools/execution_receipts.py](../../../tools/execution_receipts.py) | Per-stage receipts and the certification line | stage commands | execution_receipts/<run>.json | [tests/test_production_safety.py](../../../tests/test_production_safety.py) |
| `health` | ACTIVE | [ghost6/health.py](../../../ghost6/health.py) | Machine-readable health report | state | health JSON | [ghost6/tests/test_integration.py](../../../ghost6/tests/test_integration.py) |
| `leases` | ACTIVE | [ghost6/leases.py](../../../ghost6/leases.py) | Execution leases with fencing |  |  | [ghost6/tests/test_jobs_leases.py](../../../ghost6/tests/test_jobs_leases.py) |
| `jobs` | ACTIVE | [ghost6/jobs.py](../../../ghost6/jobs.py) | Durable, replayable job runner |  |  | [ghost6/tests/test_integration.py](../../../ghost6/tests/test_integration.py), [ghost6/tests/test_jobs_leases.py](../../../ghost6/tests/test_jobs_leases.py) |

### Entry points

| File | Status | Runs on | Schedule (UTC) | Purpose |
|---|---|---|---|---|
| [tools/run_autonomous_research.sh](../../../tools/run_autonomous_research.sh) | ACTIVE | Render cron `nfl-autonomous-learning-research` | 0 12 * * * | Learning cycle, boards, simulations, receipts |
| [.github/workflows/autonomous-learning.yml](../../../.github/workflows/autonomous-learning.yml) | ACTIVE | GitHub Actions (workflow_dispatch, schedule, push) | 0 13 * 1 0 | Autonomous learning research |
| [.github/workflows/cin-atl-live-tracker.yml](../../../.github/workflows/cin-atl-live-tracker.yml) | LEGACY | GitHub Actions (schedule, workflow_dispatch) | */15 14-19 8 11 * | Bengals-Falcons live tracker. One-off from November, kept for its tests |
| [.github/workflows/ghost6-ci.yml](../../../.github/workflows/ghost6-ci.yml) | ACTIVE | GitHub Actions (workflow_dispatch, pull_request) |  | Ghost6 infrastructure tests |
| [.github/workflows/ghost6-reliability.yml](../../../.github/workflows/ghost6-reliability.yml) | ACTIVE | GitHub Actions (schedule, workflow_dispatch) | 17 */3 * * * | Ghost6 reliability (reconcile, continuity marker, health) |
| [.github/workflows/nfl-direct-lines.yml](../../../.github/workflows/nfl-direct-lines.yml) | ACTIVE | GitHub Actions (workflow_dispatch, push, schedule) | 0 15 * * 2,4,6; 40 1-23/3 * * 1-6; 15 * * * 0,1,4; 45 16,17,19,20 * * 0; 45 23 * * 0,1,4; 50 0 * * 1,2,5; */10 16,17,19,20 * * 0; */10 0,1 * * 1,2,5 | NFL direct book lines (FanDuel, Pinnacle, StartWho; no Odds API) |
| [.github/workflows/nfl-final-watch.yml](../../../.github/workflows/nfl-final-watch.yml) | ACTIVE | GitHub Actions (workflow_dispatch, push, schedule) | */20 13-23 * * *; */20 0-5 * * *; 17 11 * * * | NFL final-status learning trigger |
| [.github/workflows/nfl-gameday-gate.yml](../../../.github/workflows/nfl-gameday-gate.yml) | ACTIVE | GitHub Actions (schedule, workflow_dispatch) | */15 * * * 0,1,4; */15 0-6 * * 2,5; */15 16-23 * * 5,6 | NFL game-day gate (inactives, prices, locked snapshot, 100k) |
| [.github/workflows/nfl-live-connector-probe.yml](../../../.github/workflows/nfl-live-connector-probe.yml) | ACTIVE | GitHub Actions (push, workflow_dispatch) |  | Verify NFL live connector access without publishing credentials |
| [.github/workflows/nfl-live-tracker.yml](../../../.github/workflows/nfl-live-tracker.yml) | ACTIVE | GitHub Actions (workflow_dispatch) |  | NFL live play-by-play tracker |
| [.github/workflows/nfl-mnf-100k-conditional-simulation.yml](../../../.github/workflows/nfl-mnf-100k-conditional-simulation.yml) | LEGACY | GitHub Actions (push, workflow_dispatch) |  | MNF 100k x 3 game scripts x 3 research sensitivities. One-off from November, kept for its tests |
| [.github/workflows/nfl-mnf-route-opportunity-audit.yml](../../../.github/workflows/nfl-mnf-route-opportunity-audit.yml) | LEGACY | GitHub Actions (push, workflow_dispatch) |  | MNF Week 9 verified Hockenson routes and opportunity scenarios. One-off from November, kept for its tests |
| [.github/workflows/nfl-odds-api-verify.yml](../../../.github/workflows/nfl-odds-api-verify.yml) | ACTIVE | GitHub Actions (workflow_dispatch) |  | Verify NFL Odds API credentials and quote freshness |
| [.github/workflows/nfl-odds-backfill.yml](../../../.github/workflows/nfl-odds-backfill.yml) | ACTIVE | GitHub Actions (workflow_dispatch, push) |  | NFL odds history backfill (The Odds API historical) |
| [.github/workflows/nfl-pbp-log.yml](../../../.github/workflows/nfl-pbp-log.yml) | ACTIVE | GitHub Actions (workflow_dispatch, schedule) | */20 17-23 * * 0; */20 0-4 * * 1; */20 1-4 * * 2; */20 1-4 * * 5; 30 21 * * 0; 45 0 * * 1; 30 4 * * 1; 30 4 * * 2; 30 13 * * 2; 30 13 * * 3; 30 13 * * 4; 30 4 * * 5 | NFL play-by-play log + same-night game reviews |
| [.github/workflows/nfl-pregame-packets.yml](../../../.github/workflows/nfl-pregame-packets.yml) | ACTIVE | GitHub Actions (workflow_dispatch, schedule) | 0 14 * * 2; 0 15 * * 3; 0 14 * * 4; 30 22 * * 4; 0 15 * * 6; 30 14 * * 0; 30 19 * * 0; 30 23 * * 0; 0 15 * * 1; 30 22 * * 1 | NFL pregame packets (every game day) |
| [.github/workflows/nfl-provider-connectors.yml](../../../.github/workflows/nfl-provider-connectors.yml) | ACTIVE | GitHub Actions (pull_request, push, workflow_dispatch) |  | NFL provider connector boundary tests |
| [.github/workflows/nfl-season-data.yml](../../../.github/workflows/nfl-season-data.yml) | ACTIVE | GitHub Actions (workflow_dispatch, push, schedule) | 0 12 * * 2; 0 12 * * 3; 30 15 * * 3 | NFL season data (game books, season context database, audit) |
| [.github/workflows/nfl-sgo-props.yml](../../../.github/workflows/nfl-sgo-props.yml) | ACTIVE | GitHub Actions (workflow_dispatch, schedule) | 20 14,23 * * 1-6; 20 3 * * 2-6; 20 15,16,19 * * 0 | NFL DraftKings/BetMGM props via SportsGameOdds |
| [.github/workflows/nfl-sportsdataverse-source-parity.yml](../../../.github/workflows/nfl-sportsdataverse-source-parity.yml) | ACTIVE | GitHub Actions (push, workflow_dispatch) |  | NFL SportsDataverse public source live parity |
| [.github/workflows/nfl-week9-history-seed.yml](../../../.github/workflows/nfl-week9-history-seed.yml) | LEGACY | GitHub Actions (pull_request, workflow_dispatch) |  | NFL Week 9 historical research seed safety. One-off from November, kept for its tests |
| [.github/workflows/nfl-week9-release-quality-gate.yml](../../../.github/workflows/nfl-week9-release-quality-gate.yml) | LEGACY | GitHub Actions (push, workflow_dispatch) |  | NFL Week 9 fail-closed forecast publication gate. One-off from November, kept for its tests |
| [.github/workflows/nfl-week9-source-rescan.yml](../../../.github/workflows/nfl-week9-source-rescan.yml) | LEGACY | GitHub Actions (push, workflow_dispatch) |  | NFL Sunday source and archived-model integrity rescan. One-off from November, kept for its tests |
| [.github/workflows/nfl-wentz-receiver-prop-join.yml](../../../.github/workflows/nfl-wentz-receiver-prop-join.yml) | LEGACY | GitHub Actions (push, workflow_dispatch) |  | Wentz third-down sacks versus receiver prop thresholds. One-off from November, kept for its tests |
| [.github/workflows/nfl-wentz-third-down-audit.yml](../../../.github/workflows/nfl-wentz-third-down-audit.yml) | LEGACY | GitHub Actions (push, workflow_dispatch) |  | NFL QB third-down and drive research audit. One-off from November, kept for its tests |
| [.github/workflows/ngs-charts.yml](../../../.github/workflows/ngs-charts.yml) | ACTIVE | GitHub Actions (workflow_dispatch) |  | NGS route and carry charts (private artifact) |
| [.github/workflows/offline-tests.yml](../../../.github/workflows/offline-tests.yml) | ACTIVE | GitHub Actions (workflow_dispatch, pull_request, push) |  | Offline test suites |
| [.github/workflows/publish-sharp-advanced-snapshot.yml](../../../.github/workflows/publish-sharp-advanced-snapshot.yml) | ACTIVE | GitHub Actions (push, workflow_dispatch) |  | Publish Sharp Advanced Box Score Snapshot |
| [.github/workflows/rocket-ci.yml](../../../.github/workflows/rocket-ci.yml) | ACTIVE | GitHub Actions (pull_request, push, workflow_dispatch) |  | rocket (NFL-49 single validation command) |
| [.github/workflows/week9-readiness-audit.yml](../../../.github/workflows/week9-readiness-audit.yml) | LEGACY | GitHub Actions (workflow_dispatch, push) |  | Week 9 readiness snapshot audit. One-off from November, kept for its tests |
| [tools/run_sunday_v72_scheduled.sh](../../../tools/run_sunday_v72_scheduled.sh) | LEGACY | manual |  | Written for one November slate; no schedule calls it |
| [tools/run_noon_market_lock.sh](../../../tools/run_noon_market_lock.sh) | LEGACY | manual |  | Written for one November slate; no schedule calls it |
| [tools/run_first_sunday_v7.sh](../../../tools/run_first_sunday_v7.sh) | LEGACY | manual |  | Written for one November slate; no schedule calls it |
| [.github/workflows/nfl-one-model.yml](../../../.github/workflows/nfl-one-model.yml) | ACTIVE | GitHub Actions (workflow_dispatch, schedule) | 20,50 14-23 * * *; 20,50 0 * * * | Fresh projections and one breakdown for games within two hours of kickoff |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/10_production_operations/` | ACTIVE | Navigation and records for this category |
| `.gitignore` | ACTIVE | Git configuration |
| `requirements*.txt` | ACTIVE | Pinned dependencies |
| `scripts/` | by use | Workflow helper scripts |
| `.claude/agents/` | by use | Roles for the daily model session: model coach (lead), news scout, idea researcher, skeptic |
| `.claude/skills/` | by use | How to run, click through and screenshot the boards, server and command-line tools locally |
| `.github/` | by use | GitHub Actions workflows |
| `tools/` | by use | Command-line tools and Render scripts |
| `phase15/` | by use | Official inactives and phase status |
| `pipeline/` | by use | Game-day phase pipeline |
| `sunday/` | by use | Sunday orchestration and lock ledger |
<!-- /generated -->
