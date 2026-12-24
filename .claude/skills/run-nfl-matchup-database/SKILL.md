---
name: run-nfl-matchup-database
description: Build, run, drive, screenshot and test the NFL matchup database (GHOST6) locally. Use when asked to run or start the game board, the tactical or rushing board, the GraphQL server, the SQLite queries, the slip coach or the daily brain, to take a screenshot of a board, or to check that a change works in the real app.
---

Python research repository with three things to run: HTML boards, a GraphQL server and command-line tools. Drive all of
them with `.claude/skills/run-nfl-matchup-database/driver.py`. It uses committed data only: no network, no API keys.
All paths are relative to the repository root. Output goes to `/tmp/nfl-run/`, screenshots to `/tmp/nfl-run/shots/`.

## Setup

```bash
python3 -m venv /tmp/nfl-venv
/tmp/nfl-venv/bin/pip install -q -r requirements-test.txt -r requirements-ghost6.txt
```

The browser steps need `node`, with Playwright and Chromium. Claude Code cloud sessions already have them; do not install them again there.

## Run (agent path)

Everything at once, about 15 seconds. Exit 0 and `SMOKE PASSED` mean it works:

```bash
/tmp/nfl-venv/bin/python .claude/skills/run-nfl-matchup-database/driver.py smoke
```

Then open the screenshots `home.png`, `game_players.png`, `tactical.png` and `rushing.png` and look at them.

One piece at a time:

```bash
D=.claude/skills/run-nfl-matchup-database; PY=/tmp/nfl-venv/bin/python
$PY $D/driver.py board --week 16                # -> /tmp/nfl-run/board.html
$PY $D/driver.py dual 2026_16_SF_KC             # -> /tmp/nfl-run/2026_16_SF_KC_{tactical,rushing}.html
$PY $D/driver.py api '{ games(season: 2026, week: 16, first: 2) { totalCount edges { node { gameId } } } }'
```

Click through any page. One command per line; it stops at the first failure and saves `FAIL.png`:

```bash
node .claude/skills/run-nfl-matchup-database/browse.cjs /tmp/nfl-run/board.html /tmp/nfl-run/shots 390x844 <<'EOF'
click .howto [data-knowball-on]
click #home .gtile[data-enter="0"]
click [data-tab="injuries"]
ss phone_injuries
EOF
```

| command | does |
|---|---|
| `click SEL`, `wait SEL`, `press KEY` | act; SEL is any Playwright selector, first match |
| `fill SEL => TEXT`, `select SEL => VALUE` | inputs |
| `text SEL`, `count SEL`, `eval JS` | print what is there |
| `ss NAME [SEL]` | screenshot the window, or one element |

## Direct invocation

Most changes touch Python, not a page. These need no server:

```bash
PY=/tmp/nfl-venv/bin/python
$PY prepare.py                                            # unpacks the SQLite file, needed before query.py
$PY query.py --sql 'SELECT game_id,date,status FROM games ORDER BY date DESC LIMIT 2'
OMP_NUM_THREADS=1 $PY -W ignore -m engines.intelligence.brain run --ideas 0    # dry run of the player model, about 25 seconds
echo '{"tickets":[{"name":"A","legs":[{"game_id":"2026_16_HOU_PHI","player":"Nico Collins","market":"rec_yds","line":50}]}]}' > /tmp/nfl-run/t.json
$PY -m rico_slips.coach before /tmp/nfl-run/t.json
```

## Test

```bash
/tmp/nfl-venv/bin/python -m pytest -q -p no:cacheprovider test_*.py            # 3 seconds
/tmp/nfl-venv/bin/python -m pytest -q -p no:cacheprovider rico_slips/tests     # 1 second
/tmp/nfl-venv/bin/python -m pytest -q -p no:cacheprovider tests/test_dashboard_portability.py   # every board control, in the browser
```

`scripts/test_offline.sh` lists every suite. Each line is a separate pytest run because the suites resolve imports from
their own folders, so one `pytest .` does not work. In sequence they are slow: run the lines you need in parallel.

## Gotchas

- **`python -m dashboard.build` is not how to look at the board.** It downloads data and rewrites the tracked `dashboard/data/*.json`. `driver.py board` renders the committed files with the same `render_site`.
- **A guide covers the board on the first visit, and a tour covers the player cards.** Every new browser is a first visit. Click `.howto [data-knowball-on]` first: it turns off both.
- **Tiles are not in file order.** They are grouped by kickoff window. `data-enter="N"` is the index in the sorted `dashboard/data` file names, so use it instead of the position on screen.
- **The dual boards take their game id from the file name** and need a committed bundle under `game_artifacts/2026/week_NN/`. The driver unpacks the newest pregame one.
- **Never run `python -m tools.ghost6_dashboards rehash` to clear a hash failure.** The two boards are locked to an approved look; a failure there means the renderer changed.
- **`brain run --write` changes the learning state in `research/`.** Leave `--write` off to try something.
- **`rico_slips.coach before` can say `OK` for a player who is OUT, or for legs it could not check.** Read the line for each leg, and check `research/learning_state/availability/latest.json` yourself until that is fixed.
- **The GraphQL server has no open mode.** It takes a JSON map of token hashes in `GHOST6_GRAPHQL_TOKENS`. The driver makes a throwaway token for each run.

## Troubleshooting

- **`ModuleNotFoundError: No module named 'graphql'`**: only `requirements-test.txt` was installed. Install `requirements-ghost6.txt` too.
- **`UNAUTHENTICATED`**: the request had no bearer token, or its hash is not in `GHOST6_GRAPHQL_TOKENS`. Use `driver.py api`.
- **Board header says `updated Invalid Date`**: `render_site` got something other than an ISO time as its second argument.
