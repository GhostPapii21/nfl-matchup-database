# Quality assurance

[Command center](../../GHOST6_COMMAND_CENTER.md)

- [Baseline before this reorganization](baseline_2026-12-23.json): commits, counts, hashes, test results
- [Defects found and fixed](DEFECTS.md)
- [Known limitations](KNOWN_LIMITATIONS.md)
- [Acceptance status: why projection_ready is false](../../ACCEPTANCE_STATUS.md)

| Kind | Command |
|---|---|
| Everything offline | `bash scripts/test_offline.sh` |
| Learning loop | `python -m pytest -q tests ghost6/tests grading/tests` |
| Boards in a browser | `python -m pytest -q tests/test_dashboard_portability.py` |
| Simulations | `python -m pytest -q engines/sim_v7/tests engines/spatial/tests` |
| Structure | `python -m tools.ghost6_structure` |

Add a test with every fix, and a row in the defect list.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `offline_suite` | ACTIVE | [scripts/test_offline.sh](../../../scripts/test_offline.sh) | Every offline test suite; CI runs it |  |  | [conftest.py](../../../conftest.py) |
| `structure_validator` | ACTIVE | [tools/ghost6_structure.py](../../../tools/ghost6_structure.py) | Checks placement, registry, links, artifacts and entry points | registry, map | violations | [tests/test_repository_structure.py](../../../tests/test_repository_structure.py) |
| `walk_forward_harness` | ACTIVE | [wf_backtest](../../../wf_backtest) | CLV, log loss, Brier, calibration, ROI interval, drawdown | picks | report | none found |

### Entry points

| File | Status | Runs on | Schedule (UTC) | Purpose |
|---|---|---|---|---|
| [scripts/test_offline.sh](../../../scripts/test_offline.sh) | ACTIVE | command line and workflows |  | All offline tests |
| [tools/ghost6_structure.py](../../../tools/ghost6_structure.py) | ACTIVE | command line and workflows |  | Structure check |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/verification/` | RESEARCH_ONLY | Verification records |
| `docs/ghost6/09_quality_assurance/` | ACTIVE | Navigation and records for this category |
| `conftest.py` | ACTIVE | Shared test configuration |
| `test_*.py` | ACTIVE | Root tests, run by scripts/test_offline.sh |
| `rocket` | ACTIVE | Single validation command (NFL-49) |
| `rocket_gate/` | by use | Checks behind the rocket command |
| `tests/` | ACTIVE | Cross-package tests |
| `fixtures/` | ACTIVE | Test fixtures and owner reference screenshots |
| `tools/tests/` | ACTIVE | Tool tests |
| `engines/tests/` | ACTIVE | Engine tests |
| `wf_backtest/` | by use | Walk-forward backtest harness |
| `backtests/` | RESEARCH_ONLY | Backtest outputs and early scripts |
| `evaluation/` | by use | Market evidence protocol and readiness |
| `diagnostics/` | RESEARCH_ONLY | Diagnostic scripts |
| `known_flags/` | ACTIVE | Known limitation records |
<!-- /generated -->
