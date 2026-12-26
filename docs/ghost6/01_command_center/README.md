# Command center

[Command center](../../GHOST6_COMMAND_CENTER.md)

Everything GHOST6 runs is listed in [the component registry](../../ghost6_component_registry.json): one authoritative file per function, with its status. Which folder belongs to which category is in [the repository map](../repository_map.json).

- New here? [Agent quick start](AGENT_QUICK_START.md)
- How the parts connect: [Architecture](ARCHITECTURE.md)
- What does not work yet: [Known limitations](../09_quality_assurance/KNOWN_LIMITATIONS.md)
- Every tracked file, what it needs and what needs it: [inventory](inventory/summary.json) (`python -m tools.ghost6_inventory show PATH`)

**Status words.** ACTIVE: a scheduled job, workflow or documented command uses it. RESEARCH_ONLY: used, but its numbers are not validated for betting. EXPERIMENTAL: off by default. LEGACY: kept for history or old tests. BLOCKED: missing or waiting on something named. UNKNOWN: static search found no use. No status means a number is approved: `projection_ready` is false everywhere.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `game_bundle` | ACTIVE | [tools/ghost6_game_bundle.py](../../../tools/ghost6_game_bundle.py) | One command for a full breakdown; names what is missing | game board, evidence, engines | game_artifacts/…/manifest.json | [tests/test_game_bundle.py](../../../tests/test_game_bundle.py), [tests/test_repository_structure.py](../../../tests/test_repository_structure.py) |
| `repository_inventory` | ACTIVE | [tools/ghost6_inventory.py](../../../tools/ghost6_inventory.py) | File inventory, dependency graph, duplicates, game index | git, registry | inventory/ | [tests/test_repository_structure.py](../../../tests/test_repository_structure.py) |
| `repository_map` | ACTIVE | [docs/ghost6/repository_map.json](../../../docs/ghost6/repository_map.json) | Which path belongs to which category, plus exceptions |  |  | none found |
| `intelligence_chain` | ACTIVE | [engines/intelligence/pipeline.py](../../../engines/intelligence/pipeline.py) | Runs and checks the 23 mandatory stages of a full breakdown | board, recall, both boards, saved prices | intelligence/receipts.json | [engines/intelligence/tests/conftest.py](../../../engines/intelligence/tests/conftest.py), [engines/intelligence/tests/test_learn.py](../../../engines/intelligence/tests/test_learn.py), [engines/intelligence/tests/test_pipeline.py](../../../engines/intelligence/tests/test_pipeline.py) and 1 more |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/` | ACTIVE | Documentation |
| `README.md` | ACTIVE | Repository front page |
| `CLAUDE.md` | ACTIVE | Standing project instructions |
| `MASTER_PROMPT.md` | ACTIVE | Full breakdown policy |
| `config/` | ACTIVE | Single versioned standing rules config |
| `AUDIT.md` | RESEARCH_ONLY | Deliverable 1 audit |
<!-- /generated -->
