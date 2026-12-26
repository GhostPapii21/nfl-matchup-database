# Daily model report

Built 2026-12-26T18:26:54+00:00 by `python -m engines.intelligence.brain run`. Champion: **rush_line_lean**. Research only: it recommends nothing for real money and places no bets.

## Is it accurate?

Past weeks, each forecast from earlier weeks only. The 80% range held 81.4% of the time in 2026.

| 2026 | Average miss | Using his usual game | Forecasts |
|---|---|---|---|
| Carries | 3.44 | 4.07 | 996 |
| Pass attempts | 6.56 | 7.35 | 424 |
| Passing yards | 56.45 | 62.72 | 425 |
| Receiving yards | 21.52 | 23.08 | 2,420 |
| Receptions | 1.57 | 1.68 | 2,226 |
| Rush + rec yards | 25.27 | 27.04 | 2,378 |
| Rushing yards | 20.29 | 22.94 | 1,083 |
| Targets | 2.04 | 2.21 | 2,265 |

Breakouts (half again his usual and 60 yards or more) happen 13.6% of the time. Our top tenth broke out 30.3%; we said 28.5%.

## Is it profitable?

Goal: a return of 2% to 3%, then higher.

**Not proven yet.**

Rule: our chance beats the price by 2% or more, one book, last saved price before kickoff.

|  | Picks | We said | Hit | Price needs | Return (95% interval) |
|---|---|---|---|---|---|
| 2025 | 1,020 | 55.4% | 55.3% | 53.6% | 2.8% (-3.6% to 8.9%) |
| 2026 | 818 | 56.6% | 56.1% | 54.7% | 2.9% (-4.0% to 9.9%) |
| together | 1,838 | 55.9% | 55.7% | 54.1% | 2.8% (-1.8% to 7.5%) |

0.1% of these picks are overs. Frozen before kickoff and graded since: 3 picks in 4 games, hit 66.7%.

## What are we getting wrong?

- Why do we project rushing yards, QB too high? (leans 0.18 of a typical miss, 472 forecasts)
- Why do we project rush + rec yards, RB too low? (leans 0.06 of a typical miss, 1,585 forecasts)
- Why do we project carries, RB too low? (leans 0.05 of a typical miss, 1,603 forecasts)

## What did it learn, and does it still hold?

Fixed rules, not thought: every lesson is measured again each run. Points above or below what was expected, 95% interval. "New games" are only those played after the lesson was learned.

| Lesson | 2025 | 2026 | New games | Verdict | What it changes |
|---|---|---|---|---|---|
| A line at least 1.25 times a player's usual marks a breakout more often than our chance says. | +5.0 (-1.3 to +11.2) | +8.5 (+1.8 to +15.3) | 0 | NOT PROVEN | Listed in the report and logged as a breakout call |
| When the line is at least 1.2 times our number, the player usually beats our number: we are too low. | +5.5 (+2.4 to +8.5) | +8.3 (+4.9 to +11.7) | 0 | HOLDS IN BOTH SEASONS | Marks the projection as doubted |
| The gap is not a bet. Those players finish under the line a little more than half the time, but the price already asks for it. | +2.2 (-4.8 to +9.1) | +1.6 (-4.3 to +7.6) | 0 | HOLDS IN BOTH SEASONS | Stops a pick made only because our number is far from the line |
| Rushing yards are closer when moved a quarter of the way to the line. (Measured here by average miss; the judge accepted it on the whole range.) | +0.10 (-0.02 to +0.23) | +0.30 (+0.17 to +0.42) | 0 | NOT PROVEN | Changes every rushing-yards number |
| Picks 2 points or more from the price hit less often than we say. | -4.0 (-10.3 to +2.2) | -2.6 (-8.9 to +3.7) | 5 | NOT PROVEN | Runs the news check a second time and can hold the pick |
| The model's top three breakout chances in a game come true about as often as it says. | -3.5 (-6.5 to -0.5) | +0.3 (-2.9 to +3.5) | 0 | DOUBTED | Sets who is named as a breakout |

Rushing is in yards of average miss saved; the others are percentage points.

### Finished games, frozen forecasts

| Game | Forecasts | Inside the 80% range | Right side of the line | Results from |
|---|---|---|---|---|
| 2026_16_BUF_DEN | 62 | 90% | 13 of 35 | game book |
| 2026_16_GB_CHI | 50 | 86% | 16 of 29 | game book |
| 2026_16_HOU_PHI | 48 | 75% | 10 of 22 | game book |
| 2026_16_LA_SEA | 45 | 93% | 10 of 25 | game book |

### Outside the range, and why

| Game | Player | Said | Got | Cause | Detail | Known before kickoff |
|---|---|---|---|---|---|---|
| BUF_DEN | Pat Bryant | 6 targets | 11 | chances | 11 against 6 expected | his snaps were up 10 points; we were 1.25 times his usual or more |
| BUF_DEN | Evan Engram | 2 catches | 0 | yards per chance | 4 targets against 3 expected | his snaps were up 10 points; the line was under five sixths of our number; the line was three quarters of his usual or less |
| BUF_DEN | Dalton Kincaid | 3 catches | 7 | chances | 8 targets against 5 expected | nothing we track |
| BUF_DEN | Pat Bryant | 3.9 catches | 10 | chances | 11 targets against 6 expected | his snaps were up 10 points; the line was 1.25 times his usual or more |
| BUF_DEN | Pat Bryant | 44.4 receiving yards | 131 | chances | 11 targets against 6 expected | his snaps were up 10 points; the line was 1.2 times our number or more; the line was 1.25 times his usual or more |
| BUF_DEN | Pat Bryant | 45.1 rushing plus receiving yards | 131 | mixed | 131 against 45.1 expected | his snaps were up 10 points |
| GB_CHI | Rome Odunze | 6.1 targets | 2 | chances | 2 against 6.1 expected | nothing we track |
| GB_CHI | Savion Williams | 3 catches | 6 | chances | 8 targets against 4.1 expected | his snaps were up 10 points; the line was under five sixths of our number; the line was 1.25 times his usual or more; we were 1.25 times his usual or more |
| GB_CHI | Savion Williams | 29.2 receiving yards | 105 | yards per chance | 8 targets against 4.1 expected | his snaps were up 10 points; the line was 1.25 times his usual or more; we were 1.25 times his usual or more |
| GB_CHI | D'Andre Swift | 10.2 carries | 19 | chances | 19 against 10.2 expected | we were three quarters of his usual or less |
| GB_CHI | Rome Odunze | 58.1 rushing plus receiving yards | 16 | mixed | 16 against 58.1 expected | nothing we track |
| GB_CHI | Savion Williams | 22 rushing plus receiving yards | 105 | mixed | 105 against 22 expected | his snaps were up 10 points; the line was 1.2 times our number or more; the line was 1.25 times his usual or more |
| GB_CHI | Caleb Williams | 240.1 passing yards | 120 | yards per chance | 28 passes against 31.2 expected | nothing we track |
| HOU_PHI | Dalton Schultz | 4.1 targets | 1 | chances | 1 against 4.1 expected | nothing we track |
| HOU_PHI | Dalton Schultz | 3 catches | 0 | chances | 1 targets against 4.1 expected | the line was under five sixths of our number; the line was three quarters of his usual or less |
| HOU_PHI | Marvin Harrison Jr. | 2.5 catches | 6 | chances | 8 targets against 4.1 expected | his snaps were down 10 points |
| HOU_PHI | Dalton Schultz | 23.6 receiving yards | 0 | yards per chance | 1 targets against 4.1 expected | the line was three quarters of his usual or less; we were three quarters of his usual or less |
| HOU_PHI | Nico Collins | 58 receiving yards | 8 | yards per chance | 5 targets against 7.3 expected | the line was three quarters of his usual or less |
| HOU_PHI | Xavier Hutchinson | 35.1 receiving yards | 5 | yards per chance | 6 targets against 5 expected | his snaps were up 10 points |
| HOU_PHI | A.J. Dillon | 5.9 carries | 14 | chances | 14 against 5.9 expected | the quarterback was new |
| HOU_PHI | Emari Demercado | 15.9 rushing yards | 54 | mixed | 54 against 15.9 expected | his snaps were down 10 points |
| HOU_PHI | Dalton Schultz | 28.5 rushing plus receiving yards | 0 | mixed | 0 against 28.5 expected | nothing we track |
| HOU_PHI | Nico Collins | 59.6 rushing plus receiving yards | 13 | mixed | 13 against 59.6 expected | nothing we track |
| HOU_PHI | Xavier Hutchinson | 35.5 rushing plus receiving yards | 5 | mixed | 5 against 35.5 expected | his snaps were up 10 points |
| HOU_PHI | C.J. Stroud | 217 passing yards | 114 | yards per chance | 28 passes against 32.3 expected | nothing we track |
| LA_SEA | Kyren Williams | 3 targets | 9 | chances | 9 against 3 expected | his snaps were down 10 points |
| LA_SEA | Konata Mumpfield | 5.1 targets | 12 | chances | 12 against 5.1 expected | his snaps were up 10 points; we were 1.25 times his usual or more |
| LA_SEA | Kyren Williams | 2 catches | 6 | chances | 9 targets against 3 expected | his snaps were down 10 points; the line was 1.2 times our number or more; we were three quarters of his usual or less |

### Ideas it formed from its own misses

27 so far: 1 held in both seasons, 22 rejected, 4 with too few past cases. An idea that held changes no number until `judge` accepts a fix built on it.

| Idea | Came from | 2025 | 2026 |
|---|---|---|---|
| We are too low on receiving yards when the line was 1.2 times our number or more. | Pat Bryant (BUF at DEN) | +13.5 (+5.9 to +21.0) | +6.5 (+1.6 to +11.3) |

### Questions it asks its own projections

Of 13 doubts tried, 0 really go with bigger misses in both seasons: none. Those, and the ideas above that held, raise the doubt to HIGH.

| Player | We say | Line | Doubt | Rests on |
|---|---|---|---|---|
| Jordan Watkins (SF) | 16.6 receiving yards | 31.5 | the line was 1.2 times our number or more (we are usually too low) |  |
| Jaylen Warren (PIT) | 9.4 receiving yards | 17.5 | the line was 1.2 times our number or more (we are usually too low) | 2.5 targets. At 1 he gets about 4, at 6 about 23 |
| Tez Johnson (TB) | 4.2 receiving yards | 7.5 | the line was 1.2 times our number or more (we are usually too low) |  |
| Breece Hall (NYJ) | 9.8 receiving yards | 15.5 | the line was 1.2 times our number or more (we are usually too low) | 2 targets. At 0 he gets about 0, at 4.9 about 24 |
| Cyrus Allen (KC) | 11.2 receiving yards | 17.5 | the line was 1.2 times our number or more (we are usually too low) |  |
| Zachariah Branch (ATL) | 23.4 receiving yards | 35.5 | the line was 1.2 times our number or more (we are usually too low) | 4.1 targets. At 1 he gets about 6, at 7.8 about 45 |
| DeMarcus Robinson (SF) | 13.1 receiving yards | 19.5 | the line was 1.2 times our number or more (we are usually too low) |  |
| Kenyon Sadiq (NYJ) | 14.1 receiving yards | 20.5 | the line was 1.2 times our number or more (we are usually too low) | 2.1 targets. At 0 he gets about 0, at 5.2 about 35 |
| Chuba Hubbard (CAR) | 13.8 receiving yards | 19.5 | the line was 1.2 times our number or more (we are usually too low) | 3.1 targets. At 1 he gets about 4, at 7.1 about 32 |
| Mitchell Evans (CAR) | 10.3 receiving yards | 14.5 | the line was 1.2 times our number or more (we are usually too low) |  |
| Travis Kelce (KC) | 43.9 receiving yards | 58.5 | the line was 1.2 times our number or more (we are usually too low) | 6.8 targets. At 3 he gets about 19, at 11 about 71 |
| Jahmyr Gibbs (DET) | 26.8 receiving yards | 35.5 | the line was 1.2 times our number or more (we are usually too low) | 4.1 targets. At 2 he gets about 13, at 8 about 52 |
| Travis Etienne (NO) | 9.6 receiving yards | 12.5 | the line was 1.2 times our number or more (we are usually too low) | 1.9 targets. At 0 he gets about 0, at 4.8 about 24 |
| Josh Williams (TB) | 14.3 receiving yards | 18.5 | the line was 1.2 times our number or more (we are usually too low) |  |
| Jalen McMillan (TB) | 20.6 receiving yards | 26.5 | the line was 1.2 times our number or more (we are usually too low) | 3 targets. At 1 he gets about 7, at 6.1 about 42 |
| Tommy Tremble (CAR) | 27.6 receiving yards | 35.5 | the line was 1.2 times our number or more (we are usually too low) | 4.9 targets. At 2 he gets about 11, at 8 about 45 |
| Kenneth Walker III (KC) | 13 receiving yards | 16.5 | the line was 1.2 times our number or more (we are usually too low) | 3.1 targets. At 1 he gets about 4, at 6.1 about 26 |
| Omar Cooper Jr. (NYJ) | 20.2 receiving yards | 25.5 | the line was 1.2 times our number or more (we are usually too low) | 2.9 targets. At 0 he gets about 0, at 5.9 about 41 |
| Roman Wilson (PIT) | 4.5 receiving yards | 5.5 | the line was 1.2 times our number or more (we are usually too low) | 1.1 targets. At 0 he gets about 0, at 3.6 about 15 |
| Parker Washington (JAX) | 60.2 receiving yards | 73.5 | the line was 1.2 times our number or more (we are usually too low) | 6.9 targets. At 3.1 he gets about 27, at 11.1 about 97 |

## Why were our reads wrong, and does the pattern repeat?

Each question came from a finished game. It is tested on all past games, then matched to the coming ones. Difference from other games, 95% interval, number of team games.

| Question | From | 2023 to 2025 | 2026 | Verdict | How to use it |
|---|---|---|---|---|---|
| Does a team throw more when the other passer is strong? | Bills at Broncos | -0.0 (-0.7 to +0.7), 396 | +0.1 (-1.3 to +1.4), 98 | NOT PROVEN | Do not cut a lead back because the other quarterback is good |
| Does a team throw less on a defense that others run on? | Bills at Broncos | -1.8 (-2.5 to -1.0), 396 | -1.2 (-2.4 to +0.1), 112 | NOT PROVEN | A small push toward the run, not a promise of carries |
| Does a lead back get more carries against a weak run defense? | Bills at Broncos | +0.6 (+0.1 to +1.2), 366 | -0.9 (-1.9 to +0.2), 110 | NOT PROVEN | Judge carries by the team and score, yards per carry by the defense |
| When the top receiver is held, does the tight end gain? | Rams at Seahawks | +8.6 (+4.8 to +12.4), 236 | +11.2 (+4.7 to +17.7), 71 | HELD | Pair a top-receiver under with the tight end over. Never play both overs for this reason. It cannot be seen before kickoff |
| When the top receiver is held, do the backs gain through the air? | Rams at Seahawks | +4.4 (+1.3 to +7.5), 242 | +7.6 (+2.2 to +13.1), 71 | HELD | Second place after the tight end |
| Is a top receiver below his usual when his team is favored by 3 to 7? | Packers at Bears | -2.9 (-6.7 to +1.0), 430 | +3.8 (-3.4 to +11.0), 135 | NOT PROVEN | Small favorites do not need the pass |

### Still open

- Packers at Bears: Does a returning tight end take snaps from the receivers? Teams getting a tight end back after two or more missed games used more of them, but only 21 cases are stored, 5 this season.

### Coming games in a situation we have learned about

None fits a pattern that held.

Fits a pattern that is not proven, so do not lean on it:

- Does a team throw more when the other passer is strong? PIT, IND, JAX, NYG, KC.
- Does a team throw less on a defense that others run on? BAL, JAX, SF, WAS.
- Does a lead back get more carries against a weak run defense? ARI, PIT, JAX, LAC, ATL, LV, TEN.
- Is a top receiver below his usual when his team is favored by 3 to 7? NO, CAR, BAL, JAX, LAC, DET, TB, LV, MIN.

### Do the most alike past games predict the next one?

Yes for: pass rate over expected, against its own recent games.

Points of pass rate against the team's own recent games, from the 40 most alike games. A weak signal: it explains 1 to 4% of what happens, and the judge rejected it as a model input.

| Leans to the run |  | Leans to the pass |  |
|---|---|---|---|
| WAS | -3.0 | MIA | +2.6 |
| SF | -2.4 | LV | +2.3 |
| CIN | -2.3 | CAR | +2.3 |
| KC | -1.5 | DET | +1.6 |
| ARI | -1.3 | IND | +1.5 |

| Game | Team | Its own closest past games |
|---|---|---|
| 2026_16_ARI_NO | ARI | 2026 week 15 vs NYJ: lead back +0 carries, passed -1 points; 2026 week 13 vs PHI: lead back +18 carries, passed -13 points; 2023 week 6 at LA, passed +2 points |
| 2026_16_ARI_NO | NO | 2025 week 16 vs NYJ, passed +19 points; 2024 week 14 at NYG: lead back -0 carries, passed -0 points; 2026 week 10 vs CAR: lead back -5 carries, passed +7 points |
| 2026_16_CAR_PIT | CAR | 2026 week 2 at ATL: lead back +3 carries, passed +10 points; 2026 week 7 vs TB: lead back -8 carries, passed +2 points; 2026 week 11 vs BAL: lead back +10 carries, passed -5 points |
| 2026_16_CAR_PIT | PIT | 2023 week 17 at SEA: lead back +13 carries, passed -11 points; 2023 week 16 vs CIN: lead back +6 carries, passed +7 points; 2024 week 18 vs CIN: lead back -2 carries, passed -2 points |
| 2026_16_CIN_IND | CIN | 2024 week 16 vs CLE: lead back +2 carries, passed +6 points; 2026 week 8 vs TEN: lead back -2 carries, passed +10 points; 2024 week 9 vs LV: lead back +17 carries, passed +5 points |
| 2026_16_CIN_IND | IND | 2026 week 9 vs DAL: lead back -5 carries, passed +8 points; 2026 week 14 at PHI: lead back +14 carries, passed -2 points; 2024 week 5 at JAX, passed +14 points |
| 2026_16_CLE_BAL | BAL | 2025 week 8 vs CHI: lead back +4 carries, passed -2 points; 2023 week 6 at TEN: lead back +4 carries, passed -1 points; 2026 week 11 at CAR: lead back -4 carries, passed +9 points |
| 2026_16_CLE_BAL | CLE | 2026 week 8 at PIT: lead back -4 carries, passed +6 points; 2024 week 15 vs KC: lead back -4 carries, passed +1 points; 2024 week 4 at LV: lead back -6 carries, passed +4 points |
| 2026_16_JAX_DAL | DAL | 2026 week 4 at HOU: lead back +4 carries, passed +2 points; 2023 week 16 at MIA: lead back -2 carries, passed +0 points; 2026 week 15 at LA: lead back -3 carries, passed +1 points |
| 2026_16_JAX_DAL | JAX | 2025 week 12 at ARI: lead back -0 carries, passed +4 points; 2025 week 1 vs CAR: lead back -6 carries, passed +5 points; 2025 week 15 vs NYJ: lead back -3 carries, passed +13 points |
| 2026_16_LAC_MIA | LAC | 2026 week 11 vs NYJ: lead back +0 carries, passed -9 points; 2026 week 14 at LV: lead back +1 carries, passed +15 points; 2024 week 7 at ARI: lead back -2 carries, passed +5 points |
| 2026_16_LAC_MIA | MIA | 2026 week 7 at NYJ: lead back +16 carries, passed -1 points; 2026 week 5 vs CIN, passed -11 points; 2026 week 1 at LV: lead back -4 carries, passed +5 points |
| 2026_16_NE_NYJ | NE | 2024 week 17 vs LAC: lead back -12 carries, passed -3 points; 2024 week 15 at ARI: lead back -2 carries, passed -3 points; 2025 week 3 vs PIT: lead back -7 carries, passed +8 points |
| 2026_16_NE_NYJ | NYJ | 2026 week 14 vs DEN: lead back -4 carries, passed -1 points; 2025 week 14 vs MIA: lead back -2 carries, passed +3 points; 2024 week 9 vs HOU: lead back +0 carries, passed +4 points |
| 2026_16_NYG_DET | DET | 2026 week 4 at CAR: lead back -2 carries, passed +5 points; 2025 week 16 vs PIT: lead back -7 carries, passed +13 points; 2024 week 16 at CHI: lead back +10 carries, passed +1 points |
| 2026_16_NYG_DET | NYG | 2025 week 13 at NE: lead back -3 carries, passed -12 points; 2026 week 2 at LA: lead back -2 carries, passed -1 points; 2026 week 13 vs SF, passed +6 points |
| 2026_16_SF_KC | KC | 2024 week 7 at SF: lead back +10 carries, passed -5 points; 2023 week 22 vs SF: lead back +0 carries, passed -3 points; 2024 week 11 at BUF: lead back -2 carries, passed +6 points |
| 2026_16_SF_KC | SF | 2025 week 17 vs CHI: lead back +4 carries, passed -1 points; 2026 week 13 at NYG: lead back +2 carries, passed +5 points; 2026 week 14 vs LA: lead back +2 carries, passed +0 points |
| 2026_16_TB_ATL | ATL | 2026 week 8 at TB: lead back +1 carries, passed -13 points; 2024 week 3 vs KC: lead back +2 carries, passed -2 points; 2026 week 15 at WAS: lead back +6 carries, passed -8 points |
| 2026_16_TB_ATL | TB | 2026 week 8 vs ATL: lead back +9 carries, passed -36 points; 2026 week 13 vs LAC: lead back +11 carries, passed -4 points; 2026 week 12 vs CAR: lead back -4 carries, passed +13 points |
| 2026_16_TEN_LV | LV | 2026 week 14 vs LAC: lead back +4 carries, passed -2 points; 2025 week 6 vs TEN: lead back +7 carries, passed -1 points; 2026 week 1 vs MIA: lead back +6 carries, passed -2 points |
| 2026_16_TEN_LV | TEN | 2024 week 14 vs JAX: lead back +6 carries, passed -3 points; 2024 week 17 at JAX, passed -12 points; 2026 week 11 at DAL: lead back +5 carries, passed -13 points |
| 2026_16_WAS_MIN | MIN | 2025 week 11 vs CHI: lead back +6 carries, passed -13 points; 2026 week 14 at NE: lead back +1 carries, passed -0 points; 2025 week 4 at PIT: lead back +5 carries, passed -0 points |
| 2026_16_WAS_MIN | WAS | 2026 week 1 at PHI: lead back +5 carries, passed +1 points; 2025 week 18 at PHI: lead back +3 carries, passed -7 points; 2026 week 10 at NYG, passed +7 points |


## Ideas tested

| Idea | Question | 2025 | 2026 | Verdict |
|---|---|---|---|---|
| more_trees | Is the model too simple to find how things combine? | -0.0% | 0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| tighter_neighbors | Should the range be learned from fewer, more similar players? | -0.2% | -0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| wider_neighbors | Is the range too noisy? | -0.0% | -0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| stronger_ridge | Does the regression chase noise? | -0.0% | -0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| no_qb | Does the quarterback group matter after team volume? | -0.1% | -0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| no_defense | Do defense rankings against his position earn their place once the book's line is known? | 0.1% | -0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| air_yards | Does knowing how deep his targets are improve yards? | 0.1% | 0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| red_zone | Does red-zone usage say anything recent usage does not? | 0.1% | 0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| only_since_2024 | Does 2023 hurt, because it has no snap counts? | 0.5% | -0.4% | REJECTED: no clear gain in 2026 |
| ridge_only | Are the trees needed at all? | -0.6% | -0.6% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| more_trees | Is the model too simple to find how things combine? | 0.0% | 0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| tighter_neighbors | Should the range be learned from fewer, more similar players? | -0.1% | -0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| wider_neighbors | Is the range too noisy? | 0.0% | 0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| stronger_ridge | Does the regression chase noise? | 0.0% | -0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| no_qb | Does the quarterback group matter after team volume? | -0.0% | 0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| rush_line_lean | Are rushing yards closer when the range moves a quarter of the way to the line? (research/miss_review) | 0.1% | 0.1% | ACCEPTED: beats the champion in both seasons |
| alike_games | Are forecasts closer when the model recalls how much teams threw in the 40 most alike earlier games? (Bills at Broncos) | 0.0% | -0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| far_line_half | Are receiving yards closer when moved halfway to a line that is 1.2 times ours or more? (Pat Bryant) | 0.1% | 0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| qb_runs_apart | Is a running quarterback's range closer when it is learned from quarterbacks' misses only? (we project QB rushing yards too high in the report) | 0.0% | -0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| qb_runs_apart | Is a running quarterback's range closer when it is learned from quarterbacks' misses only? (we project QB rushing yards too high in the report) | 0.0% | -0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |

Left to test: 13.

## Coming games

Player status read 2026-12-26T18:23:17+00:00 from ESPN, NFL.com, CBS and Sleeper for 24 teams.

- 2026_16_ARI_NO: ARI: out: Kedon Slovis (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 at New Orleans; sleeper: Out)
- 2026_16_ARI_NO: ARI: Jeremiyah Love still has a betting line but is out, so the saved prices are older than the news. This team's picks wait for new prices
- 2026_16_ARI_NO: ARI: no line yet for Bam Knight, Tyler Allgeier. This team's picks wait until that is settled
- 2026_16_ARI_NO: ARI: the schedule feed lists Kedon Slovis. We use Carson Beck
- 2026_16_CAR_PIT: PIT: out: Mason Rudolph (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 vs; sleeper: Out); Pat Freiermuth (espn_injuries: Out; cbs: Out for Week 16 vs; sleeper: Out)
- 2026_16_CAR_PIT: PIT: Pat Freiermuth still has a betting line but is out, so the saved prices are older than the news. This team's picks wait for new prices
- 2026_16_CAR_PIT: CAR: Jalen Coker is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Did Not Practice on Friday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_CIN_IND: CIN: Chase Brown is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Full Practice on Thursday; sleeper: Questionable), players like this suit up 87% of the time
- 2026_16_JAX_DAL: DAL: no line yet for Kendre Miller. This team's picks wait until that is settled
- 2026_16_JAX_DAL: JAX: no line yet for Ameer Abdullah. This team's picks wait until that is settled
- 2026_16_LAC_MIA: MIA: no line yet for Jaylen Wright, Kaytron Allen. This team's picks wait until that is settled
- 2026_16_LAC_MIA: MIA: the schedule feed lists Kyle McCord. We use Malik Willis
- 2026_16_NE_NYJ: NE: Rhamondre Stevenson is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Limited Practice on Friday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_NE_NYJ: NE: Tommy DeVito is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Limited Practice on Friday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_NYG_DET: DET: Amon-Ra St. Brown is questionable (espn_injuries: Questionable; cbs: Limited Practice on Friday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_NYG_DET: DET: Isiah Pacheco is questionable (espn_injuries: Questionable; cbs: Limited Practice on Friday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_SF_KC: SF: out: Mike Evans (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 at Kansas City; sleeper: Out); Deebo Samuel Sr. (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 at Kansas City; sleeper: Out)
- 2026_16_SF_KC: SF: Mike Evans still has a betting line but is out, so the saved prices are older than the news. This team's picks wait for new prices
- 2026_16_TB_ATL: ATL: out: Drake London (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 vs; sleeper: Out); Bijan Robinson (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 vs; sleeper: Out)
- 2026_16_TB_ATL: TB: out: Bucky Irving (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 at Atlanta; sleeper: Out)
- 2026_16_TEN_LV: LV: out: Michael Mayer (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 vs; sleeper: Out)
- 2026_16_TEN_LV: LV: Michael Mayer still has a betting line but is out, so the saved prices are older than the news. This team's picks wait for new prices
- 2026_16_TEN_LV: TEN: out: Carnell Tate (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 at Las Vegas; sleeper: Out)
- 2026_17_BAL_CIN: no board, spread or total

### Where our number and the price disagree most

EARLY picks use a price from more than two hours before kickoff. Nothing shows an edge that early, so treat them as a watch list.

| Read | Player | Pick | Projection (80% range) | Chance | Price | Needs | Why |
|---|---|---|---|---|---|---|---|
| EARLY | Kenyon Sadiq (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 60.2% | -122 draftkings | 55.0% | usual 3.0 targets, lately 2.9; team is favored by 2.5, expected to score 22 |
| EARLY | Andrei Iosivas (CIN) | under 1.5 receptions | 0.8 (0 to 2.5) | 71.4% | -188 draftkings | 65.3% | usual 3.1 targets, lately 2.4; snap share down 27 points last game; team is favored by 9.5, expected to score 32 |
| EARLY | KC Concepcion (CLE) | under 4.5 receptions | 4 (1 to 7) | 62.3% | -135 betmgm | 57.4% | usual 6.2 targets, lately 5.9; team is an underdog by 3, expected to score 19 |
| EARLY | Tyrone Tracy (NYG) | under 35.5 rush + rec yards | 15.1 (0 to 57.4) | 58.4% | -118 fanduel | 54.1% | usual 2.1 targets, lately 1.4; team is an underdog by 5.5, expected to score 22 |
| EARLY | Tyrone Tracy (NYG) | under 22.5 rushing yards | 13.1 (0 to 55.3) | 53.9% | +100 betmgm | 50.0% | usual 8.2 carries, lately 6.9; team is an underdog by 5.5, expected to score 22 |
| EARLY | Jahmyr Gibbs (DET) | under 4.5 receptions | 3.1 (1 to 6.9) | 59.9% | -129 draftkings | 56.3% | usual 5.4 targets, lately 4.8; snap share up 14 points last game; team is favored by 5.5, expected to score 28 |
| EARLY | Adonai Mitchell (NYJ) | under 2.5 receptions | 2 (0 to 4.9) | 62.9% | -145 draftkings | 59.2% | usual 5.2 targets, lately 4.5; snap share down 9 points last game; team is favored by 2.5, expected to score 22 |
| EARLY | Xavier Restrepo (TEN) | under 5.5 receptions | 4.8 (1 to 8) | 58.9% | -125 betmgm | 55.6% | usual 4.7 targets, lately 6.0; snap share up 42 points last game; teammates who had 22% of the targets are out or new; team is an underdog by 3, expected to score 24 |
| EARLY | Josh Downs (KC) | under 3.5 receptions | 3 (1 to 5.9) | 62.5% | -144 draftkings | 59.0% | usual 5.7 targets, lately 4.9; snap share down 19 points last game; team is an underdog by 2.5, expected to score 22 |
| EARLY | Xavier Worthy (KC) | under 1.5 receptions | 1 (0 to 3.9) | 64.7% | -157 draftkings | 61.1% | usual 4.5 targets, lately 3.1; snap share down 20 points last game; team is an underdog by 2.5, expected to score 22 |
| EARLY | Travis Kelce (KC) | under 5.5 receptions | 4.9 (1 to 8) | 63.8% | -152 draftkings | 60.3% | usual 6.7 targets, lately 7.6; team is an underdog by 2.5, expected to score 22 |
| EARLY | Jalen McMillan (TB) | under 2.5 receptions | 2 (0 to 4.1) | 54.1% | -105 betmgm | 51.2% | usual 3.9 targets, lately 4.0; team is favored by 3, expected to score 22 |
| EARLY | Omar Cooper Jr. (NYJ) | under 2.5 receptions | 2 (0 to 4) | 62.5% | -147 draftkings | 59.5% | usual 3.7 targets, lately 3.2; team is favored by 2.5, expected to score 22 |
| EARLY | Ted Hurst (TB) | under 3.5 receptions | 2.9 (1 to 5.1) | 62.5% | -148 draftkings | 59.7% | usual 4.4 targets, lately 5.6; team is favored by 3, expected to score 22 |
| EARLY | Zachariah Branch (ATL) | under 3.5 receptions | 2.9 (1 to 5.2) | 56.4% | -117 draftkings | 53.9% | usual 2.7 targets, lately 3.5; snap share up 22 points last game; teammates who had 33% of the targets are out or new; team is an underdog by 3, expected to score 19; different starting quarterback than last game |
| EARLY | Breece Hall (NYJ) | under 2.5 receptions | 1.9 (0 to 4.1) | 62.7% | -150 betmgm | 60.0% | usual 3.4 targets, lately 3.5; snap share down 17 points last game; team is favored by 2.5, expected to score 22 |
| EARLY | Rachaad White (WAS) | under 1.5 receptions | 0.9 (0 to 2.6) | 66.9% | -180 fanduel | 64.3% | usual 2.2 targets, lately 1.5; snap share down 14 points last game; team is an underdog by 7, expected to score 18 |
| EARLY | Tony Pollard (TEN) | under 3.5 receptions | 3 (1 to 5.1) | 65.0% | -167 draftkings | 62.5% | usual 3.3 targets, lately 3.9; snap share up 20 points last game; teammates who had 22% of the targets are out or new; team is an underdog by 3, expected to score 24 |
| EARLY | Cade Otton (TB) | under 3.5 receptions | 3 (1 to 6.2) | 63.6% | -159 draftkings | 61.4% | usual 4.8 targets, lately 4.8; team is favored by 3, expected to score 22 |
| EARLY | Tee Higgins (CIN) | under 4.5 receptions | 4.1 (1.9 to 7.9) | 46.8% | +121 draftkings | 45.2% | usual 7.2 targets, lately 6.6; team is favored by 9.5, expected to score 32 |

### Big-gap alarm

Picks 2 points or more from the price are checked a second time for injury and quarterback news. CHECK means a question is open, so it is not a pick. Passing the check does not make a pick good: past picks this far from the price hit 53% when we said 57%. Role changes are shown but have not marked the bad ones.

| Result | Player | Pick | Gap | News | Role |
|---|---|---|---|---|---|
| EARLY, checked | Andrei Iosivas (CIN) | under 1.5 receptions | 6.1 points | nothing open | snap share down 27 points last game |
| EARLY, checked | Kenyon Sadiq (NYJ) | under 2.5 receptions | 5.2 points | nothing open | no change |
| EARLY, checked | KC Concepcion (CLE) | under 4.5 receptions | 4.9 points | nothing open | no change |
| EARLY, checked | Tyrone Tracy (NYG) | under 35.5 rush + rec yards | 4.3 points | nothing open | no change |
| EARLY, checked | Tyrone Tracy (NYG) | under 22.5 rushing yards | 3.9 points | nothing open | no change |
| EARLY, checked | Adonai Mitchell (NYJ) | under 2.5 receptions | 3.8 points | nothing open | snap share down 9 points last game |
| EARLY, checked | Jahmyr Gibbs (DET) | under 4.5 receptions | 3.6 points | nothing open | snap share up 14 points last game |
| EARLY, checked | Xavier Worthy (KC) | under 1.5 receptions | 3.6 points | nothing open | snap share down 20 points last game |
| EARLY, checked | Josh Downs (KC) | under 3.5 receptions | 3.5 points | nothing open | snap share down 19 points last game |
| EARLY, checked | Travis Kelce (KC) | under 5.5 receptions | 3.5 points | nothing open | no change |
| EARLY, checked | Xavier Restrepo (TEN) | under 5.5 receptions | 3.4 points | nothing open | snap share up 42 points last game; teammates who had a big share of the work are out or new |
| EARLY, checked | Omar Cooper Jr. (NYJ) | under 2.5 receptions | 3.0 points | nothing open | no change |
| CHECK | Romeo Doubs (NE) | under 2.5 receptions | 3.0 points | his quarterback is not certain to play | no change |
| CHECK | DeMario Douglas (NE) | under 2.5 receptions | 2.9 points | his quarterback is not certain to play | no change |
| EARLY, checked | Jalen McMillan (TB) | under 2.5 receptions | 2.9 points | nothing open | no change |
| EARLY, checked | Ted Hurst (TB) | under 3.5 receptions | 2.9 points | nothing open | no change |
| EARLY, checked | Breece Hall (NYJ) | under 2.5 receptions | 2.7 points | nothing open | snap share down 17 points last game |
| CHECK | Hunter Henry (NE) | under 3.5 receptions | 2.7 points | his quarterback is not certain to play | no change |
| EARLY, checked | Rachaad White (WAS) | under 1.5 receptions | 2.6 points | nothing open | snap share down 14 points last game |
| EARLY, checked | Zachariah Branch (ATL) | under 3.5 receptions | 2.5 points | nothing open | different starting quarterback than last game; snap share up 22 points last game; teammates who had a big share of the work are out or new |
| EARLY, checked | Tony Pollard (TEN) | under 3.5 receptions | 2.5 points | nothing open | snap share up 20 points last game; teammates who had a big share of the work are out or new |
| EARLY, checked | Cade Otton (TB) | under 3.5 receptions | 2.2 points | nothing open | no change |
| EARLY, checked | Jahan Dotson (ATL) | under 3.5 receptions | 2.0 points | nothing open | different starting quarterback than last game; snap share up 24 points last game; teammates who had a big share of the work are out or new |

### Most likely breakouts

| Player | Breakout means | Chance | Projection | Why |
|---|---|---|---|---|
| Sean Tucker (TB) | 60+ rushing yards | 54.0% | 62.8 | usual 5.9 carries, lately 8.6; snap share up 42 points last game; teammates who had 61% of the carries are out or new; team is favored by 3, expected to score 22 |
| Brian Robinson (ATL) | 60+ rushing yards | 42.0% | 50.1 | usual 7.4 carries, lately 8.0; teammates who had 44% of the carries are out or new; team is an underdog by 3, expected to score 19; different starting quarterback than last game |
| Rhamondre Stevenson (NE) | 81+ rushing yards | 37.0% | 67.2 | usual 13.0 carries, lately 16.2; snap share up 21 points last game; team is an underdog by 2.5, expected to score 19 |
| Omarion Hampton (LAC) | 86+ rushing yards | 36.0% | 69.5 | usual 14.3 carries, lately 15.0; snap share up 24 points last game; team is favored by 3.5, expected to score 22 |
| Xavier Restrepo (TEN) | 60+ receiving yards | 34.0% | 45.8 | usual 4.7 targets, lately 6.0; snap share up 42 points last game; teammates who had 22% of the targets are out or new; team is an underdog by 3, expected to score 24 |
| Ollie Gordon (MIA) | 69+ rushing yards | 33.0% | 54.4 | usual 11.0 carries, lately 13.1; snap share down 17 points last game; team is an underdog by 3.5, expected to score 19 |
| Elic Ayomanor (TEN) | 60+ receiving yards | 32.0% | 44.2 | usual 4.5 targets, lately 4.6; snap share up 27 points last game; teammates who had 22% of the targets are out or new; team is an underdog by 3, expected to score 24 |
| Ladd McConkey (LAC) | 79+ receiving yards | 31.0% | 58.1 | usual 5.8 targets, lately 5.8; snap share up 14 points last game; team is favored by 3.5, expected to score 22 |
| Tyler Allgeier (ARI) | 72+ rushing yards | 29.0% | 49.4 | usual 11.7 carries, lately 16.4; snap share up 11 points last game; team is an underdog by 6.5, expected to score 19; different starting quarterback than last game |
| Jordan Addison (MIN) | 68+ receiving yards | 28.0% | 45.9 | usual 5.6 targets, lately 6.1; team is favored by 7, expected to score 25 |
| Ashton Jeanty (LV) | 68+ rushing yards | 28.0% | 46.4 | usual 13.2 carries, lately 12.9; team is favored by 3, expected to score 27 |
| Jahan Dotson (ATL) | 60+ receiving yards | 26.0% | 39.1 | usual 3.6 targets, lately 5.0; snap share up 24 points last game; teammates who had 33% of the targets are out or new; team is an underdog by 3, expected to score 19; different starting quarterback than last game |
| Bhayshul Tuten (JAX) | 80+ rushing yards | 26.0% | 59.6 | usual 13.6 carries, lately 18.0; team is favored by 3.5, expected to score 30; different starting quarterback than last game |
| Tony Pollard (TEN) | 121+ rushing yards | 26.0% | 92.4 | usual 18.7 carries, lately 23.0; snap share up 20 points last game; team is an underdog by 3, expected to score 24 |
| Tre Tucker (LV) | 66+ receiving yards | 25.0% | 43.3 | usual 5.4 targets, lately 4.7; snap share down 19 points last game; team is favored by 3, expected to score 27 |

Which types of player we read well, every call of 20% or more since 2025. A weak type fell short of what we said in both seasons, so it is shown no higher than its own hit rate, and its middle projection is the number to use.

| Type | Broke out | 2025, hit / said | 2026, hit / said | At 39% or more | Treated as |
|---|---|---|---|---|---|
| running back rushing | 124 of 401 | 29.0% / 29.7% | 32.8% / 29.9% | 36 of 59 | as said |
| wide receiver | 158 of 656 | 22.2% / 24.6% | 26.4% / 24.3% | 0 of 2 | as said |
| tight end | 54 of 277 | 21.0% / 24.1% | 17.4% / 23.7% | 0 of 1 | weak, 19.3% at most |
| running back catching | 4 of 21 | 16.7% / 23.7% | 22.2% / 22.2% | 0 of 0 | as said |
| quarterback runs | 1 of 18 | 0.0% / 24.0% | 16.7% / 23.4% | 0 of 0 | weak, 8.1% at most |

### The line jumped

The book's line is at least 1.25 times the player's usual. Such players broke out 28% of the time in 2025 (196) and 34% in 2026 through week 15 (180), 6 and 10 points more often than we said. It is a breakout sign, not an over: they beat the line itself about half the time.

| Player | Usual | Line | Breakout means | Our chance |
|---|---|---|---|---|
| Sean Tucker (TB) | 25.9 | 75.5 rushing yards | 60+ | 54.0% |
| Brian Robinson (ATL) | 28.8 | 59.5 rushing yards | 60+ | 42.0% |
| Rhamondre Stevenson (NE) | 53.7 | 69.5 rushing yards | 81+ | 37.0% |
| Xavier Restrepo (TEN) | 29.3 | 52.5 receiving yards | 60+ | 34.0% |
| Ollie Gordon (MIA) | 45.8 | 57.5 rushing yards | 69+ | 33.0% |
| Elic Ayomanor (TEN) | 35.9 | 51.5 receiving yards | 60+ | 32.0% |
| Anthony Richardson (IND) | 35.7 | 49.5 rushing yards | 60+ | 27.0% |
| Jahan Dotson (ATL) | 33.8 | 42.5 receiving yards | 60+ | 26.0% |
| Gunnar Helm (TEN) | 26.6 | 35.5 receiving yards | 60+ | 21.0% |
| Laquon Treadwell (IND) | 18 | 29.5 receiving yards | 60+ | 17.0% |
| Chris Bell (MIA) | 21.2 | 30.5 receiving yards | 60+ | 17.0% |
| Anthony Gould (IND) | 19.1 | 33.5 receiving yards | 60+ | 14.0% |
| Zachariah Branch (ATL) | 20.2 | 35.5 receiving yards | 60+ | 11.0% |
| Jordan Watkins (SF) | 23.9 | 31.5 receiving yards | 60+ | 6.0% |

### Breakouts we named before kickoff

2 of 10 graded calls got there; the chances we froze for them add up to 1.6. Hits by who named them: hand 2 of 10; model 0 of 0. Misses stay in.

| Game | Player | Named by | Needed | Got | Result |
|---|---|---|---|---|---|
| 2026_16_HOU_PHI | Nico Collins | hand | 99 receiving yards | 8 | miss |
| 2026_16_HOU_PHI | DeVonta Smith | hand | 104 receiving yards | 44 | miss |
| 2026_16_HOU_PHI | Tank Bigsby | hand | 60 rushing yards | 69 | hit |
| 2026_16_HOU_PHI | Makai Lemon | hand | 60 receiving yards | 34 | miss |
| 2026_16_GB_CHI | Savion Williams | hand | 60 receiving yards | 105 | hit |
| 2026_16_GB_CHI | Christian Watson | hand | 109 receiving yards | 57 | miss |
| 2026_16_GB_CHI | Luther Burden | hand | 89 receiving yards | 22 | miss |
| 2026_16_GB_CHI | Rome Odunze | hand | 99 receiving yards | 16 | miss |
| 2026_16_LA_SEA | Colby Parkinson | hand | 60 receiving yards | 30 | miss |
| 2026_16_LA_SEA | AJ Barner | hand | 60 receiving yards | 12 | miss |
| 2026_16_ARI_NO | Tyler Allgeier | model | 72 rushing yards |  | waiting |
| 2026_16_ARI_NO | Jordyn Tyson | model | 60 receiving yards |  | waiting |
| 2026_16_ARI_NO | Harrison Wallace | model | 81 receiving yards |  | waiting |
| 2026_16_CAR_PIT | Jalen Coker | model | 78 receiving yards |  | waiting |
| 2026_16_CAR_PIT | Rico Dowdle | model | 60 rushing yards |  | waiting |
| 2026_16_CAR_PIT | DK Metcalf | model | 79 receiving yards |  | waiting |
| 2026_16_CIN_IND | Tyler Warren | model | 61 receiving yards |  | waiting |
| 2026_16_CIN_IND | Anthony Richardson | model | 60 rushing yards |  | waiting |
| 2026_16_CIN_IND | Chase Brown | model | 80 rushing yards |  | waiting |
| 2026_16_CIN_IND | Laquon Treadwell | model | 60 receiving yards |  | waiting |
| 2026_16_CIN_IND | Anthony Gould | model | 60 receiving yards |  | waiting |
| 2026_16_CLE_BAL | Denzel Boston | model | 60 receiving yards |  | waiting |
| 2026_16_CLE_BAL | Zay Flowers | model | 112 receiving yards |  | waiting |
| 2026_16_CLE_BAL | Ja'Kobi Lane | model | 60 receiving yards |  | waiting |
| 2026_16_JAX_DAL | Bhayshul Tuten | model | 80 rushing yards |  | waiting |
| 2026_16_JAX_DAL | Jakobi Meyers | model | 79 receiving yards |  | waiting |
| 2026_16_JAX_DAL | Parker Washington | model | 101 receiving yards |  | waiting |
| 2026_16_LAC_MIA | Omarion Hampton | model | 86 rushing yards |  | waiting |
| 2026_16_LAC_MIA | Ladd McConkey | model | 79 receiving yards |  | waiting |
| 2026_16_LAC_MIA | Ollie Gordon | model | 69 rushing yards |  | waiting |
| 2026_16_LAC_MIA | Chris Bell | model | 60 receiving yards |  | waiting |
| 2026_16_NE_NYJ | Rhamondre Stevenson | model | 81 rushing yards |  | waiting |
| 2026_16_NE_NYJ | Mack Hollins | model | 61 receiving yards |  | waiting |
| 2026_16_NE_NYJ | Braelon Allen | model | 83 rushing yards |  | waiting |
| 2026_16_NYG_DET | Isaiah Likely | model | 69 receiving yards |  | waiting |
| 2026_16_NYG_DET | Sam LaPorta | model | 63 receiving yards |  | waiting |
| 2026_16_NYG_DET | Malachi Fields | model | 60 receiving yards |  | waiting |
| 2026_16_SF_KC | George Kittle | model | 82 receiving yards |  | waiting |
| 2026_16_SF_KC | Keenan Allen | model | 64 receiving yards |  | waiting |
| 2026_16_SF_KC | Travis Kelce | model | 84 receiving yards |  | waiting |
| 2026_16_SF_KC | Jordan Watkins | model | 60 receiving yards |  | waiting |
| 2026_16_TB_ATL | Sean Tucker | model | 60 rushing yards |  | waiting |
| 2026_16_TB_ATL | Brian Robinson | model | 60 rushing yards |  | waiting |
| 2026_16_TB_ATL | Kyle Pitts | model | 60 receiving yards |  | waiting |
| 2026_16_TB_ATL | Jahan Dotson | model | 60 receiving yards |  | waiting |
| 2026_16_TB_ATL | Zachariah Branch | model | 60 receiving yards |  | waiting |
| 2026_16_TEN_LV | Xavier Restrepo | model | 60 receiving yards |  | waiting |
| 2026_16_TEN_LV | Elic Ayomanor | model | 60 receiving yards |  | waiting |
| 2026_16_TEN_LV | Ashton Jeanty | model | 68 rushing yards |  | waiting |
| 2026_16_WAS_MIN | Jordan Addison | model | 68 receiving yards |  | waiting |
| 2026_16_WAS_MIN | T.J. Hockenson | model | 66 receiving yards |  | waiting |
| 2026_16_WAS_MIN | Justin Jefferson | model | 113 receiving yards |  | waiting |
