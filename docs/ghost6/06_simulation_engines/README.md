# Simulation engines

[Command center](../../GHOST6_COMMAND_CENTER.md)

Three independent methods, 100,000 games each:

| Method | Idea | Scripts |
|---|---|---|
| `mc` | Builds each game play by play from team rates | 100,000 in each of favorite controls, competitive, underdog chases, plus residual |
| `gr` | Replays drives from real games | same |
| `sp` | Simulates where on the field each target goes | 100,000 games, then split by the simulated margin |

`bias` is `mc` with its probabilities corrected. It shares `mc`'s draws, so it is not independent and never fills a missing method.

`python -m tools.ghost6_game_bundle --game-id ID --stage pregame --full-intelligence --validate` runs all three, one at a time (each needs about 1.8 GB). They refuse to run without lesson recall, a proven starting quarterback and the roster the board used.

`sp` draws the final margin around the market spread with one shared seed, so two games with the same spread get the same script frequencies. Its game script is the market's view, not a separate forecast. Player results differ.

**Open.** The saved calibration belongs to an earlier engine version, so it is refused and probabilities are uncalibrated. Every run needs an [input manifest](../../SIM_METHOD_INPUT_CONTRACT.md); play data runs through week 15 and must be pinned each week. Scores per version: [MODEL_LOG.md](../../../MODEL_LOG.md).

**Order.** In a full run the simulator starts only after the 14 stages and the analyst forecast verify (`--intelligence-run`). It can still be run alone for research; the result then says `NOT_SUPPLIED` and can never be certified.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `mc` v7 | RESEARCH_ONLY | [engines/sim_v7/engine.py](../../../engines/sim_v7/engine.py) | Method 1: play-level Monte Carlo (mc_batch) | team contexts | sim_v7 record | [engines/sim_v7/tests/test_acceptance_receipt.py](../../../engines/sim_v7/tests/test_acceptance_receipt.py), [engines/sim_v7/tests/test_bias_repair.py](../../../engines/sim_v7/tests/test_bias_repair.py), [engines/sim_v7/tests/test_calibration_gate_integrity.py](../../../engines/sim_v7/tests/test_calibration_gate_integrity.py) and 10 more |
| `gr` v7 | RESEARCH_ONLY | [engines/sim_v7/engine.py](../../../engines/sim_v7/engine.py) | Method 2: replay of real games (gr_batch) | team contexts | sim_v7 record | [engines/sim_v7/tests/test_acceptance_receipt.py](../../../engines/sim_v7/tests/test_acceptance_receipt.py), [engines/sim_v7/tests/test_bias_repair.py](../../../engines/sim_v7/tests/test_bias_repair.py), [engines/sim_v7/tests/test_calibration_gate_integrity.py](../../../engines/sim_v7/tests/test_calibration_gate_integrity.py) and 10 more |
| `sp` | RESEARCH_ONLY | [engines/spatial/sim.py](../../../engines/spatial/sim.py) | Method 3: spatial play simulation | team specs | draws by zone | [engines/spatial/tests/test_spatial.py](../../../engines/spatial/tests/test_spatial.py) |
| `bias` | RESEARCH_ONLY | [engines/sim_v7/bias_repair.py](../../../engines/sim_v7/bias_repair.py) | Recalibrates mc. Not an independent method and never counted as one | mc draws | calibrated probability | [engines/sim_v7/tests/test_bias_repair.py](../../../engines/sim_v7/tests/test_bias_repair.py), [engines/sim_v7/tests/test_walkforward_benchmark.py](../../../engines/sim_v7/tests/test_walkforward_benchmark.py), [engines/tests/test_source_discovery.py](../../../engines/tests/test_source_discovery.py) |
| `sim_runner` | ACTIVE | [engines/sim_v7/cli.py](../../../engines/sim_v7/cli.py) | Runs mc and gr, 100,000 per scenario, refuses without recall and a proven QB | board, roster, ledger | records JSON | [engines/intelligence/tests/test_pipeline.py](../../../engines/intelligence/tests/test_pipeline.py), [engines/sim_v7/tests/conftest.py](../../../engines/sim_v7/tests/conftest.py), [engines/sim_v7/tests/test_acceptance_receipt.py](../../../engines/sim_v7/tests/test_acceptance_receipt.py) and 22 more |
| `spatial_runner` | ACTIVE | [engines/spatial/slate.py](../../../engines/spatial/slate.py) | Runs sp at 100,000 | board | summary JSON | [engines/sim_v7/tests/test_morning_gaps.py](../../../engines/sim_v7/tests/test_morning_gaps.py), [tests/test_repository_structure.py](../../../tests/test_repository_structure.py) |
| `calibration_gate` | ACTIVE | [engines/sim_v7/calibration_gate.py](../../../engines/sim_v7/calibration_gate.py) | Refuses calibration fitted on another engine version | calibration artifact | eligibility | [engines/sim_v7/tests/test_bias_repair.py](../../../engines/sim_v7/tests/test_bias_repair.py), [engines/sim_v7/tests/test_calibration_gate_integrity.py](../../../engines/sim_v7/tests/test_calibration_gate_integrity.py), [engines/sim_v7/tests/test_calibration_metric_validation.py](../../../engines/sim_v7/tests/test_calibration_metric_validation.py) and 2 more |
| `engine_comparison` | RESEARCH_ONLY | [engines/spatial/case_study.py](../../../engines/spatial/case_study.py) | Joins the three independent methods for one game | three outputs | comparison | [engines/spatial/tests/test_ext.py](../../../engines/spatial/tests/test_ext.py) |
| `aggregation` | ACTIVE | [engines/board_feed.py](../../../engines/board_feed.py) | Reduces engine outputs to one file per game | engine outputs | board feed | [dashboard/tests/test_engine_board.py](../../../dashboard/tests/test_engine_board.py), [engines/sim_v7/tests/test_ensemble.py](../../../engines/sim_v7/tests/test_ensemble.py) |
| `quantiles` | RESEARCH_ONLY | [tools/sim_quantile_archive.py](../../../tools/sim_quantile_archive.py) | Quantiles and intervals from finished runs | draws | archive | [tools/test_sim_quantile_archive.py](../../../tools/test_sim_quantile_archive.py) |
| `model_v1` v1 | RESEARCH_ONLY | [model_v1](../../../model_v1) | Sides and totals against the closing line | EPA, closes | scores | none found |
| `dooe` | EXPERIMENTAL | [engines/dooe/engine.py](../../../engines/dooe/engine.py) | Snap-by-snap engine, not one of the three methods | pbp (nflverse) | draws | [engines/dooe/tests/test_dooe.py](../../../engines/dooe/tests/test_dooe.py) |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/06_simulation_engines/` | ACTIVE | Navigation and records for this category |
| `MODEL_LOG.md` | ACTIVE | Every model version and its scores |
| `engines/sim_v7/` | by use | Simulation methods mc and gr, plus recalibrated bias |
| `engines/spatial/` | by use | Simulation method sp |
| `engines/scenarios/` | RESEARCH_ONLY | V5.1 scenario layer: walk-forward trial store, environment weights, market tilt, conservation audit, validation |
| `engines/prospective/` | EXPERIMENTAL | Frozen pre-registered candidates |
| `market_calibration/` | RESEARCH_ONLY | Quote matching and calibration research |
| `model_v1/` | RESEARCH_ONLY | Sides, totals and moneyline model scored against the close |
| `calibration/` | RESEARCH_ONLY | Calibration studies and outputs |
| `sim/` | RESEARCH_ONLY | Early simulation scripts and thesis grading |
<!-- /generated -->
