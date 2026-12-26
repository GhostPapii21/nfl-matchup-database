# MNF NE @ KC slips (Claude) — FROZEN v1 (10:15 AM ET, before inactives)

Frozen 2026-12-21T15:12:33+00:00 (kickoff 2026-12-22 01:15 UTC = 8:15 PM ET). Lines: FanDuel + Pinnacle pulled 2026-12-21T15:05:21+00:00. Sim: 4,000 play-by-play trials, data through 2026-12-21T05:50:00+00:00.

## Game script (our read)
- **KC 24, NE 13 range, KC controls it.** Market KC -10.5, total 36.5, wind 20 mph sustained / 31 gusts from the south at kickoff (NWS). Wind takes away deep throws for both QBs, so both offenses live short.
- **KC wins on the ground.** Walker is the bell cow again: 20 and 19 carries in weeks 13-14, Emmett Johnson 1 carry in each. A leading KC grinds the 4th quarter. Walker has only run 3.0 yds/carry the last two weeks, so we step DOWN to 60+ instead of chasing the 87.5 line.
- **KC's passing goes to Rice and Kelce short.** NE is a WR funnel: 166 WR yds/g allowed (#26), slot 11.1 yds per target, zone 69%. Mahomes is playing through a grade 1 hamstring (full practices), which favors quick throws.
- **NE chases with checkdowns.** DeVito (ribs, questionable, expected to play) faces a 34% pressure rate and only threw for 163 last week. KC shuts down WRs (fewest WR catches allowed, #1) but gives TEs the most catches in the league (6.3/g). So NE's volume goes to Stevenson out of the backfield (4 catches on 5 targets in each of the last 3) and Hunter Henry (22+ yds in each of his last 6).
- **Off the slips on purpose:** Hollins (2 of 9 last week, outside WR into KC's #2 WR defense and the wind), Douglas (questionable, ankle/hip), DeVito passing (wind + ribs), Emmett Johnson (lost the job), Downs (healthy but splits with Rice; not in our sim). No TD legs (TD legs were 6 of 11 losing legs on 12-06).
- **What would break it:** NE keeps it close and KC throws more (Walker under 60), or DeVito can't finish and the rookie backup checks down even more (helps Stevenson, hurts Henry yardage).

Our chance = FanDuel's price with the alt-rung tax removed (anchored to the two-way main line), moved by our read. Joint chance = the 4,000 sim trials, with every leg set to our chance (rank copula), so the sim only decides how legs move together.

## Slip 1: script core (5 legs, highest hit chance)

**5 legs** (KC 3, NE 2). Product of FanDuel leg prices **+444** (FanDuel's real SGP price will be shorter). Our chance all hit **13.2%** (95% range 12.2%-14.3%), fair **+655**. Lift vs independent legs 0.94.

| leg | FanDuel | FanDuel says | our chance | why |
|---|---|---|---|---|
| Kenneth Walker III 60+ rush yds | -470 | 80% | 80% | Bell cow again: 20 and 19 carries the last two games (E.Johnson 1 carry each). KC -10.5 leading script adds 4th-quarter carries. 60/59 yds those games, so step DOWN to 60+, not the 87.5 line. |
| Rashee Rice 3+ receptions | -215 | 64% | 67% | NE is the WR funnel: 166 WR yds/g allowed (#26), slot 11.1 yds/target, 69% zone. Rice 3+ catches in 5 of last 6, short game survives the wind. |
| Travis Kelce 30+ rec yds | -245 | 63% | 63% | 30+ in 7 of last 8 (14 the miss). NE is good vs TEs (44.9/g, #7), so we agree with the price, no step up. |
| Rhamondre Stevenson 3+ receptions | -225 | 64% | 68% | Trailing script: NE +10.5 with a hurt DeVito in 20 mph wind = checkdowns. 4 catches on 5 targets in each of the last 3; KC pressure 34% and only 2.94 s to throw. |
| Hunter Henry 20+ rec yds | -198 | 59% | 62% | KC gives TEs the most catches in the league (6.3/g, #30) while shutting down WRs (#1). Henry 22+ in each of the last 6. |

Grok's generator (PR 357) would reject 10 of the 10 pairs in this slip, mostly as 'unclassified pair' (not one of its 5 hand-coded types). Priced anyway with its joint.py on the sim trials.

## Slip 2: script plus (6 legs, KC wins and leads on the ground, NE throws short)

**6 legs** (KC 3, NE 3). Product of FanDuel leg prices **+1426** (FanDuel's real SGP price will be shorter). Our chance all hit **6.9%** (95% range 6.1%-7.7%), fair **+1360**. Lift vs independent legs 1.38.

| leg | FanDuel | FanDuel says | our chance | why |
|---|---|---|---|---|
| Kenneth Walker III 80+ rush yds | -166 | 61% | 58% | Same volume case, but 3.0 yds/carry the last two weeks: we sit a touch under the market at 80+. |
| Rashee Rice 40+ rec yds | +116 | 44% | 46% | Same WR-funnel matchup; 49+ in 4 of his last 6 full games. |
| KC moneyline | -650 | 83% | 80% | Market win chance (sim margin shifted to Pinnacle's -10.5 cover price). |
| Rhamondre Stevenson 3+ receptions | -225 | 64% | 68% | Trailing script: NE +10.5 with a hurt DeVito in 20 mph wind = checkdowns. 4 catches on 5 targets in each of the last 3; KC pressure 34% and only 2.94 s to throw. |
| Hunter Henry 3+ receptions | -132 | 53% | 56% | Same TE funnel; 3+ catches in 5 of last 7. |
| Hunter Henry 20+ rec yds | -198 | 59% | 62% | KC gives TEs the most catches in the league (6.3/g, #30) while shutting down WRs (#1). Henry 22+ in each of the last 6. |

Grok's generator (PR 357) would reject 14 of the 15 pairs in this slip, mostly as 'unclassified pair' (not one of its 5 hand-coded types). Priced anyway with its joint.py on the sim trials.

## Slip 3: same-player stacks (6 legs, tests the pair Rico's history and our study say is strongest)

**6 legs** (KC 3, NE 3). Product of FanDuel leg prices **+1552** (FanDuel's real SGP price will be shorter). Our chance all hit **9.1%** (95% range 8.2%-10.0%), fair **+1002**. Lift vs independent legs 1.74.

| leg | FanDuel | FanDuel says | our chance | why |
|---|---|---|---|---|
| Kenneth Walker III 60+ rush yds | -470 | 80% | 80% | Bell cow again: 20 and 19 carries the last two games (E.Johnson 1 carry each). KC -10.5 leading script adds 4th-quarter carries. 60/59 yds those games, so step DOWN to 60+, not the 87.5 line. |
| Rashee Rice 3+ receptions | -215 | 64% | 67% | NE is the WR funnel: 166 WR yds/g allowed (#26), slot 11.1 yds/target, 69% zone. Rice 3+ catches in 5 of last 6, short game survives the wind. |
| Rashee Rice 40+ rec yds | +116 | 44% | 46% | Same WR-funnel matchup; 49+ in 4 of his last 6 full games. |
| Rhamondre Stevenson 3+ receptions | -225 | 64% | 68% | Trailing script: NE +10.5 with a hurt DeVito in 20 mph wind = checkdowns. 4 catches on 5 targets in each of the last 3; KC pressure 34% and only 2.94 s to throw. |
| Rhamondre Stevenson 20+ rec yds | -102 | 50% | 51% | Same checkdown role, but yards after the catch vary (1 yard on 4 catches last week). |
| Hunter Henry 20+ rec yds | -198 | 59% | 62% | KC gives TEs the most catches in the league (6.3/g, #30) while shutting down WRs (#1). Henry 22+ in each of the last 6. |

Grok's generator (PR 357) would reject 15 of the 15 pairs in this slip, mostly as 'unclassified pair' (not one of its 5 hand-coded types). Priced anyway with its joint.py on the sim trials.

## Grading

`python -m rico_slips.grade_model_slips --csv rico_slips/data/model_slips_2026-12-21_NE_KC.csv --date 20261221 --refresh`
Add Grok's and ChatGPT's legs to the same CSV (model = Grok / ChatGPT, one row per leg, threshold as FanDuel's X+ number) and the grader scores all three side by side.
