# One model

One run, one set of numbers. `python -m one_model run GAME` fires every part in this order, checks that they agree, and writes `runs/one_model/GAME/BREAKDOWN.md`.

| # | Part | What it answers | File |
|---|---|---|---|
| 1 | Who is playing | Quarterback, who is out, who is unsettled | `lineup.py` |
| 2 | What past games taught us | Lessons that fit these teams, and whether they held up | `memory.py` |
| 3 | Weather and conditions | Weather, roof, rest, travel, line | `conditions.py` |
| 4 | **Leak Finder: air** | Where the quarterback threw in his last 7 games, against the zones this defense has given up since week 1, and the defender likely there: gives up yards, limits, or average | `air_leak.py` |
| 5 | **Leak Finder: ground** | Where the back runs, against where the defense gives up the most | `ground_leak.py` |
| 6 | Opportunity | Targets, target share, carries, snaps, work left by absent players | `opportunity.py` |
| 7 | Pressure, coverage, sustaining drives | Blitz, pressure, man and zone, third downs | `pressure.py` |
| 8 | Game randomness | How the script could break and who depends on it | `randomness.py` |
| 9 | Projections | The learned forecast, frozen before kickoff (`engines/intelligence/brain.py`) | `projection.py` |
| 10 | Edges and breakout candidates | Where the parts line up on one player | `edges.py` |
| 11 | Slips | FanDuel rungs priced off those same projections. Always last | `slips.py` |

Then the loop closes: `live.py` checks the play-by-play against the projections after each quarter and drafts lessons, `learn.py` grades the game, keeps the lessons that held, and hands them to part 2 of the next run.

## Commands

    python -m one_model run --next 2 --refresh     fresh prices, status and projections, then every game in the next 2 hours
    python -m one_model run GAME                   read what is saved (about 5 seconds)
    python -m one_model run GAME --as-of TIME      as it would have looked then
    python -m one_model.live GAME --write          during the game
    python -m one_model.learn GAME --write         after the final

GitHub Actions does this by itself: `nfl-one-model.yml` before kickoff, `nfl-final-watch.yml` during and after.

## Rules

- **One set of numbers.** Only `brain.py` makes a projection. A slip leg that does not rest on it blocks the run.
- **Nothing from the future.** A part that reads a file made after the run's time blocks the run.
- **A broken or missing part is named.** No lineup or no projection means no slip.
- **An explanation is not a number.** The Leak Finder, pressure, script and lessons say why. They move a projection only after `brain.judge()` accepts them on games they had not seen.
- `contract.py` is what every part receives and returns.

## What has been tested

| Part | Result | Record |
|---|---|---|
| Projections | See `research/learning_state/brain/REPORT.md` | scored on every finished game |
| Leak Finder | Does not improve the projections. 2025 and 2026 disagreed for both air and ground. "Limits" carried over to the next game for linebackers only | `leak_check.json`, `leak_study.py` |
| Slip chances | Tie FanDuel's price on 16,278 rungs. No profit shown | `slip_check.json`, `slip_study.py` |
| In-game reads | Early ones are weak: 2 of 8 first-quarter drafts held to the final | `research/learning_state/one_model/` |

Older routes stay for comparison and are not numbers of record: `rico_slips/generate.py` (engine medians) and the simulations inside `tools.ghost6_game_bundle`.
