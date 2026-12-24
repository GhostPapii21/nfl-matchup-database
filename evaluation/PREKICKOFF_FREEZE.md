# Pre-kickoff freeze and the SIM V7 readiness gate

Research only. `projection_ready` stays false. Nothing here runs a simulation, calls a network, changes a flag or places a bet.

## What runs on game day

1. The clubs post inactives about 90 minutes before kickoff. `phase15.official_inactives` saves both lists.
2. The game bundle is rebuilt, so SIM V7 runs with those lists.
3. `python -m evaluation.prekickoff_freeze freeze-due` runs every 5 minutes. It freezes each game that is 60 to 90 minutes from kickoff.
4. The new folder in `evaluation/frozen_forecasts/` is committed and pushed before kickoff. Without that it never counts.
5. After the game, `python -m evaluation.readiness` grades the frozen SIM V7 picks from the saved official ESPN final.

| Command | Does |
| --- | --- |
| `python -m evaluation.prekickoff_freeze plan --season 2026 --week 16` | Lists every freeze window in UTC and ET |
| `python -m evaluation.prekickoff_freeze freeze-due` | Freezes what is due. Exit 4 if a due game was refused or earns no credit |
| `python -m evaluation.prekickoff_freeze freeze --game 2026_16_HOU_PHI` | Freezes one game. Exit 2 if refused |
| `python -m evaluation.prekickoff_freeze verify` | Checks every stored snapshot. Exit 1 on any problem |

## When a snapshot counts

All of these, each decided before kickoff:

- frozen 60 to 90 minutes before the official kickoff, and before the kickoff that actually happened
- SIM V7 from a pregame bundle whose hash matches, 100,000 trials in every script, no play-by-play from game day or later
- both official inactive lists confirmed inside the simulation
- clean program code at a known commit
- intact: every payload hash, the manifest hash, the folder name and the times agree
- committed to git before kickoff, unchanged since
- the first such snapshot of its game

A changed or deleted snapshot, or a counted game with no official final after 36 hours, blocks every market until it is fixed.

## What the gate grades

SIM V7's own picks, one per game, market and player, at FanDuel, DraftKings, Pinnacle or BetMGM prices inside the snapshot.
SIM V7 files hold percentiles, not draws, so the gate uses the smallest probability those numbers prove.
Tiers are Rico's, unchanged: Full Live is 30+ spots, 4+ weeks, +3 points, 95% interval above zero. Pilot is 30+ spots, 3+ weeks,
+2 points, 90% interval above zero. Pilot never flips P3 or `projection_ready`.
The packet baseline table is still printed, marked reference only.

## Where each part came from

| Part | On main before | Now |
| --- | --- | --- |
| Full Live rule, game-level bootstrap, NFL-49 pillars | yes | unchanged |
| Pilot tier, 90% interval | no | from #365 |
| Approved books only | no: any book counted | from #365, and applied before a line is chosen |
| Price pulled after the lock but before kickoff | no | from #365, for the packet table only |
| Packet committed after kickoff, trusted on its own timestamps | no | #365 allowed it; refused here |
| One prop at three books counted as three spots | yes | the packet table still does; SIM V7 picks count once |
| Alternate-line rule and target markets | no | from #382, on frozen forecasts |
| 80% and 90% range checks, error against a baseline | no | from #382, against the packet baseline frozen beside it |
| #382's replay, gauge and archived-quote files | no | left in #382: a replay made later is not a forecast |
| CRPS and season, last-5, last-10 comparison | no | not carried: a snapshot does not hold the draws or those baselines |
| Packet baseline can open P3 | yes | no |

## Known limits

- A push held back until the result is known cannot be seen in git. The report lists every played game that has no counted snapshot.
- A player missing from the ESPN box score is unproven, not zero. The JSON report also shows the edge if all of those had lost.
- A shallow clone has no commit times, so nothing counts there. The nightly report job already fetches full history.
