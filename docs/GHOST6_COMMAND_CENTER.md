# GHOST6 Command Center

Start here for navigation. Existing runtime paths are preserved. Located files are not automatically production-certified. See [machine-readable registry](ghost6_component_registry.json).

## 01 Command center

- [README.md](../README.md)
- [MASTER_PROMPT.md](../MASTER_PROMPT.md)
- [pregame/ANALYST_PROMPT.md](../pregame/ANALYST_PROMPT.md)

## 02 Data intelligence

- [tools/run_learning_cycle.py](../tools/run_learning_cycle.py)

## 03 Football intelligence

- [pregame/ANALYST_PROMPT.md](../pregame/ANALYST_PROMPT.md)

## 04 Opportunity intelligence

- [tools/spatial_opportunity.py](../tools/spatial_opportunity.py)

## 05 Dashboards

- [pregame/GHOST6_DUAL_BOARD_STANDARD.md](../pregame/GHOST6_DUAL_BOARD_STANDARD.md)
- [tools/ghost6_dual_board_render.py](../tools/ghost6_dual_board_render.py)

## 06 Simulation engines

- [engines/sim_v7/cli.py](../engines/sim_v7/cli.py)
- [tools/run_autonomous_research.sh](../tools/run_autonomous_research.sh)

## 07 Learning memory

- [tools/run_learning_cycle.py](../tools/run_learning_cycle.py)
- [tools/verify_durable_store.py](../tools/verify_durable_store.py)
- [ghost6/dual_board_learning.py](../ghost6/dual_board_learning.py)
- [research/learning_memory/ledger.json](../research/learning_memory/ledger.json)

## 08 Game research

- [tools/sunday_full_breakdown.py](../tools/sunday_full_breakdown.py)

## 09 Quality assurance

- [scripts/test_offline.sh](../scripts/test_offline.sh)

## 10 Production operations

- [tools/run_autonomous_research.sh](../tools/run_autonomous_research.sh)
- [tools/run_sunday_v72_scheduled.sh](../tools/run_sunday_v72_scheduled.sh)

## 11 Archive

Inventory pending; no files moved or deleted.

## Durable learning state

Read the `data/learning-state` branch, not a potentially stale main-branch snapshot, for current continuity and game-state receipts.

## Maintenance rules

Preserve canonical boards, immutable forecasts and append-only grades. Do not promote unvalidated weights. Do not equate deployment success with runtime acceptance.
