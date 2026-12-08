# Opportunity board: live track record (Nov 29, 2026)

Grades the board exactly as it looked before kickoff. For every completed game, it takes the last
`dashboard/data/<game>.json` and `pregame/direct_lines/<game>.json` committed to main at least 5 minutes before kickoff,
and grades them against ESPN's public box scores (no key). Nothing is rebuilt after the fact.

```bash
git fetch --shallow-since=2026-11-10 origin main      # history back to the first board (Nov 13)
D=research/opportunity_live_track_2026-11-29; W=$(mktemp -d); cd $W
python3 $OLDPWD/$D/extract.py .     # pregame board rows from git history -> pregame_rows.json, games.json
python3 $OLDPWD/$D/lines.py         # pregame FanDuel alt rungs + every book's main line -> pregame_lines.json
python3 $OLDPWD/$D/espn.py          # box scores -> actuals_espn.json
python3 $OLDPWD/$D/grade.py         # join -> graded.json
python3 $OLDPWD/$D/analyze.py       # -> backtest_results.json
# today's board side by side (usage model, 80-yard watch, sim_v7, book lines) as CSV + JSON:
python3 $OLDPWD/$D/today.py out <dir with *.sim_v7.json> 2026-11-29
```

The committed `graded.json`, `games.json` and `backtest_results.json` are the weeks 10-12 run (31 games, 503 graded
player-games; WAS-NYG week 10 had no board before kickoff). Players with no box-score line are left out, not counted as 0.

## Results, weeks 10-12

| Usage model (Opportunity tab) | Player-games | Said | Hit | Brier | Brier, flat |
| --- | --- | --- | --- | --- | --- |
| Receiving 80+ | 383 | 9.0% | 9.4% | 0.075 | 0.085 |
| Receiving 100+ | 383 | 4.9% | 4.4% | 0.036 | 0.042 |
| Rushing 80+ | 120 | 16.3% | 19.2% | 0.118 | 0.155 |
| Rushing 100+ | 120 | 9.1% | 11.7% | 0.090 | 0.103 |

- Receivers are on target; backs run 3-6 points low at every threshold, and backs with a 55+ median beat it by 13.6 yards.
- On book main lines of 60+ yards our median sat 12-18 yards under the line, yet results landed at or above it (overs
  still hit about half the time). The book's line was closer to the result than our median for every line of 40+.
- Stars (weeks 11-12): 3 stars hit 80+ in 6 of 7, 2 stars 6 of 15, 1 star 5 of 21.
- FanDuel alt rungs (weeks 11-12): receiving 80+ Brier 0.103 FanDuel / 0.105 ours / 0.102 blend; rushing 80+ 0.155 /
  0.184 / 0.167. Flat-betting every receiving alt over from 70 to 100+ lost 27-43%.

Suggested fixes, in order: refit the volume correction by tier so stars and lead backs are not shrunk; recalibrate
rushing chances on 2025-26; weight the book more for backs; add route participation; feed sim_v7's pass-attempt
distribution into volume; keep re-running after inactives; grade every week with these scripts. Research only.
