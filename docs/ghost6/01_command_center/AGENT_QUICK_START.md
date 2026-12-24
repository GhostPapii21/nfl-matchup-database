# Agent quick start

For ChatGPT, Claude, Grok, Codex or a person. Ten steps, no repository-wide search.

1. **Enter.** Use the current `main` of `GhostPapii21/nfl-matchup-database` and note the commit. `pip install -r requirements-test.txt -r requirements-ghost6.txt`.
2. **Command center.** Open [docs/GHOST6_COMMAND_CENTER.md](../../GHOST6_COMMAND_CENTER.md).
3. **Active components.** Read [the registry](../../ghost6_component_registry.json). Use the file listed for a function. Old prompts under `workflows/` and `docs/checkpoint/` are history.
4. **The game.** IDs look like `2026_16_HOU_PHI` (season, week, away, home). `python -m tools.ghost6_inventory game 2026_16_HOU_PHI` lists every file about it, pregame and postgame apart.
5. **Lessons.** `bash tools/persist_learning_state.sh restore` brings the current memory (needs `LEARNING_STATE_TOKEN`). Without the token, read branch `data/learning-state`. The ledger on `main` is an older copy.
6. **Both boards.** `python -m tools.ghost6_game_bundle fetch --game-id ID` gets a saved run, then `latest --game-id ID` prints where its files are. See the [retrieval guide](../05_dashboards/RETRIEVAL_GUIDE.md).
7. **Matchup data.** The boards read `dashboard/data/<ID>.json`. `python -m dashboard.build` makes it from `pregame/packets/`. If it is missing, say so. Do not fill it in by hand.
8. **Full breakdown.** `python -m tools.ghost6_game_bundle --game-id ID --stage pregame --full-intelligence --validate`. It runs every [mandatory stage](../../../engines/intelligence/README.md) in order and stops if one cannot run. Exit 0 is complete, 4 is incomplete with the missing parts named, 1 is a failure. Write it up with [pregame/ANALYST_PROMPT.md](../../../pregame/ANALYST_PROMPT.md).
9. **Projections and simulations.** In the run folder: `projections/players.json` and `simulations/summary.json`. The three independent methods are `mc`, `gr` and `sp`. `bias` is `mc` recalibrated and does not count as a fourth. The analyst forecast that was saved before them, and the decision for each pick, are in `intelligence/` and in `intelligence/decision_board.html`.
10. **After the game.** The final-status workflow grades and learns by itself. `python -m tools.ghost6_game_bundle --game-id ID --stage postgame --validate` records it. `python -m postgame_review.learning_gates` shows what is still open. `python -m engines.intelligence.learn grade --run <run folder>` grades each stage of the pregame run.

**Rules that always apply.** Never call a forecast original unless it is proven to predate kickoff. Never fill a missing number. Never place a bet. Never call a pick a slip unless `rico_slips/eligibility.py` marks it ELIGIBLE; "no slip" is a normal answer. Name what is missing and mark the breakdown incomplete.
