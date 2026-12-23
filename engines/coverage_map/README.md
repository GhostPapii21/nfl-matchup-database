# Defensive zone coverage map

One page per slate: pick a game and a defense, see its lineup on a field, a heat map of the zones where it gives up yards, the
offense's usual personnel, position ranks, and the one or two receivers the soft spots point to.

    python -m engines.coverage_map.build --week 16 --also 2026_15_NE_KC --out runs/coverage_map/index.html

Needs pandas and pyarrow. Pulls fresh nflverse, PFR charting and Sharp Football free tables. Re-run after new injury reports,
which decide who is drawn.

- `model.py`: zones (air yards: behind <0, short 0-14, intermediate 15-24, deep 25+), ranks (1 = fewest allowed), picks.
- `backtest.py`: walk-forward check of the picks, saved as `backtest_<season>.json`.
- `turf.jpg`: background artwork only (Higgsfield). Every number and position is drawn from data.

Backtest, weeks 6 on, 2024 to 2026 pooled. A big game is 1.5 times the player's average and at least 20 yards over it.

| Pick | n | Big game | Other regulars | Difference, 95% CI |
|---|---|---|---|---|
| Breakout candidate | 594 | 24.1% | 19.4% | +1.0 to +8.4 points |
| Edge | 684 | 18.6% | 20.0% | -4.7 to +1.8 points |

The snap-share filter was added after a first look at these same seasons (without it, breakout was 21.5% against 18.0%), so the
breakout result still needs fresh weeks. Neither pick was tested against book prices or closing lines. Not an input to any model
or bet card.

The page opens on a quick view: a four-line read, yards given up by position, and a map that shows only yards and rank. Tap a player
for his full line, open a folded section for its numbers, or press Full detail for every label, the quarterback layer and every section.

## Who is drawn

Latest depth chart, minus anyone off the active roster, out or doubtful. ESPN's live injury list is read next to the official report,
because the official one posts days later (it still had Mason Rudolph starting after he was ruled out). A quarterback who did not
throw the most passes in his team's last game is called out with ESPN's latest line on him.

`roles.py` then checks the chart against snap counts. A listed backup moves up only when he had at least 20 points more of the snaps in the
last game and over the last two, and the starter played in both, so a starter coming back from injury keeps his spot. Checked on weeks
5 to 15 of 2026 (`python -m engines.coverage_map.roles`, `roles_check.json`): the chart alone named the men who led their group in
snaps 88.0% of the time, with the rule 88.5% (43 moves in 3,635 spots). A small gain on the same weeks the rule was written on. Moves
of 20 points or more and questionable players are listed in every brief and marked on the page.

## Defenders, last seven games

`defenders.py` shows what each corner, linebacker and safety allowed over his last seven games, ranks him among this week's drawn men at
his position, and averages each group by team. The source is Pro Football Reference charting. PFF was asked for and is not used: its
terms bar extracting its data by any means (exports and copying included), giving it to AI tools, or republishing it, and this repo is
public. Check (`python -m engines.coverage_map.defenders`, `defenders_check.json`, 2022 to 2026, earlier games only):

| Position | Defender-games | Worst quarter, last seven | Same men, next game | Everyone else, next game | Gap, 95% CI |
|---|---|---|---|---|---|
| CB | 2,321 | 50.4 yards | 37.7 | 33.9 | +1.2 to +6.8 |
| LB | 1,998 | 36.3 | 28.3 | 21.2 | +4.7 to +9.5 |
| S | 1,915 | 39.4 | 27.2 | 26.0 | -1.9 to +3.9 |

So a weak corner or linebacker carries over a little, a weak safety is not proven, and seven games is no better than the season average.

Under the map, each weak defender's last seven games sit next to that offense's top two producers that day. Charting gives what he
allowed, not to whom, so the names are who produced in the game, never proof of who beat him.

`mismatch.py` rings the receiver, tight end and back most likely to draw the weak defenders (coverage estimate times how far each man is
above his position's average, times targets). Checked on 2,509 player-games from 2025 and 2026 (`mismatch_check.json`): the softest
quarter finished 1.7 yards under their own average, everyone else 1.0 under (95% CI of the gap -3.5 to +2.0). It shows where to look and
is not proven to pick breakouts, so it does not change the green picks or any projection.

## Quarterback, routes and who covers whom

`layers.py` puts these on every matchup, and the page, `coverage_map.md` and `packet.json` all carry them with a table of what each
layer is, how current it is and what is missing.

| Layer | Label | Source | Limit |
|---|---|---|---|
| Listed starter's last seven games (10+ dropbacks), by zone | Measured | nflverse play-by-play, FTN, Next Gen Stats | Games from last season are counted out loud |
| Routes thrown to each receiver | Measured | NGS charting in nflverse participation | Current season not posted until it ends; throws only, not every route run |
| Who likely covers him | Estimated | PFR targets per defender, credited break-ups by position, depth and side | Assignments are not public. Tackles are not used: a tackler is not the man in coverage |

`python -m engines.coverage_map.layers` re-checks the coverage estimate on weeks it had not seen (`covers_check.json`). From week 6
of 2026, on 937 credited break-ups: first choice right 27.0% against 18.6% for naming the most targeted man (95% CI of the gain
+5.4 to +11.5 points), top three 56.1% against 45.6% (+6.9 to +14.3). Break-ups are not all coverage snaps, and it has not been
tested on yards or prices. None of the three layers feeds the matchup % or any projection.

## Always part of a breakdown

`pregame.build_packets` calls `attach.py`, so every packet has `coverage_map.md`, a "Coverage map" section in `brief.md` and
`packet.json["coverage_map"]`. If a feed is down the packet says NOT AVAILABLE and why. MASTER_PROMPT.md and
pregame/ANALYST_PROMPT.md make the map a required step.

## Finished games and the learning loop

    python -m engines.coverage_map.postgame --season 2026

- `postgame.py`: for every finished game and defense, what each zone gave up against what earlier weeks led us to expect, how the
  pre-game picks did, and findings from Next Gen Stats, FTN and PFR charting. Writes `data/historical/coverage_map/<season>.json`
  and one recall note per defense in the research intake (weight 0), which the pregame recall already reads.
- `finished.py`: the same games drawn on the page, with the players who took snaps that day.
- `carryforward.py`: does a finding say anything about the next game? 2024 to 2026, 99% intervals, all seasons must agree.

| Finding | Next game | 99% interval | Verdict |
|---|---|---|---|
| A zone leaked (1,087 of 13,800) | +2.3 yards in that zone over the average before the leak | +0.5 to +4.0 | repeats |
| Same leak, against the average that includes it | -1.8 yards | -3.5 to -0.1 | the season average already has it |
| Open but not paid (182 of 901) | +3.4 yards | -4.3 to +10.9 | not proven |
| Catchable yards left (194 of 3,623) | -6.0 yards | -11.7 to +0.2 | not proven |
| Attacked defender (1,025 of 7,361) | -1.4 yards allowed | -3.8 to +1.1 | not proven |
| Blitz, play-action, motion gaps; rush and completion over expected | correlations -0.05 to +0.08 | all cross 0 | not proven |

The first version of this test used a baseline that included the flagged game, which fakes a bounce-back; it was fixed after that
first look. The receiver rows count only players targeted again in the next game.

Limits: 2026 snap alignment, slot rate and coverage assignments are not public. Player spots are standard for the formation, the
slot receiver is the one with the shortest average target, and 4-3 teams are fitted into the 3-4 view.
