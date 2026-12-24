# GHOST6 Tactical Intelligence V5 (`GHOST6_TACTICAL_V5`)

The code is `tools/ghost6_dual_board_render.py`, called as `render(payload, "tactical")`. It is not copied here: one board, one implementation.

- Data: `../shared/payload.schema.json`, written by `tools/dual_board_data.py`
- Controls, panels and layout: `spec.json`
- Owner's reference: `../../fixtures/ghost6_dual_board/tactical_v5_owner_reference.jpg`
- Build a game: `python -m tools.ghost6_game_bundle --game-id 2026_16_HOU_PHI --stage pregame --validate`
- Tests: `python -m pytest -q tests/test_dashboard_portability.py`

**What this is not.** The renderer was written from the owner's screenshots. No original V5 source was found in this repository. The owner approved the rendered design on December 23, 2026 (pull request 384); that covers the look, not the data.
