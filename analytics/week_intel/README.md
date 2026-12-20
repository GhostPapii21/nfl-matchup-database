# Week intel (team, quarter, player, defense) — research context, weight 0

Automates, for every scheduled game of a week, the team / quarter / player / defense context the
Ghost6 board reads. Nothing here is a pick, price or production weight.

## Run

```bash
pip install -r requirements-test.txt -r requirements-ghost6.txt
python -m ghost6 ingest                       # once, so recall sees every lesson (fetch PR 290/291 branches first, see ghost6-ci.yml)
python -m analytics.week_intel.build --season 2026 --week 15 --out runs/week_intel_2026_wk15
#   optional: --games G1 G2  --spread-thresholds -3.5 2.5  --total-thresholds 41.5 44.5
#             --h1-spread-thresholds -1.5  --h1-total-thresholds 21.5  --as-of 2026-12-20T16:00Z  --no-players
python -m analytics.week_intel.validate --out research/week_intel_2026-12-20/validation.json   # held-out checks (~15 s)
python -m analytics.week_intel.lessons --validation research/week_intel_2026-12-20/validation.json \
    --out research/learning_memory/research_intake/week15_team_quarter_intel_20261220.json
python -m pytest analytics/week_intel/tests -q
```

Full week build: about 40 s. `nfl-pregame-packets.yml` runs it on every pregame refresh (Sun 9:30 /
2:30 / 6:30 ET etc.) and commits `runs/week_intel_2026_wkNN/`.

## Output (contract for Codex: `output_contract.schema.json`, schema id `week-intel/1`)

`runs/week_intel_<season>_wkNN/`:

| File | What |
|---|---|
| `<game_id>.json` | one game: `game`, `market_snapshot`, `teams.<TEAM>` (`scoring`, `quarters`, `coaching_by_score_state`, `players`, `defense`, `offense_vs_comparable_defenses`), `recall`, `leakage`, `provenance`, `missing_sources` |
| `slate.json` | index, `all_leakage_pass`, `blocked_by_recall`, quarter-score and player-vs-gamebook reconciliation, missing sources |
| `team_windows.csv`, `quarter_windows.csv` | flat game x team x window rows |
| `SLATE.md` | readable table per game |
| `ghost6_recall/<game_id>.json` | the mandatory pregame recall receipt |

Consumer rules:

1. `status` is always `RESEARCH_ONLY_NOT_BETTING_ADVICE`. Use Codex's own live book prices for any price.
2. `line_kind` tells you what a line is: `historical_closing_line` (each past game's own close),
   `hypothetical_threshold` (an alt number applied to past finals; no book necessarily offered it),
   `derived_threshold_not_market` (1H = half the full-game close), `pregame_snapshot` (this game's
   line at the games-file pull time). Only the first is a real market number, and its book/time are unverified.
3. `quarters.*.q2` is the second quarter alone; `first_half` = Q1 + Q2 computed separately.
4. Skip a game whose `leakage.pass` is false or which is listed in `slate.blocked_by_recall`.
5. Sacks / QB hits are event counts and per-dropback rates, never pressure. Blitz rate is FTN-charted
   (5+ rushers). Throw zones are pass lane x air-yards depth; no coverage or alignment is inferred.
6. `production_driver.validated` and every lesson's weight are false / 0 until a held-out test promotes them.

## Point-in-time rule

A past game is used only if `kickoff + 4.5 h <= as_of`, and `as_of` = the target game's kickoff. So
a 4:25 PM game never sees the same day's 1 PM results. Opponent adjustment for each past game uses
only games before that game. `leakage` in each file lists any violation (there should be none).

## Sources

Schedule, scores, lines: nflverse nfldata games (newest `games_2026_pulled_*`). Quarter scores:
official NFL gamebooks (2026), nflverse play-by-play cumulative score otherwise — the two agree on
100% of 1,716 overlapping period rows, and period sums equal every final. Player totals rebuilt
from play-by-play match gamebook targets/receptions/carries 100% and receiving yards 99.5%.
Rosters/status: nflverse weekly roster (pulled before game-day inactives). Snaps: nflverse/PFR.
