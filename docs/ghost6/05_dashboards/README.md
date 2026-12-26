# Dashboards

[Command center](../../GHOST6_COMMAND_CENTER.md)

Two permanent boards, one renderer. The IDs never change: `GHOST6_TACTICAL_V5` and `GHOST6_RUSHING_V4`.

- [Retrieval guide](RETRIEVAL_GUIDE.md): build, fetch and show the boards, ChatGPT included
- [Registry](../../../dashboards/registry.json), [V5](../../../dashboards/tactical_v5/README.md), [V4](../../../dashboards/rushing_v4/README.md)
- Policy: [dual-board standard](../../../pregame/GHOST6_DUAL_BOARD_STANDARD.md), [Tactical V5](../../../pregame/GHOST6_TACTICAL_V5.md)

**Both rendered designs received owner visual approval on December 23, 2026.** Approval is limited to the reviewed visuals; data and production certification remain separate. No original V5 or V4 source file exists in this repository. The renderer was rebuilt from two phone screenshots that are partly covered by the chat app. Side by side for the same game: [V5](tactical_v5_reference_vs_render_UNAPPROVED.jpg), [V4](rushing_v4_reference_vs_render_UNAPPROVED.jpg) (owner's reference on the left). The owner has approved both comparisons; filenames retain their historical names.

**Supplementary board:** [Projection & Slip Decision Intelligence V1](../../../dashboards/decision_v1/README.md), eleven pages, one file per full run. Its design is waiting for Rico's approval. It does not replace V5 or V4.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `GHOST6_TACTICAL_V5` V5 | ACTIVE | [dashboards/tactical_v5/spec.json](../../../dashboards/tactical_v5/spec.json) | Tactical Intelligence V5: controls, layout, source files | board payload | tactical_v5.html | none found |
| `GHOST6_RUSHING_V4` V4 | ACTIVE | [dashboards/rushing_v4/spec.json](../../../dashboards/rushing_v4/spec.json) | Rushing Intelligence V4: controls, layout, source files | board payload | rushing_v4.html | none found |
| `dashboard_registry` | ACTIVE | [dashboards/registry.json](../../../dashboards/registry.json) | IDs, one renderer, hashes of every source and reference |  |  | [tests/test_game_bundle.py](../../../tests/test_game_bundle.py) |
| `board_renderer` | ACTIVE | [tools/ghost6_dual_board_render.py](../../../tools/ghost6_dual_board_render.py) | The only renderer: HTML, CSS and JavaScript of both boards | payload | self-contained HTML | [tests/test_dashboard_portability.py](../../../tests/test_dashboard_portability.py), [tests/test_game_bundle.py](../../../tests/test_game_bundle.py), [tools/tests/test_dual_board_template_lock.py](../../../tools/tests/test_dual_board_template_lock.py) and 1 more |
| `board_adapter` | ACTIVE | [tools/dual_board_data.py](../../../tools/dual_board_data.py) | Game board to payload, fails closed | dashboard/data/<game>.json | dashboards/shared/payload.schema.json | [tests/test_dashboard_portability.py](../../../tests/test_dashboard_portability.py), [tools/tests/test_dual_board_data.py](../../../tools/tests/test_dual_board_data.py), [tools/tests/test_dual_board_evidence.py](../../../tools/tests/test_dual_board_evidence.py) and 1 more |
| `board_gate` | ACTIVE | [tools/dual_board_gate.py](../../../tools/dual_board_gate.py) | Generates both boards and the evidence receipt | payload, ledger | manifest | [tools/tests/test_dual_board_evidence.py](../../../tools/tests/test_dual_board_evidence.py), [tools/tests/test_dual_board_gate.py](../../../tools/tests/test_dual_board_gate.py), [tools/tests/test_dual_board_interactive.py](../../../tools/tests/test_dual_board_interactive.py) |
| `board_browser_driver` | ACTIVE | [tests/browser/drive_boards.js](../../../tests/browser/drive_boards.js) | Clicks every control offline in Chromium | HTML | JSON | [tests/test_dashboard_portability.py](../../../tests/test_dashboard_portability.py) |
| `game_board_builder` | ACTIVE | [dashboard/build.py](../../../dashboard/build.py) | Builds the per-game board JSON both boards read | packet | dashboard/data/<game>.json | [dashboard/tests/test_board.py](../../../dashboard/tests/test_board.py), [engines/sim_v7/tests/test_market_contract.py](../../../engines/sim_v7/tests/test_market_contract.py) |
| `decision_board` | ACTIVE | [engines/intelligence/board.py](../../../engines/intelligence/board.py) | Eleven-page supplementary decision board, waiting for design approval | a full run | intelligence/decision_board.html | [engines/intelligence/tests/test_board.py](../../../engines/intelligence/tests/test_board.py) |

### Entry points

| File | Status | Runs on | Schedule (UTC) | Purpose |
|---|---|---|---|---|
| [dashboard/build.py](../../../dashboard/build.py) | ACTIVE | command line and workflows |  | Board JSON |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/05_dashboards/` | ACTIVE | Navigation and records for this category |
| `dashboard/` | by use | Game board builder and its data |
| `dashboard/data/` | ACTIVE | Pregame boards, one JSON per game |
| `dashboards/` | ACTIVE | Permanent board registry and specs |
<!-- /generated -->
