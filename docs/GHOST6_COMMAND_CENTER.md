# GHOST6 Command Center

Start here. New to the repository: [agent quick start](ghost6/01_command_center/AGENT_QUICK_START.md). How it fits together: [architecture](ghost6/01_command_center/ARCHITECTURE.md). What does not work yet: [known limitations](ghost6/09_quality_assurance/KNOWN_LIMITATIONS.md). The authoritative file for every function is in the [machine-readable registry](ghost6_component_registry.json).

## 01 Command center

[Category directory](ghost6/01_command_center/README.md)

- [README.md](../README.md)
- [MASTER_PROMPT.md](../MASTER_PROMPT.md)
- [pregame/ANALYST_PROMPT.md](../pregame/ANALYST_PROMPT.md)

## 02 Data intelligence

[Category directory](ghost6/02_data_intelligence/README.md)

- [tools/run_learning_cycle.py](../tools/run_learning_cycle.py)

## 03 Football intelligence

[Category directory](ghost6/03_football_intelligence/README.md)

- [pregame/ANALYST_PROMPT.md](../pregame/ANALYST_PROMPT.md)

## 04 Opportunity intelligence

[Category directory](ghost6/04_opportunity_intelligence/README.md)

- [tools/spatial_opportunity.py](../tools/spatial_opportunity.py)

## 05 Dashboards

[Category directory](ghost6/05_dashboards/README.md)

- [pregame/GHOST6_DUAL_BOARD_STANDARD.md](../pregame/GHOST6_DUAL_BOARD_STANDARD.md)
- [tools/ghost6_dual_board_render.py](../tools/ghost6_dual_board_render.py)

## 06 Simulation engines

[Category directory](ghost6/06_simulation_engines/README.md)

- [engines/sim_v7/cli.py](../engines/sim_v7/cli.py)
- [tools/run_autonomous_research.sh](../tools/run_autonomous_research.sh)

## 07 Learning memory

[Category directory](ghost6/07_learning_memory/README.md)

- [tools/run_learning_cycle.py](../tools/run_learning_cycle.py)
- [tools/verify_durable_store.py](../tools/verify_durable_store.py)
- [ghost6/dual_board_learning.py](../ghost6/dual_board_learning.py)
- [research/learning_memory/ledger.json](../research/learning_memory/ledger.json)

## 08 Game research

[Category directory](ghost6/08_game_research/README.md)

- [tools/sunday_full_breakdown.py](../tools/sunday_full_breakdown.py)

## 09 Quality assurance

[Category directory](ghost6/09_quality_assurance/README.md)

- [scripts/test_offline.sh](../scripts/test_offline.sh)

## 10 Production operations

[Category directory](ghost6/10_production_operations/README.md)

- [tools/run_autonomous_research.sh](../tools/run_autonomous_research.sh)
- [tools/run_sunday_v72_scheduled.sh](../tools/run_sunday_v72_scheduled.sh)

## 11 Archive

[Category directory](ghost6/11_archive/README.md)

No files moved or deleted. [Migration record](ghost6/11_archive/MIGRATION_2026-12-23.md).

## Durable learning state

Read the `data/learning-state` branch, not a potentially stale main-branch snapshot, for current continuity and game-state receipts.

## Maintenance rules

Preserve canonical boards, immutable forecasts and append-only grades. Do not promote unvalidated weights. Do not equate deployment success with runtime acceptance.
