# Grading and lock-evidence blockers, Dec 23, 2026

Research only. Not validated. Not betting advice. `projection_ready` is unchanged (false).

Base: `main` at `33ed305ac`. The gate is the one proposed in draft PR #365 (approved books only, quote strictly before kickoff,
Pilot and Full Live tiers), run unmodified from commit `451df184c` against this tree. That code is not part of this branch.

## Result

**No market passes Pilot or Full Live.** More evidence made the picture worse, not better.

Unseen games only (week 10 on), FanDuel, DraftKings, Pinnacle and BetMGM only. No Pinnacle row was eligible, and
BUF@NYJ (week 10) is the one locked game with no eligible spot.

| Market | Before: spots / games | Edge (pts) | 90% CI | 95% CI | After: spots / games | Edge (pts) | 90% CI | 95% CI | Weeks | Pilot | Full Live |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 739 / 21 | -2.56 | -8.01 to 3.09 | -9.06 to 4.19 | 1841 / 39 | -4.94 | -8.52 to -1.3 | -9.14 to -0.61 | 10,11,12,13,14,15 | FAIL | FAIL |
| prop:carries | 0 / 0 | - | - | - | 0 / 0 | - | - | - | - | FAIL | FAIL |
| prop:passing_yards | 0 / 0 | - | - | - | 0 / 0 | - | - | - | - | FAIL | FAIL |
| prop:receiving_yards | 301 / 15 | 2.42 | -5.19 to 9.66 | -6.69 to 10.98 | 740 / 38 | -3.24 | -8.62 to 2.06 | -9.61 to 3.06 | 11,12,13,14,15 | FAIL | FAIL |
| prop:receptions | 273 / 15 | -5.45 | -13.48 to 3.42 | -15 to 5.28 | 677 / 38 | -7.14 | -12.22 to -1.87 | -13.14 to -0.89 | 11,12,13,14,15 | FAIL | FAIL |
| prop:rushing_yards | 115 / 14 | -8.67 | -23.54 to 4.91 | -26.41 to 7.54 | 341 / 38 | -4.93 | -13.04 to 3.15 | -14.63 to 4.69 | 11,12,13,14,15 | FAIL | FAIL |
| team:moneyline | 13 / 12 | -8.05 | -27.28 to 10.42 | -30.62 to 13.48 | 25 / 23 | -2.58 | -16.85 to 11.66 | -19.61 to 14.36 | 10,11,12,13,14,15 | FAIL | FAIL |
| team:spread | 24 / 17 | 10.52 | 0.09 to 21.96 | -1.92 to 24.6 | 37 / 29 | 4.82 | -4.82 to 15.24 | -7.13 to 17.3 | 10,11,12,13,14,15 | FAIL | FAIL |
| team:total | 13 / 11 | -21.5 | -42.37 to -2.86 | -43.33 to -2.22 | 21 / 19 | -14.04 | -29.48 to 2.04 | -32.22 to 4.85 | 10,11,12,13,14,15 | FAIL | FAIL |

Pilot needs 30+ spots, +2 points, 90% CI above zero and 3+ weeks. Full Live needs 30+ spots, +3 points, 95% CI above zero and 4+ weeks.

Exclusions before: `{"no_real_price":20,"result_not_reproduced_from_final":319,"push_or_unknown":3813,"duplicate_exact_wager":24,"unapproved_book":1181,"no_elected_scored_priced_lock":2265}`
Exclusions after: `{"no_real_price":24,"result_not_reproduced_from_final":86,"push_or_unknown":5281,"duplicate_exact_wager":47,"unapproved_book":2167,"no_elected_scored_priced_lock":2265}`

The gate that is on `main` today also passes nothing: 679 spots at -5.56 before, 796 spots at -8.94 after. It does not filter by book.

## What changed

1. **18 missing grading files.** The 16 reported, plus DET@MIN and NE@KC, whose Week 15 locks were scored later. Each was graded by the
   existing grader from the newest packet both generated and committed before kickoff.
   Cause: `nfl-season-data.yml` checks out one commit, so the grader sees only the current packet, which was refreshed after kickoff, and
   refuses. The error is discarded. The workflow is not changed here; draft PR #374 changes other grading workflows and the packet lookup.
2. **20 official ESPN finals**, added to `market_evidence_final/` by `python -m grading.recover_finals --write`. Each matches its lock on
   event, teams, kickoff and final score. No earlier capture, lock, score or packet was edited.
3. **Name suffixes.** ESPN prints "James Cook III" and "Aaron Jones Sr."; books and nflverse drop the suffix. The ESPN lookup now ignores it
   when the team matches and exactly one player fits.
4. **Starting quarterbacks.** `data/qb_starter_evidence/<game>.json` holds sourced club statements that sim_v7 checks against the forecast time.
   HOU@PHI now uses Tanner McKee (club injury report: Joe Milton III OUT). Two other games already configured, but with the wrong starter:
   ARI@NO (board: Kedon Slovis, starter: Carson Beck) and LAC@MIA (board: Kyle McCord, starter: Malik Willis). 16 of 16 now configure.

   All 16 ran end to end at 100,000 trials with the Monte Carlo and possession methods. BUF@DEN's rare underdog-chases script reached 30,084.
   The third method, bias, refused in every game: its calibration file was fitted on engine 7.0.0, not the current engine. That was already
   true on `main` and is still open.

## The 319 rows

| Outcome | Rows |
|---|---|
| Now reproduced from an official final | 251 |
| Week 10 WAS@NYG: final is saved, but the PR #365 check has no kickoff fallback for props | 45 |
| Player on the field with a zero stat; ESPN does not list him, so it cannot confirm | 20 |
| Jameson Williams, CHI@DET: nflverse 59 yards, ESPN and the NFL game book 68 | 3 |

The 45 clear with one line in PR #365, `evaluation/market_evidence.py`, `_verified_result`:

```diff
-                             _utc(final.get("kickoff_espn_utc")), cache)
+                             _utc(final.get("kickoff_espn_utc")) or _utc(row.get("kickoff_utc")), cache)
```

With it the gate reads 1886 spots at -4.67 points, and still nothing passes. The backfilled games add 18 more zero-stat rows, so 86 rows
remain in this exclusion.

## Arguing against this work

**1. Leakage.** For all 18 games the packet's generation time, commit time, quote times and closing quotes are before the earlier of the lock and
actual kickoffs. The 39 packets behind the 1,841 spots were re-hashed from git and re-checked. All 739 earlier spots survive unchanged.
Weak point: 550 spots in 11 older games cite a packet committed after kickoff, so their timing rests on the packet's own timestamps. Dropping
them leaves 1,291 spots at -4.79, and nothing passes.

**2. Edge cases.** Every admitted prop has the same stat in nflverse and ESPN. All spots are FanDuel (636), DraftKings (620) or BetMGM (585).
Pushes and players with no confirmed snap stay out, and repeated wagers are removed. The 18 files match the independent regrade on PR #374 on
market, player, book, side, line, price, result and actual. Weak point: leaving out zero-stat players removes mostly losing overs. Adding the 38 rows back
moves the total from -4.94 to -5.66, so the exclusion flatters the model.

**3. Sample size and root cause.** Spread looked close to Pilot before (+10.52, 90% CI above zero, 24 spots). With 37 spots it is +4.82 with a CI
from -4.82 to 15.24, and on the strict subset it is -2.14. Moneyline and total still have under 30 spots. One prop counts once per
book, so 1,841 is not 1,841 independent bets; the intervals resample whole games. Week 15 is +6.65 and Weeks 10 to 14 are all negative.
This gate grades the packet's baseline side on every listed prop. It does not grade sim_v7 picks or any edge threshold, so it says
nothing for or against sim_v7.

## Still open

- 2,265 decided rows belong to games with no lock taken before kickoff. That cannot be fixed after the fact.
- The scheduled grading job will keep missing games until it fetches history.
- PR #374 adds the same 18 grading files. The grades match; `graded_utc`, source retrieval times and the closing-line history inside
  `edge_rule` differ, so whichever PR merges second will conflict on those files.
- The HOU@PHI board lists Saquon Barkley as Questionable; the club report says OUT. Refresh the board before using that simulation.
- The QB files cover this week's three known mismatches. A new change needs a new file or a refreshed board.

## Tests

`scripts/test_offline.sh`: 2,300 passed, 50 skipped, 0 failed on `main`; 2,322 passed, 50 skipped, 0 failed here (22 new tests).
PR #365's gate tests with this branch's grading code and tests: 113 passed.
