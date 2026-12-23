# File migration record, December 23, 2026

**Files moved: 0. Files archived: 0. Files deleted: 0.**

The eleven categories are navigation. Program files stay in their packages because workflows, the Render command, tests, saved receipts and other agents address them by path, and saved receipts pin some of them by hash.

| Considered | Decision | Reason |
|---|---|---|
| Copy the board code into `dashboards/*/source/` | No | A second copy is a second implementation. The registry points at the one renderer and pins its hash |
| Move the 17 root `test_*.py` files into `tests/` | No | `scripts/test_offline.sh` and one-off workflows call them by path; no functional gain |
| Archive November workflows (week 9, MNF, Wentz, CIN-ATL) | Not now | Marked LEGACY in the registry. Tests read several of them. `cin-atl-live-tracker.yml` still has a yearly November 8 schedule |
| Archive `workflows/`, `linear/`, `unfinished_legacy/`, `docs/checkpoint/` | Not now | Marked LEGACY or ARCHIVED in place. Dated reports link to them |
| Remove duplicate program files | No | 8 identical groups, below. All copies are parts of dated evidence packages |

## Duplicates and the copy to use

| Function | Use | Others |
|---|---|---|
| Board renderer | `tools/ghost6_dual_board_render.py` | none |
| Simulation | `engines/sim_v7/`, `engines/spatial/` | `engines/sim_v6_recovered/`, `tools/sim_v6*.py`, `sim/`: replay of old results only |
| Learning cycle | `tools/run_learning_cycle.py` | `learning/` builds the shadow store from it; `ghost6/memory.py` indexes it. Three layers, one ledger |
| Same-night grading | `postgame_review/` | `grading/` grades picks and packets: different job |
| Full breakdown | `tools/ghost6_game_bundle.py` | `tools/sunday_full_breakdown.py`, `tools/run_sunday_v72_scheduled.sh`: November slates |
| Breakdown policy | `pregame/ANALYST_PROMPT.md`, then `MASTER_PROMPT.md` | `workflows/operational_specs/MASTER_PROMPT.md` is the November version |
| `source_adapters/teams/fetch.py` | `data/redistributable/teams/fetch.py` | identical copy |
| 7 validation scripts from Nov 6 | `core/possession_engine_v0/runs/` | identical copies in `research/nfl_sim_integration_2026-11-06/` |

Identical data files are listed in the inventory (`identical_files.json.gz`). They are dated captures that happened to return the same bytes, or copies inside sealed evidence packages.
