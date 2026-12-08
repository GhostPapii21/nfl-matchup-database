# Rico's slip history, Sep 25 to Dec 6 2026: what he wins on, and does it still hold?

Run: `python -m rico_slips.history` (add `--board-snapshot <snap.json>` to re-export the board).
Every rate below has its sample size and a 95% range (Wilson). Most samples are small: read the ranges, not the point.

## Where the slips came from
| stretch | source | legs |
|---|---|---|
| 1. Sep 25 - Oct 6 | Mr. Pay to Play board (all graded legs) + ATL@NO 10-05 ticket text | 155 (NFL 112, NHL 33, WNBA 10) |
| 2. Oct 26 - Nov 1 | repo postmortems DAL-PHI 10-26, CAR-GB 10-29, wk8 playlog slip legs 11-01 (FD, PrizePicks, Underdog) | 71 |
| 3. Nov 30 | CAR-TB MNF screenshots (7 tickets) | 40 |
| 4. Dec 6 | the 5 slips logged on 12-06 | 40 |

One row per distinct leg per day (the same leg on three tickets counts once). Not covered: the 0925-0927 tickets
(the board only lists their missed legs), the CHI-SEA 11-02 slips (legs not saved), DEN-PIT 11-27 (never confirmed placed),
and the bigger multi-sport bet log (not reachable here). Personal money totals were left out on purpose.

## By sport
| sport | legs hit | range | note |
|---|---|---|---|
| NFL | 176/261 (67%) | 62-73% | |
| NHL | 28/33 (85%) | 69-93% | one night (Oct 6); shots 18/21, goals 5/6, moneyline 1/2. All 4 NHL tickets still lost |
| WNBA | 7/10 (70%) | 40-89% | one night; assists legs were the misses |

The NHL and WNBA numbers are one night each. They do not say anything about NFL, and they are too small to use for NHL either.

## NFL by market, and whether it held
| market | all | 1. Sep-Oct 6 | 2. Oct 26-Nov 1 | 3. Nov 30 | 4. Dec 6 | verdict |
|---|---|---|---|---|---|---|
| yardage (alt rec/rush/rush+rec/pass) | 91/126 (72%) | 30/47 | 18/27 | 21/27 | 22/25 | **holds**: his best market every stretch |
| receptions | 31/49 (63%) | 14/20 | 7/18 | 6/6 | 4/5 | mixed; the 6+ rungs are the weak part |
| anytime TD | 29/39 (74%) | 17/23 | 3/4 | 4/4 | 5/8 | OK on lead backs; not proven at the price |
| 2+ TD | 4/14 (29%) | 3/11 | 0/1 | 1/1 | 0/1 | **weakness holds** |
| half / quarter legs | 9/12 | 3/3 | 6/8 | - | 0/1 | 1Q yardage hit; half TDs 1/3 |
| fantasy / targets / completions | 7/14 (50%) | 3/7 | 4/7 | - | - | coin flip, PrizePicks only |
| game totals / sides | 5/7 | - | 3/5 | 2/2 | - | too few |

Rungs (NFL, all stretches):
| market | rung | hit | range |
|---|---|---|---|
| rec yds | under 30 | 15/19 (79%) | 57-92% |
| rec yds | 30-59 | 19/29 (66%) | 47-80% |
| rec yds | 60-89 | 13/20 (65%) | 43-82% |
| rush+rec yds | 60-89 | 11/12 (92%) | 65-99% |
| rush yds | 60-89 | 9/14 (64%) | 39-84% |
| receptions | 1-3 | 13/17 (76%) | 53-90% |
| receptions | 4-5 | 10/14 (71%) | 45-88% |
| receptions | **6+** | **8/18 (44%)** | 25-66% |

Book: FanDuel alt rungs hit 79/105 yardage legs (75%); PrizePicks/Underdog main lines 12/21 (57%) and receptions 3/10.
Timing: legs built live hit 26/29 (90%); pregame-marked legs 30/52 (58%). Live legs are cheaper to hit because part of the
game is already known, and we do not have the live prices, so this is not an edge by itself.

## Against the price
Hit rate alone flatters safe rungs: a -400 leg should hit 80%. Where we have the pregame price (40 legs, mostly TDs from the
board and FanDuel ladders), his legs hit **50% vs 51% needed**. So he picks about as well as FanDuel prices, not better, yet.
2+ TD: 1/8 vs 30% needed. Anytime TD: 11/14 vs 66% needed (small). Receptions: 1/5 vs 42%.

## Tickets: the real leak is leg count
| legs | NFL tickets cashed | range |
|---|---|---|
| 2-4 | 1/2 | |
| 5-7 | 1/14 | 1-32% |
| 8-10 | 3/21 | 5-35% |
| 11+ | 0/6 | 0-39% |

5 of 43 NFL tickets cashed (plus a PrizePicks flex and a round robin that paid back part of the stake). With legs hitting
67-75%, an 8-leg slip should land about 4-10% of the time, and that is what happened. The legs are mostly fine; ten of them
on one ticket is what loses.

## What changed in the slip builder (only what held)
1. Receptions rungs of 6+ only on STEP UP players (6+ hit 8/18 and was weak in 3 of 4 stretches).
2. 2+ TD and first-half TD legs stay out (already a rule; the history agrees: 4/14 and 1/3).
3. Every leg now shows Rico's own record on that market and rung, and the slip page shows his cash rate by leg count.
Not changed: anytime TD rule (his record on lead backs is fine, but it is not proven against price), and no weight from
NHL/WNBA/PrizePicks habits.
