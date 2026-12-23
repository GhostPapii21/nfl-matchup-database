# Free evidence and certification for the NFL dual boards (Week 16, 2026)

Run at 4:28 PM ET, December 23, 2026. Base: `33ed305ac`.

This certificate covers data completeness only. It does not certify a prediction, a price or a bet. Production weight is 0 and `projection_ready` stays false.

## Before and after

| Check | Before | After |
|---|---|---|
| Existing strict gate, complete games | 0 of 16 | **0 of 16 (unchanged)** |
| Free evidence certificate: PROVISIONAL | did not exist | **6 of 16** |
| Free evidence certificate: FINAL | did not exist | **0 of 16** |
| Free evidence certificate: BLOCKED | did not exist | **10 of 16** |

The 0/16 strict gate is **not** cleared. It requires routes run and play-level pressure, which we found in no free source. The new certificate is a separate, narrower check shown beside it.

- **Provisional:** HOU at PHI, GB at CHI, BUF at DEN, LA at SEA, CIN at IND, WAS at MIN.
- **Blocked:** ARI at NO, CAR at PIT, CLE at BAL, JAX at DAL, LAC at MIA, NE at NYJ, NYG at DET, SF at KC, TB at ATL, TEN at LV. All ten were waiting for their Week 16 injury reports. LAC at MIA and TB at ATL also have a starting quarterback conflict.
- **Final is 0 by design today.** Official inactives come out about 90 minutes before kickoff, and the first game is at 8:15 PM ET on December 24.

## How it works

1. `tools/dual_board_evidence_inputs.py` pulls injuries, depth charts and official club quarterback announcements. A failed pull deletes the old file, so stale data cannot pass as current.
2. `tools/dual_board_evidence.py` builds the maps from plays before the target week: 12 passing zones (left, middle, right by four depths) and 7 rushing lanes. Middle runs never have a gap in the source, so they are their own lane. Plays with missing location are counted as unknown, not guessed.
3. `tools/dual_board_evidence_verify.py` recounts every cell from the raw files. It shares no code with the producer.
4. `tools/dual_board_certify.py` sets the stage.
   - **PROVISIONAL** needs verified maps, a current roster, a current injury report and a settled starting quarterback.
   - **FINAL** also needs a printed official inactives list for both teams, seen before kickoff. A certificate that is edited, expired or made for a different board is not honored.
5. `tools/weekly_snapshot_archive.py` keeps dated, hashed copies of free weekly feeds. Paid hosts are refused. Copies that may not be republished stay in a git-ignored folder.

Routes run and play-level pressure are marked `UNAVAILABLE`. They do not block the new certificate, and the prediction ranges are widened. The widening covers all missing information together; it does not isolate the effect of routes or pressure.

## Walk-forward results

Settings were tuned on 2025 Weeks 5–18 and tested on 2026 Weeks 5–15 (160 games). Lower is better.

| Question | League average | Best simple average | Zone or lane map | Verdict |
|---|---|---|---|---|
| Where passes go (log loss, 10,074 attempts) | 2.29419 | n/a | 2.29012 | Real but tiny gain: −0.00407 (95% range −0.00618 to −0.00192) |
| Where runs go (log loss, 8,423 runs) | 1.85626 | n/a | 1.83798 | Small gain: −0.01828 (−0.02304 to −0.01334) |
| Yards per pass (RMSE) | 1.9228 | 1.8733 | 1.8883 | **No gain** over simple averages |
| Yards per run (RMSE) | 1.1834 | 1.1647 | 1.1753 | **Worse** than simple averages: +0.02466 in squared error (0.00141 to 0.04819) |

Coverage of the 80% ranges, before and after widening:

| Range | Before | After |
|---|---|---|
| Pass share by zone | 78.7% | 81.0% |
| Yards per pass | 79.6% | 80.7% |
| Run share by lane | 71.3% | 80.0% |
| Yards per run | 83.8% | 83.8% |

**Plain reading:** the maps describe where a team throws and runs. They are not a yardage edge and should not move a yardage projection. No betting return was tested.

## Three rounds of self-critique

### Round 1: does it improve prediction, or just turn red to green?

- **Attack:** a green label could be mistaken for a better model. **Evidence:** the yardage results above show no gain. **Fix:** the strict gate is unchanged, production weight is 0, and every certificate carries the data-only wording.
- **Attack:** raw quarterback maps overfit. **Evidence:** the raw map scored 2.32400, worse than the league average of 2.29419. **Fix:** maps are pulled toward the league average, which brought the quarterback map to 2.29078.
- **Attack:** the defense passing map may be noise. **Evidence:** its gain was not significant (−0.0005, range −0.00129 to 0.00027), and tuning chose the strongest shrinkage available. It is kept as description only.

### Round 2: leakage and causality

- **Attack:** target-week or future plays could enter the maps. **Evidence:** we added 5,391 poisoned plays labeled Week 16 and Week 17. All 5,391 were dropped and the maps were identical.
- **Attack:** an old archive could be labeled complete but be missing games. **Evidence:** one pull marked complete through Week 12 was missing games, which changed 74 of 672 defense cells. **Fix:** any pull missing an earlier game is refused.
- **Attack:** the roster file's inactive flag is only known after kickoff. **Fix:** a roster carrying that flag for either team in the game is refused.

### Round 3: hidden fallbacks, small samples and failure modes

- **Attack:** the existing inactives parser can mark a bad list as OK. **Evidence:** 19 of 35 archived files were marked OK. Names from printed lists were right 68 of 75 times; names picked out of article prose were right 137 of 251 times. **Fix:** FINAL needs a printed list for both teams. Only 3 of those 19 files now pass (CIN at WAS, BUF at GB, TB at BAL). TB at BAL still missed two inactive players, so a passing list can be incomplete.
- **Attack:** a quarterback with little history could look precise. **Evidence:** the Week 16 board has one listed starter with 0 prior attempts (PIT) and one with 40 (ARI). **Fix:** PIT uses the league average and ARI is pulled most of the way toward it. Both use the wider small-sample ranges and carry a visible warning.
- **Attack:** the depth chart alone could pick the wrong quarterback. **Evidence:** its first quarterback matched the first passer in 254 of 274 team-games (92.7%; some misses are trick plays). **Fix:** two sources must agree, or an official club or NFL.com article must settle it. The board was wrong for PHI and ARI, and the depth chart was wrong for NO.

The 92.7% check and the inactives name comparison were one-off checks. They used an upstream depth chart file and postgame roster labels, and no script for them is included here.

## Blocker log

| Blocker | Tried | Result |
|---|---|---|
| Routes run | nflverse 2026 participation file | Returns 404, so no free play-level source was found. Marked `UNAVAILABLE`. |
| Play-level pressure | nflverse participation file, FTN charting, ESPN win rates | No play-level pressure found. ESPN publishes free season-to-date team and player win rates, not plays. It could be a later team-level input. Marked `UNAVAILABLE`. |
| Injury reports for 10 games | nflverse and NFL.com | Not published at 4:28 PM ET. Rerun after they post. |
| MIA starting quarterback | Board (McCord), depth chart (Willis), Dolphins transcripts through December 21 | Media report Willis, but no official club article was found. Stays blocked. |
| ATL starting quarterback | Board, depth chart, roster | Daniel Jones is still listed on the practice squad. Stays blocked until the sources agree. |
| Official inactives | NFL.com and club pages through the existing parser | Not published yet. The parser is unreliable on prose; #348 and #353 are related. |
| `SF at KC`, `JAX at DAL` and other late games | Same feeds | Only the missing injury report blocks them. |

## Official totals check

- All 224 games through Week 15 match the game books on team attempts, completions, passing yards and carries.
- All 531 individual passer lines match.
- One rushing total differs by 1 yard (`2026_08_NE_MIA`).

## Tests

- Related suite: 154 passed, 1 skipped. This includes the new tests and the Tactical V5 and Rushing V4 golden locks (5 passed).
- Wider suite: 535 passed, 1 skipped, 1 failed. The failure (`ghost6/tests/test_integration.py::test_health_report_is_honest`) and two test files that could not load (`test_graphql.py`, `test_film_continuity.py`) come from the `graphql` package not being installed on this machine.

## Limits

- Nothing reruns this automatically. No workflow was changed, so it must be run by hand after injury reports post and again after inactives post.
- A provisional certificate can rest on a practice report before game statuses are out. Those games carry a `PRACTICE_REPORT_ONLY` warning.
- The Codex CLI was out of usage until December 27, so this code was written directly instead of through Codex.

## Rerun

```
python3 -m tools.dual_board_evidence_inputs --week 16 --out research/dual_boards/evidence/2026_week16/inputs --announcement GAME,TEAM,OFFICIAL_URL
python3 -m tools.dual_board_certify --week 16 --cutoff $(date -u +%Y-%m-%dT%H:%M:%SZ) --inputs research/dual_boards/evidence/2026_week16/inputs --out research/dual_boards/evidence/2026_week16
```

Exit code 4 means at least one game is blocked.
