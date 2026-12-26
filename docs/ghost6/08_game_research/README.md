# Game research

[Command center](../../GHOST6_COMMAND_CENTER.md)

`python -m tools.ghost6_inventory game 2026_16_HOU_PHI` lists every tracked file about one game, split into pregame, postgame and other. [games.json](games.json) has one row per game (season, week, away, home, file counts), so it can be filtered by team, opponent or week.

| To find | Look in |
|---|---|
| One game's complete run | `game_artifacts/<season>/week_<NN>/<game>/runs/` (run ID and time in the name) |
| Original pregame packet | `pregame/packets/`, earlier versions in git; proof in `data/historical/original_forecasts/` |
| Same-night review | `research/game_reviews/` |
| One player or position | `projections/players.json` in a run (team, player, position, market); `research/usage_reliance/` for season use |
| A research topic | `research/<topic>/`, dated folders |

A postgame run has its own folder. It never changes a pregame run.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `game_index` | ACTIVE | [docs/ghost6/08_game_research/games.json](../../../docs/ghost6/08_game_research/games.json) | Every game: season, week, teams, file counts by stage | git | JSON | none found |
| `pregame_packet` | ACTIVE | [pregame/build_packets.py](../../../pregame/build_packets.py) | Pregame packet, 15 phases | sources above | pregame/packets/ | [pregame/test_schedule_selection.py](../../../pregame/test_schedule_selection.py), [pregame/tests/test_pregame.py](../../../pregame/tests/test_pregame.py), [pregame/tests/test_wind_and_best_price.py](../../../pregame/tests/test_wind_and_best_price.py) |
| `breakdown_policy` | ACTIVE | [pregame/ANALYST_PROMPT.md](../../../pregame/ANALYST_PROMPT.md) | How a full breakdown is written |  |  | none found |
| `postgame_review` | ACTIVE | [postgame_review/game_review.py](../../../postgame_review/game_review.py) | Same-night review of a finished game | pbp, box | research/game_reviews/ | [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `one_model_slips` | RESEARCH_ONLY | [one_model/slips.py](../../../one_model/slips.py) | FanDuel rungs priced off the frozen projections. Ties the price, no profit shown | frozen projections, FanDuel ladders | research tickets | [one_model/tests/test_slips.py](../../../one_model/tests/test_slips.py) |

### Entry points

| File | Status | Runs on | Schedule (UTC) | Purpose |
|---|---|---|---|---|
| [tools/ghost6_game_bundle.py](../../../tools/ghost6_game_bundle.py) | ACTIVE | command line and workflows |  | Full breakdown for one game or date |
| [pregame/build_packets.py](../../../pregame/build_packets.py) | ACTIVE | command line and workflows |  | Packets |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/08_game_research/` | ACTIVE | Navigation and records for this category |
| `snapshots/` | by use | Locked game snapshots |
| `pregame/` | by use | Pregame packet builder, books, weather and boards policy |
| `pregame/packets/` | ACTIVE | Pregame packets by game |
| `pregame/qb_evidence/` | ACTIVE | Dated starting-QB evidence |
| `game_artifacts/` | ACTIVE | Write-once game bundles from tools/ghost6_game_bundle.py |
| `runs/` | RESEARCH_ONLY | Saved simulation and audit runs |
| `outputs/` | RESEARCH_ONLY | Generated readiness outputs |
| `research/` | RESEARCH_ONLY | Dated research, by topic |
<!-- /generated -->
