# What the graded games teach: breakout triggers, case studies, markets for slips (2026-12-07)

Research, plus one new package: `sweetspot/` (section E) adds a confidence board and tiered slips that run off any
engine's numbers. It changes no existing model or default. Rico's questions (12-07): learn from the graded
games, find patterns in games and players, understand how the books move (teams, weather, environment), find pre-game
signs that a player will break out, explain the week-13 cases, explain why target counts swing, how QBs handle the
blitz on 3rd/4th down, and rank which markets we do best and worst in so slips are built from the right ones.

## How it was tested (so the answers can be trusted)

- **The graded games are the case file, not the test.** 42 games (weeks 10-13) have props graded from pre-kickoff
  packets. That is ~650 FanDuel props: enough to show what happened, not enough to prove a trigger. Any trigger that
  looks good in 42 games will look good partly by luck.
- **So every trigger was tested on three seasons of FanDuel lines** (15,451 main lines with results: 2024 and 2025
  full seasons, saved Odds API bodies about 14 min before kickoff; 2026 weeks 3-13 from the odds history). Triggers and
  thresholds were written down first and tuned only on **2024**. **2025 and 2026 are held out.**
- A trigger "holds" only if it points the same way in 2024, 2025 and 2026 and the held-out confidence range excludes "no
  effect". Then we check whether it **pays at FanDuel's price**, because a real pattern the book already prices is no
  help.
- Breakout = cleared the line by 50%+ and 15+ yards (receptions: line + 3). Suppressed = half the line or less.
- Every input is something known before kickoff: last-8-game role and stats, team total and spread, the opponent's
  yards allowed in earlier weeks, wind/dome, rest. Teammates out and the starting QB are known at inactives
  (~90 min before kickoff); in the data they are inferred from the play-by-play (see `build.py`).

## E. Where the hit rate has to be to make money, the sweet-spot board, and tiered slips (12-07, latest)

### E1. Hit rate needed per market and rung at FanDuel's posted price

`breakeven.py` -> `breakeven_singles.csv`, `breakeven_slips.csv`. Prices = every 2026 FanDuel alt-over rung we saved
(last snapshot before kickoff, weeks 6-13; receptions alt ladders only weeks 6-9). Break-even = 1 / decimal odds of
the posted price (no de-vig, because that is the price you bet). "Model" = pre-game packet calls (42 graded games) that
said over at that exact FanDuel rung, graded at its real price. **FanDuel's alt ladders only sell overs**, so an
"under line+10" call cannot be bet there.

| market | rung | typical FD price | break-even | need for +5% ROI | need for +10% ROI | model hit (n) | model ROI |
|---|---|---|---|---|---|---|---|
| rec yds | line-15 | -360 | 78% | 82% | 86% | 73% (197) | -7% |
| rec yds | line-10 | -250 | 71% | 75% | 79% | 67% (203) | -6% |
| rec yds | main | -113 | 53% | 56% | 58% | 50% (204) | -7% |
| rec yds | line+10 | +178 | 36% | 38% | 40% | 39% (61, thin) | 0% |
| rec yds | line+15 | +240 | 29% | 31% | 32% | 31% (29, too thin) | -13% |
| rush yds | line-15 | -380 | 79% | 83% | 87% | 71% (87, thin) | -7% |
| rush yds | line-10 | -275 | 73% | 77% | 81% | 68% (80, thin) | -6% |
| rush yds | main | -113 | 53% | 56% | 58% | 50% (78, thin) | -6% |
| rush yds | line+10 | +198 | 34% | 35% | 37% | 21% (28, too thin) | -46% |
| rush yds | line+15 | +280 | 26% | 28% | 29% | 25% (16, too thin) | -24% |
| receptions | line-2 | -750 | 88% | 93% | 97% | no priced calls | |
| receptions | line-1 | -310 | 76% | 79% | 83% | no priced calls | |
| receptions | main | -108 | 52% | 55% | 57% | 45% (146, thin) | -20% |
| receptions | line+1 | +220 | 31% | 33% | 34% | no priced calls | |
| receptions | line+2 | +430 | 19% | 20% | 21% | no priced calls | |
| combined yds | main | -113 | 53% | 56% | 58% | 58% (33, too thin) | not priced |
| anytime TD | 1+ | +495 median | 17% | 18% | 19% | 44% (18 picks, too thin) | -25% |
| 2+ TDs | 2+ | +5000 median | 2% | 2% | 2% | 0 of 14 | -100% |

Plain reading:
- **Rico's 40% on over line+10 receiving is not bad: at +178 the break-even is 36%.** 40% would be about +10% ROI.
  Our 61 priced calls hit 39% and came out flat (0%). Receiving yards step-ups are the closest any market is to paying.
  Rushing step-ups are far off (21% vs 34% needed).
- **Step-downs hit a lot but are priced heavier than they hit.** Line-15 needs 78-79% just to break even and the
  model hits 71-73%; line-10 needs 71-73% and the model hits 67-68%. Each is 4-8 points short.
- **No market has proven positive ROI yet.** What we have proven is high hit rates on low rungs, which FanDuel prices
  heavy. Anytime TD looks good on hit rate (44% on +495 legs) but it is 18 picks from one week, and the ROI on them was
  -25% because the hits were the short-priced players.
- Combined yards: only main lines are saved (no alt ladder), 33 calls. Receptions alt ladders exist only for weeks 6-9,
  before the packets, so the receptions step-down and step-up rows have no priced model calls.

**Slips (legs from different games, FanDuel pays the product of the prices).** On paper a slip breaks even when each
leg hits at its own break-even. Our measured slips land at ~0.93x the product of their legs (same-day correlation and
over-confidence), so each leg needs about 2 points more:

| legs at | 3-leg slip price | per-leg rate needed | 4-leg slip price | per-leg rate needed |
|---|---|---|---|---|
| rec yds line-15 (-360) | +109 | 80% | +167 | 80% |
| rec yds line-10 (-250) | +174 | 73% | +284 | 73% |
| rush yds line-10 (-275) | +154 | 75% | +246 | 75% |
| receptions line-1 (-310) | +131 | 78% | +206 | 77% |
| receptions line-2 (-750) | -219 | 90% | -154 | 90% |
| rec yds line+10 (+178) | +2048 | 37% | +5873 | 37% |

For +10% ROI on a 3-leg slip add about 2-3 more points per leg (`need_per_leg_roi10_haircut`).

### E2. The sweet-spot layer (`sweetspot/` package, runs off any engine)

- `sweetspot/confidence.py`: P(player clears line + k) for k = -15, -10, 0, +10, +15 (receptions -2, -1, 0, +1, +2),
  from the line, FanDuel's main-line price (receptions only: 2024-25 yardage lines were all -110/-110 so the price term
  can't be learned for yards) and the engine's median through the gap weight already tested in the parlay-reads work
  (0.468). Fitted on 2024-25 only (`sweetspot_fit.py` -> `sweetspot/coef.json`). Any engine's median can be passed in.
  Combined yards borrow the receiving coefficients and are marked PROVISIONAL.
- `python -m sweetspot.board --reads <live_reads csv> --quotes <quotes_props.csv.gz> --out DIR` writes every player-rung
  with its side, confidence, band (below 60% / 60-70% SWEET SPOT / 70-80% / 80%+), and FanDuel's nearest alt price and
  break-even when saved. Rungs below FanDuel's ladder (under 10 yards, under 2 catches) are dropped.

**Is the confidence honest? (games the model never saw)**

| check | band | n | said | hit |
|---|---|---|---|---|
| 2026 FanDuel lines wk3-13, price only | step-down overs 60-70% | 1,380 | 65% | 64% |
| | step-down overs 70-80% | 1,662 | 75% | 71% |
| | step-down overs 80%+ | 3,545 | 90% | 91% |
| | step-up unders 60-70% | 2,950 | 66% | 65% |
| 42 pre-game packets (wk10-13) | step-down overs 60-70% | 308 | 65% | 61% |
| | step-down overs 70-80% | 347 | 75% | 70% |
| | step-down overs 80%+ | 471 | 88% | 83% |
| wk13 live reads (saved pre-kick) | step-down overs 60-70% | 93 | 65% | 61% |
| | step-down overs 70-80% | 126 | 75% | 71% |
| | step-down overs 80%+ | 263 | 90% | 89% |

The confidence runs about 3-5 points high in the 60-80% range and is on target at 80%+. **The model never puts an
over at line+10 or line+15 in the 60-70% band**: step-up overs top out below 60%, so they are not in Rico's sweet spot.
What qualifies, by rung: rec yds and rush yds over line-10 and line-15, receptions over line-1 and line-2, and unders at
line+10 / line+15 (unders only bettable at the main line on FanDuel). Rush yds samples are thin (80-90 calls a rung).

### E3. Tiered slips (Rico's idea: lead with the strongest markets, push weaker markets lower)

Rule in `sweetspot.board.pick_legs`: every market stays in. For each player the leg is the over rung **closest to the
line** whose confidence still reaches the floor, so markets the model reads well keep legs near the line and markets it
reads poorly are pushed to deeper, safer rungs automatically. Slips take the strongest legs first, one leg per game.
`tiered_eval.py` grades it (3,000 random slips per size from legs in different games of the same week; ROI only on
slips whose legs all had a FanDuel price):

| source | floor | legs (games) | leg said / hit | 2-leg hit | 3-leg hit | 4-leg hit | 3-leg ROI |
|---|---|---|---|---|---|---|---|
| 42 packets wk10-13 | 60% | 518 (42) | 69% / 65% | 42% | 27% | 18% | -32% |
| 42 packets wk10-13 | 70% | 421 (42) | 77% / 73% | 52% | 36% | 26% | -11% |
| 42 packets wk10-13 | 80% | 178 (42) | 85% / 84% | 68% | 57% | 45% | -24% |
| wk13 live reads | 70% | 120 (10) | 77% / 71% | 54% | 37% | 27% | -17% |
| wk13 live reads | 80% | 41 (10) | 85% / 90% | 82% | 74% | 65% | (8 priced slips) |

- The floor matters far more than leg count: 80%+ legs give 3-leg slips that hit 57% (packets) to 74% (wk13, small),
  70% legs give 36-37%, 60% legs give 26-27%.
- Earlier flat rules for comparison (`breakeven.py`, packet legs at FanDuel rungs): everything at the main line, 3-leg
  10%; everything at line-10, 28%; per-market rung from 2024-25 (line-15 yards), 38%.
- At 80%+ the priced legs hit 79% against a 80% break-even (67 legs, -2% ROI): closest to paying, still not proven.
- Week 13's 80% slips are re-drawn from only 41 legs in 10 games: treat 74% as an upper bound, not a forecast.

**Bottom line for Rico:** for hit rate, build slips from legs the board rates 80%+ (mostly receptions line-2 and
receiving line-15) and keep slips to 2-3 legs. The 60-70% band is honest (says 65%, hits 61-64%), but a 3-leg slip of
65% legs hits about 1 in 4. To make money the step-downs need 4-8 more points of accuracy than the model has now, and
the receiving line+10 over needs to move from 39% to 40%+ on a real sample (61 calls so far).

## A. Rico's sweet spot: alt lines 10 and 15 yards above and below the line (12-07)

`sweetspot.py` -> `sweetspot.csv`. A call at a rung = the model's side of it (over if our number, or our read, is above
the rung). **Saved before kickoff** = pregame packets (42 graded games) and the week-13 ladder reads.
**Built after** = weeks 8-12 ladder reads (built from walk-forward inputs, no results used, but not saved before
kickoff). Receptions use 1 and 2 catches as the nearest equivalent rungs. 95% ranges.

| market | rung | model right (saved pre-kick, packets) | calls | model right (ladder reads, built after, wk8-12) | calls | wk13 ladder reads (saved pre-kick) |
|---|---|---|---|---|---|---|
| receiving yds | line-15 | **72.5%** (67-77) | 269 | 73.0% (68-78) | 315 | no -15 rung saved |
| receiving yds | line-10 | **64.7%** (59-70) | 269 | 63.0% (59-67) | 460 | 69.6% (60-78), 102 |
| receiving yds | main | 48.0% (42-54) | 269 | | | |
| receiving yds | line+10 | 55.8% (50-62) | 269 | 68.0% (64-72) | 518 | 57.7% (49-66), 123 |
| receiving yds | line+15 | 62.5% (57-68) | 269 | 75.2% (70-80) | 335 | no +15 rung saved |
| rushing yds | line-15 | 69.9% (61-77) | 123 (thin) | 74.6% (66-82) | 118 | no -15 rung saved |
| rushing yds | line-10 | 61.0% (52-69) | 123 (thin) | 63.8% (57-70) | 188 | 63.8% (50-76), 47 (too thin) |
| rushing yds | main | 47.2% (39-56) | 123 | | | |
| rushing yds | line+10 | **43.1%** (35-52) | 123 (thin) | 68.1% (62-74) | 248 | 63.6% (50-75), 55 |
| rushing yds | line+15 | 52.0% (43-61) | 123 (thin) | 75.9% (69-82) | 170 | no +15 rung saved |
| receptions | line-2 | **87.0%** (82-91) | 253 | no receptions ladders | | |
| receptions | line-1 | 65.2% (59-71) | 253 | | | |
| receptions | main | 48.2% (42-54) | 253 | | | |
| receptions | line+1 | 65.6% (60-71) | 253 | | | |
| receptions | line+2 | 83.8% (79-88) | 253 | | | |
| rush+rec yds | line-15 / -10 / main / +10 / +15 | 58% / 61% / 58% / 58% / 70% | 33 each (**too thin**) | no ladders | | |

How to read this, plainly:
- **The model almost always takes the obvious side of these rungs**: over the step-down, under the step-up. Its
  accuracy there is just how often players land within 10-15 yards of FanDuel's line. Taking the same obvious side
  blindly on every FanDuel line in 2026 is right 72% (rec yds over line-10), 81% (over line-15), 64% (under line+10)
  and 70% (under line+15). The model does not beat that yet.
- **When the model went against the obvious side, it was usually wrong.** Packet calls to go OVER line+10: rec yds hit
  40% (101 calls), rush yds 24% (38). Calls to go OVER line+15: 36% and 17%. Our "step up" overs are the weakest calls
  we make.
- **Best rungs for legs: line-15 (rec yds 73%, rush yds 70-75%) and receptions line-2 (87%).** line-10 is 61-70%.
- Rush+rec (combined) yds: FanDuel's combined line is saved only for week 13 (13 games), so 33 calls; too thin to say
  anything. No combined ladders saved.

## B. Spreads, totals, moneyline (31 locked game-model games) and TDs

Game-model locks (saved before kickoff, scored against FanDuel's saved line; 23-24 of the 31 have a FanDuel quote with a
win/loss result):

| market | calls | model right | range | note |
|---|---|---|---|---|
| spread (side) | 23 | 52.2% | 33-71% | too thin |
| total (over/under) | 24 | **25.0%** | 12-45% | too thin, but clearly the worst |
| moneyline (winner) | 24 | 54.2% | 35-72% | too thin |

TDs: **no TD call was saved before kickoff** for any graded game (the packets carry no TD probability). The numbers
below are the red-zone TD model, fit on 2024 and run on 2026 weeks 10-13 (built after, no results used):

| market | calls | model right | range |
|---|---|---|---|
| anytime TD, yes/no on every RB/WR/TE | 879 | 79.5% | 77-82% (mostly correct "no" calls) |
| anytime TD, the model's 40%+ players | 97 | 51.5% scored | 42-61% |
| 2+ TDs, yes/no | 879 | 96.2% | 95-97% (almost all "no") |
| 2+ TDs, the model's 10%+ players | 78 | 19.2% scored | 12-29% |

A "yes" TD call is about a coin flip even for the best red-zone roles; 2+ TD legs hit about 1 in 5 at best.

## C. The model's starting reads and what the learning loop took from its misses

- **Week-13 Sunday (the games reviewed last night):** 483 graded props, our pre-game number on the right side of the
  line **50%**; 10 games with reads saved before kickoff went **142/279 = 51%**; 3 games (BUF-NE, PHI-ARI, SF-NYG)
  were re-run after the fact. Step-up reads hit 17 of 56. Card AGREE reads 4/10, DISAGREE 3/3. Best games: PHI-ARI
  68% (retro), JAX-CHI 62%, GB-NO 60%. Worst: BUF-NE 27% (retro), CAR-MIN 30%, LAC-TB 37%.
- **Weeks 10-13 (42 games, packets):** 47.9% of 647 props on the right side.
- **What the loop learned** (`postgame_review`, walk-forward over 2025-26): it tested player, role-trend, defense,
  team and game-script corrections in rec yds, receptions, rush yds, pass yds, combined yds and anytime TD. **Every
  one was "not proven"** (confidence range includes zero); role trends **hurt** rushing. The only lesson that held was
  "move our number 70-80% of the way toward FanDuel's line" (lower average miss, but not more right sides).
- **Checked again on week 13's late games** (`lessons_check`): the posted model was right 44% of 205; moving toward the
  book line 44%; per-market bias from the early games 42%. **No lesson from the early games improved the late games.**
- What the misses had in common (game reviews): QB left the game, team passed more than expected, garbage-time
  volume and one big play were the most common reasons. All of those happen during the game.

## D. Why breakouts happen: the game environment (play-by-play, 2026 weeks 10-13)

`environment.py` -> `ingame_breakdown.csv`, `breakouts_tagged.csv`, `ingame_summary.csv`. 195 breakouts (cleared the line
by 50% and 15+ yards) and 206 capped games (half the line or less) among every RB/WR/TE/QB with a FanDuel line.

| what we checked | breakouts | capped | over (not breakout) |
|---|---|---|---|
| targets/carries vs his last-8 average (median) | **1.33x rec, 1.46x rush** | **0.51x rec, 0.60x rush** | 1.07x |
| share of his yards from his single longest play | 50% rec, 37% rush | (few yards) | 63% / 47% |
| longest play (median) | 26 rec, 23 rush | 3 | 15 / 12 |
| cleared the line even without his longest play | **69% rec, 83% rush** | | 10% / 36% |
| yards after catch share (wk10-12) | 49% | | 62% |
| YAC over expected per game (tackling proxy) | +4.5 yds | -4.2 | -1.0 |
| opponent DB starters out (avg) | 0.25 | 0.32 | 0.22 |
| opponent DL starters out (avg) | 0.05-0.09 | 0.05-0.07 | 0.02-0.04 |

Tags on the 195 breakouts: **more volume than usual 55%**, one big play (25+ yards, 35%+ of his yards) 38%, mostly
after the catch 18%, a defense with a top-25% history of allowing explosive plays 28% (about the 25% you'd expect by
chance), 2+ defensive starters out **4%**.

Answers to Rico's list:
- **One broken tackle for 30 yards?** Can't see broken tackles: no missed-tackle or yards-after-contact data exists in
  the repo (that's PFF/PFR charting). Big single plays explain 38% of breakouts, but **7 in 10 breakouts would still
  have cleared the line without their longest play.** Breakouts are mostly extra volume, not one lucky play.
- **One or two bad coverages for a 25-35 yard catch?** 2026 per-play coverage isn't published (nflverse 2026
  participation returns 404), so a blown coverage can't be identified. Receiving breakouts had a median longest catch of
  26 yards, so about half had a 25+ yard catch of the kind Rico describes, usually on top of extra targets.
- **Defenses that miss tackles / give up explosives?** Breakout players gained ~4.5 more yards after the catch than
  expected, so in-game tackling matters. But a defense's **history** of allowing explosive passes, explosive runs or
  YAC does not predict breakouts on held-out seasons (table below).
- **Pass or run protection?** A team's protection history (pressure allowed) doesn't predict breakouts either.
- **Secondary / linebacker / D-line injuries?** Only 4% of breakouts came against 2+ missing defensive starters, and
  capped players faced slightly more missing DBs (0.32) than breakout players (0.25). No signal.
- **What limits players:** volume. Capped players got about half their usual targets or carries (median 0.51-0.60x),
  and their longest play was 3 yards. Game script (trailing teams abandoning the run, leading teams running out the
  clock), a QB leaving, and teammates eating the work are the usual causes (see the case studies).

**Pre-game versions, held-out test** (`environment_triggers.csv`; dev 2024, held out 2025 + 2026; lift = breakout
rate when true / when false):

| pre-game signal | market | 2024 | 2025 | 2026 | holds? |
|---|---|---|---|---|---|
| opponent allows explosive passes (top 25%) | rec yds | 1.01 | 1.07 | 0.96 | no |
| opponent allows explosive passes | receptions | 0.79 | 1.28 | 1.09 | no |
| opponent poor tackling after the catch (YACOE top 25%) | rec yds | 1.06 | 1.06 | 0.96 | no |
| opponent allows explosive runs (top 25%) | rush yds | 0.87 | 0.94 | 1.19 | no |
| own pass protection strong (pressure allowed bottom 25%) | rec yds | 1.00 | 1.08 | 0.90 | no |
| own protection strong | rush yds | 1.24 | 1.15 | 0.75 | no |
| opponent pass rush weak | rec yds | 1.05 | 1.00 | 1.14 | no |
| opponent 2+ DB starters out | rec yds | 1.22 | 0.93 | 1.02 | no (n~100/season) |
| opponent LB starter out | rush yds | 1.03 | 1.07 | 1.01 | no |
| opponent LB starter out | receptions | 0.83 | 0.78 | 0.72 | fewer breakouts, not proven |
| own 2+ OL starters out | receptions | 1.06 | 1.42 | 1.53 | lead, not proven (CI 0.88-2.11) |
| opponent 2+ DL starters out | rush yds | 3 games | 0 | 2 | too rare to test |

None holds. The environment that produces a breakout shows up during the game (volume, script, one play), not in the
pre-game numbers we have.

**Missing data that would let us test Rico's ideas properly:** missed tackles / yards after contact (PFF or PFR),
2026 per-play coverage and pressure (nflverse participation not published for 2026), true starter/inactive lists at
kickoff (we infer starters from snap shares and outs from the Wednesday-Friday report), saved pre-game TD
probabilities, combined-yds and receptions alt ladders, and +/-15 rungs for week 13.

## 0. Accuracy view (Rico's goal, 12-07): how often the model's calls hit

Rico's correction: the goal is not beating FanDuel's price. It's knowing how often our calls are right in the markets
he bets, so a parlay of our picks hits as often as possible. Everything in this section is hit rate and calibration
(`accuracy.py` -> `accuracy.json`, `accuracy.log`). 95% ranges.

**Main-line over/under calls (packet projection vs FanDuel line, 42 graded games): a coin flip so far.**

| market | calls | right | range |
|---|---|---|---|
| receiving yds | 269 | 48.0% | 42-54% |
| receiving yds overs | 214 | 49.5% | 43-56% |
| receptions | 253 | 48.2% | 42-54% |
| receptions overs | 160 | 44.4% | 37-52% |
| receptions unders | 93 | 54.8% | 45-65% (too thin) |
| rushing yds | 123 | 47.2% | 39-56% |
| all | 647 | 47.9% | 44-52% |

Being further from the line did not make the call more accurate (rec yds 50%+ off the line: 57% of 49; 25-50% off:
42% of 79). Main-line over/under calls are **not safe parlay legs** yet.

**Rung reads ("clears X yards", FanDuel ladder price + our engine gap): calibrated.** When the read says X%, it hits
about X%. Weeks 8-12 are out-of-sample halves (9,082 rungs); week 13 is a true forward test (reads saved before kickoff).

| read says | wk8-12 rungs | hit | wk13 rungs | hit |
|---|---|---|---|---|
| 60-70% | 740 | 64.7% | 96 | 70.8% |
| 70-80% | 695 | 73.7% | 77 | 72.7% |
| 80-90% | 661 | 82.3% | 50 | 84.0% |
| 90%+ | 249 | 91.2% | 7 | 7/7 |
| 20-50% | 2,782 | 27-46% (on target) | 408 | 38-55% (week 13 ran hot: big receiving Sunday) |

Same story for receiving and rushing separately (every bucket within about 3 points). Our engines **alone** are
under-confident: when they say 65% the rung hits 73%, when they say 45% it hits 50%. The read (FanDuel + our gap) is the
version to trust for leg chances.

**Which legs are safe.** Nearly all high-chance legs are step-down rungs (15+ yards below the line):

| leg | n | read said | hit |
|---|---|---|---|
| rec yds step down 15+, read 80%+ | 635 | 87% | 86% |
| rush yds step down 15+, read 80%+ | 251 | 87% | 86% |
| any rung, read 90%+ | 256 | 92% | 91% |
| any rung, read 70%+ | 1,739 | 82% | 80% |
| step down 5-15, read 80%+ | 54 | 84% | 69-72% (reads run high here, thin) |
| main line, read 60%+ | 65 | 64% | 58-60% |

**How often slips of those legs hit** (random same-week slips, one leg per game, legs the read rated 80%+):

| legs | hit | read predicted |
|---|---|---|
| 2 | 76% | 78% |
| 3 | 63% | 68% |
| 4 | 58% | 60% |
| 6 | 41% | 47% |

Slips hit a few points less than the product of the reads (legs on the same Sunday move together), so take ~3-6 points
off the slip chance the reads give. The hard part is the math of long slips: even perfect 80% legs make an 8-leg slip
hit about 17% of the time. For a slip that hits often, use 3-4 legs at 80%+ each.

**TD calls.** The red-zone usage model (fit on 2024) is calibrated on 2025 and 2026: 30-40% calls hit 34-35%, 50-60%
calls hit 52-54%. Even the best TD calls are about coin flips, so TD legs are the riskiest leg type. On week 13 (186
players) FanDuel's price was slightly more accurate than our model (Brier 0.168 vs 0.174; its top 10 scored 6, ours 5).

**Ranking for slips, most to least reliable:** (1) step-down rungs with a 80-90%+ read (86-91%, large sample);
(2) any rung with a 70-80% read (74%); (3) TD legs for players with heavy red-zone use (~40-55%); (4) main-line
over/under calls (48%, coin flip); (5) receptions overs at the main line (44%). Too thin to rank: passing yds,
receptions alt rungs, 2+ TD, first-half TD (no saved pre-game model calls).

## Short answers (price view, before the 12-07 reframe)

1. **No pre-game trigger finds breakouts the book hasn't priced.** Of 16 triggers x 3 markets, one held up as a
   pattern (teammate out -> more receptions breakouts, lift 1.2x in all three seasons), and FanDuel already prices it:
   its overs lost 9%. Adding every trigger to a model made breakout predictions **worse** than FanDuel's own line on
   held-out data in all three markets.
2. **Breakouts are mostly in-game events.** Week 13's big games came from one long play, a QB leaving, a lineman
   getting hurt, or a team that fell behind early. Those can't be seen before kickoff.
3. **Red-zone usage really does predict touchdowns** (this is why the Golden TD call was right), but FanDuel prices it
   at or above the true rate. Golden was +115 (46% implied); WRs with his red-zone role score ~40% of the time.
4. **The books' line moves carry information, but it's gone by kickoff.** When a prop line moved 2.5+ yards, the
   result went the way of the move ~55-70% of the time **against the opening line**, but only ~50% against the closing
   line. Same for game totals. To use moves we'd need to bet early, at the opening number.
5. **Backup QBs: the market adjusts correctly on average** (backup-QB teams scored +0.8 points vs their implied total
   across 267 games, range -0.3 to +1.9). Miami was priced to score 10.5 and scored 10.
6. **Targets swing mostly because of the player's share, not team volume.** About 84% of the game-to-game swing in a
   WR/TE's targets is his share of the throws; only ~16% is how many times the team dropped back. Pre-game numbers
   (spread, total, recent volume) explain only ~2% of a team's dropbacks on held-out games.
7. **How a QB handles the blitz on 3rd/4th down is not a stable trait.** A QB's blitz split this year barely predicts
   next year's (r = 0.13 and -0.01 for conversion rate). It's noise at the sample sizes a season gives.
8. **Market ranking (42 graded games):** the packet projections went **47.9% vs the line (647 props, break-even
   54%)**. No market is clearly profitable. Receptions overs are clearly bad. Details and slip guidance below.

## 1. Breakout triggers (held-out test)

Full table: `trigger_table.csv`. Lift = breakout rate when the trigger fired / when it didn't.

| trigger | market | 2024 (dev) | 2025 | 2026 | over hit, 2025-26 | over ROI, 2025-26 | verdict |
|---|---|---|---|---|---|---|---|
| teammate out (15%+ of targets/carries vacated) | receptions | 1.14 | 1.26 | 1.20 | 48% | -9% | **real, already priced** |
| teammate out | rec yds | 1.03 | 1.13 | 0.90 | 48% | -9% | no |
| teammate out | rush yds | 0.93 | 0.94 | 0.90 | 48% | -9% | no |
| QB change this week | rec yds | 1.19 | 0.95 | 1.00 | 51% | -3% | no |
| QB change | rush yds | 0.99 | 1.16 | 1.23 | 51% | -4% | not proven (CI 0.99-1.40) |
| role rising (last 3 vs last 8) | rush yds | 0.61 | 1.47 | 1.37 | 53% | 0% | flips sign, no |
| median 30%+ above line | rec yds | 0.88 | 0.92 | 1.19 | 52% | -1% | no |
| had a 2x-line game in last 8 | receptions | 0.76 | 0.84 | 0.78 | 50% | -7% | **fewer breakouts** (book chases past booms) |
| high-variance player | receptions | 0.78 | 0.78 | 0.67 | 54% | -2% | **fewer breakouts** |
| team total 26+ | rec yds | 1.15 | 1.00 | 1.23 | 53% | 0% | no |
| big underdog 7+ | rec yds | 1.13 | 0.76 | 0.78 | 44% | -17% | no (flips) |
| soft defense vs position | rec yds | 0.96 | 0.99 | 1.12 | 52% | -2% | no |
| lone back vs soft run D (Rico's Allgeier read) | rush yds | 0.61 | 0.52 | 1.64 | 42% | -20% | no: worked in 2026, failed 2024-25 |
| wind 15+ mph | receptions | 1.04 | 0.37 | (no 2026 wind) | 40% | -22% | suppresses, thin |

Model test (`model_test.json`): a logistic model on FanDuel's own price, then the same model plus every trigger, fit on
2024. On 2025 and 2026 the triggers model had **worse** log loss than the price-only model for receiving yards,
rushing yards and receptions breakouts (e.g. rec yds 2026: 0.587 vs 0.580). The triggers' top 5% of picks broke out
less often than the price alone predicted.

**Bug found and fixed on the way:** the first run counted rushing yards without QB scrambles, which made QB rushing
lines look like big misses and created fake "variance" triggers for rushers. With scrambles counted (as nflverse and
the books do) those triggers disappear. Numbers above are the corrected run.

## 2. Week-13 case studies (from the play-by-play)

Week-13 play-by-play is ESPN's same-night log; it dropped a few PHI-ARI plays (McBride shows 43 in the pbp vs 64 in
the box score). Box-score totals are used below. Full dump: `cases.txt`.

**DET-ATL: why Gibbs (34 on 103.5) and Bijan (18 on 86.5) were capped.** Not visible pre-game, mostly game events.
- Both run defenses won at the line. ATL averaged **1.5 yards a carry**, DET 3.0. Gibbs lost 16, 5 and 3 yards on
  three runs; without his one 19-yarder he had 15 yards on 16 carries.
- DET's right tackle Penei Sewell **got hurt in the 1st quarter**, on a Gibbs run.
- ATL's QB Michael Penix **left in the 1st quarter**; Andy Dalton played the rest. ATL fell behind (trailed by 9+ on
  32% of plays) and threw 42 times vs 20 runs. Bijan's work moved to the air: **11 targets, 74 receiving yards**.
  Gibbs also caught 91 yards. Their combined rush+rec was fine; the rushing split was not.
- What the market saw that we didn't: Bijan's rushing line **dropped from 93.5 to 86.5** before kickoff, and DET's run
  defense index was strong (0.80 of league average allowed). Gibbs' pre-game signals all said "over" (team total 29,
  soft ATL run D, workhorse share), which is exactly why the whole world liked it and why it was priced at 103.5.
- Lesson: for RB rushing yards, game script and in-game injuries drive the result. Prefer **rush + rec** or receiving
  legs for pass-catching backs when their team may trail.

**GB-NO: what drove the Golden TD.** Golden had **the 2nd-most red-zone targets of any WR over his last 8 games
(1.6 a game)**. Across 2024-26, WR/TEs with 1.25+ red-zone targets a game score in **36-40%** of games, every season
(vs 12-13% for the lowest tier). That is a stable signal and the right reason for the call. But FanDuel had him at
**+115 (46% implied)**, above that rate, so it was a good read and a fair-to-expensive price.

**JAX-CHI: why Swift and Rodriguez didn't score.** **Chicago ran exactly one red-zone play all game.** Their three TDs
were from 49, 32 and 44 yards (Odunze 2, Z. Thomas 1). Swift got 12 carries and no goal-line work because there was
none. Jacksonville's only TD was a Trevor Lawrence run; JAX threw 40 times (Meyers 15 targets) and Rodriguez got 7
carries despite the backfield being thin (55% of carries vacated). The book had Swift at -110 to score. Lesson: an RB's
TD needs his team to get to the 10; teams that score from distance (CHI this year, deep-ball offenses) are a
TD-leg risk for their backs.

**Jefferson 219 on 82.5.** Kirk Cousins was the starter (a QB change), Jefferson's share had risen to 37% of targets
over his last 3, and he got **19 targets**. MIN led by 9+ on 79% of plays but still threw 44 times. His three longest
catches were 64, 34 and 25 yards. His pre-game median was 66, below the line: nothing pre-game said 219. Both triggers
that fired (QB change, rising role) fail the held-out test for receiving yards.

**Allgeier 141 on 62.5 (Rico called this).** The facts behind Rico's read were right: ARI had vacated 27% of its
carries, PHI's run defense was soft (1.12x league), and ARI was on a backup QB. Allgeier got **29 carries**, and his
yards were steady (longest run 12). ARI ran 38 times while trailing by 9+ on half its plays, which is rare. But the
same "lone back vs soft run D" rule **failed in 2024 and 2025** (lift 0.61 and 0.52) and only worked in 2026, so it's
not a trigger yet. Keep logging it.

**Barkley 100 on 51.5.** 13 carries, 2 TDs; **40 of the 100 came on one run**. His line was low because his recent
median was 26. One long run, not a role change.

**TEN: Tate 187 on 51.5 and Pollard 105 on 79.5.** Tennessee was missing three receivers/backs (43% of targets
vacated), so the "teammate out" trigger fired for both. Tate turned 9 targets into 187 with catches of 83, 44 and 30.
Washington lost Jayden Daniels during the game and trailed by 9+ on 83% of plays, so TEN ran **44 times; Pollard got
37 carries** at 2.8 a carry. Pollard's line had already moved up from 69.5 to 79.5.

**DeVonta Smith** went 4 for 60 and a TD on 71.5 (under the yards, the TD came through). **Trey McBride** 3 for 64 and
a TD on 54.5: normal McBride, as Rico said. Harrison Wallace III (ARI) was the real ARI breakout: **10 catches, 114**
on a 24.5 line with the backup QB.

**Backup QBs that still produced (weeks 10-13).** PHI with Joe Milton scored 39 vs 20.5 implied at DAL; NE with
Tommy DeVito 35 vs 19.8; Jacoby Brissett's BAL 33 vs 21; Mason Rudolph's PIT 27 vs 16. Others flopped (MIN with
Cousins 10 vs 20 in wk11; ARI with Beck 6 vs 14). Across 267 backup-QB team games in 2024-26 the average is **+0.8
points vs the implied total (range -0.3 to +1.9)**: the books set backup-QB totals about right, and the wins and flops
roughly cancel.

**Miami.** Week 13 MIA had **zero red-zone plays**, 4 sacks allowed, 2.9 a carry, and trailed by 9+ on 74% of plays;
their only TD was a 33-yarder late. But the market had them at **10.5 implied points** (+14.5, total 35.5) and they
scored 10. Under Kyle McCord (weeks 10-13) MIA scored -1.5 points vs implied on average. The struggle was real and
priced.

## 3. Why targets swing game to game

From 4,041 WR/TE games (2024-26, players with 12%+ target share):
- **84% of the swing is the player's share of targets, 16% is team pass volume.** A game where the team throws 10
  more times matters less than a game where the coverage or the play calls go elsewhere.
- **Season-level share is a stable trait** (odd vs even games r = 0.73). So a player's share in one game swings a lot,
  but his real role doesn't: chasing one big target game is chasing noise.
- **Team dropbacks are hard to know pre-game.** Recent volume, spread and total explain about 2% of the game-to-game
  variation on held-out games (SD 8.4 dropbacks per game). Game script explains more: about **+1 dropback per 7
  points the team trails** (r = -0.25 with final margin).

## 4. QBs vs the blitz on 3rd and 4th down (FTN charting 2024-26)

- 16,188 3rd/4th-down dropbacks; defenses blitzed 34%. League-wide, a blitz raises the sack rate (10.5% vs 8.6%) and
  lowers EPA (-0.06 vs -0.01), but QBs convert about as often (39% vs 37%): blitzes produce more sacks **and** more
  quick completions.
- **A QB's blitz split does not carry over.** Conversion-rate edge vs blitz: 2024->2025 r = 0.13, 2025->2026 r = -0.01
  (24 QBs with enough plays in both). EPA edge: 0.24 then -0.32. A season of 3rd-down blitz snaps (~30-50) is too few.
  Overall 3rd-down success is more stable (r 0.21 then 0.60).
- **Teams don't turn to the run after failing vs a blitz.** First-three-plays run rate on the next drive: 45% after a
  failed 3rd/4th down vs a blitz, 44% after a failed one without a blitz, 46% on all drives.
- 2026 table (who struggles vs the blitz on 3rd/4th): `qb_blitz_3rd4th_2026.csv`. Bo Nix, Bryce Young, Cam Ward, Aaron
  Rodgers lowest; Burrow, Maye, Cousins, Lawrence highest. Treat it as description, not a predictor.

## 5. How the books moved

- **Props (FanDuel 2026, first saved snapshot to the last before kickoff):** about 11% of yards lines moved 2.5+ yards.
  - Moved up: result beat the **opening** line 55% (rec yds), 70% (receptions); vs the **closing** line 47% and 55%.
  - Moved down: under the opening line 56-64%; vs the close 42-49%.
  - Rushing lines that moved up went over only 39% even vs the open (n = 36, thin).
- **Game totals (FanDuel 2026, 100 games):** when the total moved 1+ point, the game went that way 70% of the time vs
  the open but 54-64% vs the close. Pinnacle (58 games): similar, thin.
- Average prop move by situation is small (under half a yard), even for QB changes and missing teammates. The books
  build that information into the **opening** number, then move on late news.
- Weather: 2026 schedule data has no wind, so weather moves couldn't be tested this year. In 2025, wind 15+ mph cut
  receptions breakouts sharply (0.37x), consistent with the books.

## 6. Markets: where we did best and worst (42 graded games, weeks 10-13)

Packet projections vs the FanDuel main line (`A_props_graded.csv`; side = projection above or below the line;
break-even from the saved price). 95% ranges.

| market | props | hit | range | break-even | ROI | call |
|---|---|---|---|---|---|---|
| receiving yds | 269 | 48.0% | 42-54% | 53.1% | -10% | can't tell yet, leaning no |
| receiving yds, overs | 214 | 49.5% | 43-56% | 53.1% | -7% | can't tell yet |
| receiving yds, unders | 55 | 41.8% | 30-55% | 53.1% | -21% | too thin |
| receptions | 253 | 48.2% | 42-54% | 55.5% | -15% | **clearly below break-even** |
| receptions, overs | 160 | 44.4% | 37-52% | 54.5% | -21% | **clearly below break-even** |
| receptions, unders | 93 | 54.8% | 45-65% | 57.1% | -5% | too thin |
| rushing yds | 123 | 47.2% | 39-56% | 53.1% | -11% | can't tell yet |
| passing yds | 2 | - | - | - | - | too thin (no packet projection) |
| anytime TD, 2+ TD | 0 | - | - | - | - | no pre-game model price saved |
| all | 647 | 47.9% | 44-52% | 54.0% | -12% | clearly below break-even |

By position: WR rec yds 48% (177), TE rec yds 48% (85), WR receptions 47% (167, clearly below), RB rush 47% (123).
By game situation all slices are within noise; none is above break-even. The packet projection leans over (214 of 269
receiving-yards sides were overs).

**Which FanDuel rungs are cheapest** (2026 weeks 6-13, ~100 games, every saved alt rung graded; `ladder_pricing.csv`).
"Tax" = price-implied chance minus how often it actually hit:

| rung | rec yds tax | receptions tax | rush yds tax |
|---|---|---|---|
| main line ±5 | **-0.1 pts** (n 1,843) | 3.8 | 3.6 |
| +5 to +15 yds (receptions +1) | **-0.7 pts** (n 1,622) | 1.4 | 2.0 |
| +15 to +25 (receptions +2 or more) | 0.6 | **3.8** | 2.0 |
| +25 to +45 | 1.6 | | 2.0 |
| +45 or more (long shots) | **3.1** (ROI -36%) | | **4.2** (ROI -47%) |
| -5 to -15 (step down) | **5.6** | 6.8 (-1) | **7.6** |
| -15 to -25 | 4.7 | 4.3 (-2) | **8.1** |

- Receiving-yards rungs from the main line up to about +25 are **priced almost exactly fair**. Step-down rungs carry a
  5-8 point tax (the price assumes the favorite hits more than it does). Long-shot rungs (+45 and up) and rushing
  step-downs are the most expensive.
- Anytime TD (week 13 only, 12 games): implied 19% vs hit 23% for WRs, 15% vs 24% for TEs, 29% vs 25% for RBs. One
  week; too thin to call.

## 7. What to build slips from (Rico's style), and what to avoid

Plainly: **no market here has a proven edge yet**, so this is about losing less per leg and choosing legs where our
reasons are the strongest available.

- **Build from:** receiving yards at the main line or 1-2 rungs up (+5 to +25 yards). These are the fairest prices on
  FanDuel, and receiving yards is where our reads were least bad. Use **red-zone target share** for TD legs (it's the
  one signal that's stable every season), but only take TD legs priced longer than the player's tier rate (1.25+ RZ
  targets a game ~ 38%, i.e. better than +160).
- **Use sparingly:** rushing yards (game script decides it; prefer rush + rec for pass-catching backs on teams that may
  trail), and RB anytime TDs on teams that score from distance.
- **Avoid:** receptions overs (44% on 160 graded props, clearly below break-even, and the +2 rung is taxed 3.8 pts);
  step-down rungs for rushing (7-8 pt tax); far long-shot rungs (+45 yards and up, ~3-4 pt tax, ROI -36 to -47%);
  1st-half TD and 2+ TD legs (0/3 on Rico's own slips; no model price yet).
- **Bet early when we agree with a move.** Line moves are right vs the open more than half the time and worthless vs
  the close, so a read is worth more when it's placed at the opening number.

## What would change these answers

- **More graded weeks.** 650 props can't separate 50% from 54%; about 1,500-2,000 independent props would.
- **Inactives-time snapshots.** Teammates out and QB changes are the triggers most tied to breakouts; saving the line
  and our read right after inactives would show whether we beat the book's late move.
- **Weather for 2026** (wind is missing from this year's schedule file).
- **A real TD model price** saved pre-game for anytime/2+ TD, so TD legs can be graded like yards.

## Files and how to re-run

Inputs not on main: FanDuel prop lines and game lines from the odds-history branch (`claude/project-thread-4huwmz`,
`data/odds_history/clean/quotes_props.csv.gz`, `features/game_lines_open_close.csv`); 2025 pbp and week-13 ESPN logs
from the pbp-log branch (`claude/project-thread-j3iofj`). Copy them to `/tmp/bt` with `git show`, `pip install pyarrow
scikit-learn`, then:

    python research/breakout_triggers_2026-12-07/build.py          # player table (~20 s)
    python research/breakout_triggers_2026-12-07/triggers.py       # held-out trigger test + model test
    python research/breakout_triggers_2026-12-07/rungs.py          # triggers at FanDuel's breakout rung (2026)
    for g in <wk10-13 games>; do python -m grading.grade --game $g --write; done   # needs full git history
    python research/breakout_triggers_2026-12-07/markets.py        # market ranking + wk13 ladder reads
    python research/breakout_triggers_2026-12-07/ladder_pricing.py # which rungs are taxed
    python research/breakout_triggers_2026-12-07/cases.py          # case-study facts
    python research/breakout_triggers_2026-12-07/context.py        # targets, blitz, backup QBs, line moves
    python research/breakout_triggers_2026-12-07/sweetspot.py      # line +/-10, +/-15 accuracy, spreads/totals (needs PR 134 locks scored), TDs
    python research/breakout_triggers_2026-12-07/environment.py    # in-game breakout environment + pre-game environment triggers
    python research/breakout_triggers_2026-12-07/accuracy.py       # hit rates, calibration, safe legs, slip hit rates (needs parlay-reads legs_scored.csv)
    python research/breakout_triggers_2026-12-07/breakeven.py      # break-even per market/rung at FanDuel prices, slips, flat vs tiered
    python research/breakout_triggers_2026-12-07/sweetspot_fit.py  # fit sweetspot/coef.json on 2024-25, check on 2026 (needs live13.csv = wk13 pre-kick live reads)
    python research/breakout_triggers_2026-12-07/tiered_eval.py    # grade the board and tiered slips on packets + wk13 reads
    python -m sweetspot.board --reads live_reads_2026_w14.csv --quotes quotes_props.csv.gz --out DIR   # game day

Outputs (`out/`): breakeven_singles.csv, breakeven_slips.csv, tiers.json, sweetspot_validation.csv,
board_bands_graded.csv, tiered_legs_graded.csv, tiered_slips_graded.csv, sweetspot_board_wk13.md/csv, trigger_table.csv, model_test.json, rung_table.csv, markets.json, A_props_graded.csv,
B_rungs_graded.csv, ladder_pricing.csv, anytime_td_wk13.csv, qb_blitz_3rd4th_2026.csv, context.json, cases.txt and logs.
