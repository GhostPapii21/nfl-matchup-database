# Getting both boards for any game

```bash
python -m tools.ghost6_game_bundle fetch  --game-id 2026_16_HOU_PHI     # saved runs from data/learning-state
python -m tools.ghost6_game_bundle latest --game-id 2026_16_HOU_PHI     # newest run and its file paths
python -m tools.ghost6_game_bundle --game-id 2026_16_HOU_PHI --stage pregame --full-intelligence --validate   # build a new run
python -m tools.ghost6_game_bundle verify --game-id 2026_16_HOU_PHI     # every file against its hash
python -m tools.ghost6_dashboards show GHOST6_TACTICAL_V5               # source, schema, commands, status
```

A run is `game_artifacts/<season>/week_<NN>/<game>/runs/<time>-<stage>-<id>/` and is never changed after it is written:

| File | What it is |
|---|---|
| `manifest.json` | What is complete, what is missing, source commit, hashes |
| `matchup_data.json` | The exact data both boards show |
| `tactical_v5/tactical_v5.html` | Tactical V5, interactive |
| `rushing_v4/rushing_v4.html` | Rushing V4, interactive |
| `intelligence/decision_board.html` | Decision board V1, interactive (supplementary) |
| `intelligence/receipts.json` | Proof that each stage ran, in order |
| `projections/`, `simulations/`, `evidence/`, `learning_recall/` | The other parts of the breakdown |

Each board is one HTML file. It needs a browser and nothing else: no network, no install, no build step.

## What every presenter must do

1. Fetch or build the run. Run `verify`.
2. Show **both** HTML files as they are. Never redraw them, never turn them into a picture or a table and call that the board.
3. Say the run ID and every part listed as missing.
4. If a file cannot be shown, link it and say it was not shown.

## Per presenter

| Presenter | How | Tested here |
|---|---|---|
| Any browser, phone or desktop | Open the file | Yes: Chromium at 375, 390 and 1280 px, network off |
| Claude | Publish each HTML file as an artifact without changes | No |
| ChatGPT | Attach both HTML files or give links to a hosted copy. A canvas may show HTML; support depends on the app and account | **No. ChatGPT rendering has not been demonstrated and is not certified** |
| Grok, Codex | Give the file paths or links | No |

There is no hosted copy. The repository is the source.

## Tests

`python -m pytest -q tests/test_dashboard_portability.py tools/tests/test_ghost6_dual_board_render.py`

They click every team, tab, runner and section on both boards for three different games, on a phone and a desktop size, with the network off, and fail on any console error. They also check missing data, changed source files and that no team is written into the code. They do not approve the look.
