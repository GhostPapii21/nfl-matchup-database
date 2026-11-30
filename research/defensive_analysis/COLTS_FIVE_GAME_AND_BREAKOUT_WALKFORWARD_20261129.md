# Defensive-side and breakout-signal research: November 29, 2026

**Status: research-only, not a calibrated prop model.** The historical ESPN summary and boxscore source was read on November 29, 2026. Source and scripts:
- `tools/five_game_pass_protection_audit.py`: five most recent Indianapolis games (local Eastern dates)
- `tools/defender_prop_opportunity.py`: frozen pregame rusher/coverage-candidate evidence from `dashboard/data/2026_12_*.json`
- `tools/walkforward_breakout_research.py`: prior-three-game future-event screening without future-game stats in the features
- `tools/run_sunday_v72_scheduled.sh`: updated to execute the defender candidate and breakout research screens, plus the directional pass/run screen before the engine
- Seven available source/evidence unit tests executed successfully (`tools.tests.test_pregame_directional_defense` + `tools.tests.test_defensive_backtest`).
The Sunday orchestration remains dated November 29 and is **not evidence of automatic production scheduling in future weeks**.

## Indianapolis Colts: last five actual games, sack attribution
| Game ET date | Opponent | Colts QB sacks taken | Pass-target destinations: left/middle/right |
|---|---|---:|---|
| Nov 1 | Jacksonville | 4 | 18 / 6 / 5 |
| Nov 8 | Dallas | 2 | 13 / 6 / 15 |
| Nov 15 | Miami | 1 | 11 / 2 / 8 |
| Nov 19 | Houston | 2 | 12 / 9 / 8 |
| Nov 29 | NY Giants | 0 | 12 / 4 / 9 |
| **Total** | | **9** | **66 / 27 / 45** |

**Sacks by QB:** 8 of these sacks were against Daniel Jones; 1 against Anthony Richardson Sr. Richardson's first 2026 start on Nov 29 yielded zero sacks. This is not proof the offensive line fundamentally fixed its protections: changed QB movement, opponents, game plan and pass attempts confound the result.

**PBP sack defenders and plays:**
- Nov 1 JAX: Travon Walker, Foyesade Oluokun, Arik Armstead and Josh Hines-Allen (split), J. Huskey against Richardson. Four sacks total.
- Nov 8 DAL: C. Downs, Rashan Gary. Two.
- Nov 15 MIA: C. Robinson. One.
- Nov 19 HOU: Jadeveon Clowney and Will Anderson Jr. (safety). Two.
- Nov 29 NYG: zero Colts sacks taken, so no sack-entry weakness was exposed in this matchup.

**Critical methodology:** The 66/27/45 passing direction figures are **QB throws toward the left, middle or right destination**. They do **not** indicate where an edge rusher arrived from or whether the LT, RT or guard allowed pressure. The ESPN standard drive PBP only identifies a defender and sack location on the field. Offensive tackle/guard losing assignment, rush approach side and protection type are unknown until film/NGS/PFF pressure charting is connected. Do not recommend a player sack prop based on these throw-direction counts.

## Real defensive multi-sack producers on the November 29 early/late final slate

Official boxscore defensive sacks, with fractional-sack credit preserved:
| Defense | Player | Sacks | QB hits |
|---|---|---:|---:|
| Baltimore | Mike Green | 2.5 | 3 |
| Baltimore | Ethan Burke | 2.5 | 3 |
| San Francisco | Osa Odighizuwa | 2.5 | 3 |
| San Francisco | Nick Bosa | 2 | 2 |
| Cincinnati | Boye Mafe | 2 | 2 |
| New York Jets | David Bailey | 2 | 3 |
| Minnesota | Jalen Redmond | 1.5 | 2 |
| Minnesota | Andrew Van Ginkel | 1.5 | 2 |
| Jacksonville | Josh Hines-Allen | 1.5 | 3 |
| San Francisco | DeForest Buckner | 1.5 | 2 |

The "defenders made multiple sacks" observation is validated, but **there is no verified evidence yet assigning the victim offensive line's leak to a particular edge/interior gap**.
For Indianapolis **defense** vs NYG, Latu and Adebawore each recorded 1 sack; Indianapolis offense vs NYG allowed zero. Analyze offense and defense separately.

## Prior-week breakout signal benchmark (exploratory)
From 2026 Week 12 frozen player role logs, only earlier games were input as features for each test week (evaluation weeks 6-11). Population is *selected roster players still present in the Week 12 boards*; not a complete representative league sample. Historical matchup, coach, QB, opponent coverage, injury/snap and price data were **not** included. The run is a walk-forward role-signal test, NOT a future-dated betting simulation or calibrated market-edge calculation.

For receivers: previous-three-game mean >=7 targets triggers for **next 80+ receiving yards**. Compared with previous-three-game mean >=80 receiving yards:
- **Volume signal**: 881 player-game examples, 155 flags, 42 true positives, 113 false positives, 47 misses; 27.1% flagged-hit precision, 47.2% recall, 10.1% base rate.
- **Previous yards baseline**: 58 flags, 21 hits, 37 false positives; 36.2% precision, 23.6% recall. **Higher precision, lower recall.**
For rushers: previous-three-game mean >=16 carries triggers for **next 100+ rushing yards**. Compared with prior three games >=100 rushing yards:
- **Volume signal**: 358 player-game examples, 61 flags, 18 hits, 43 false positives, 12 misses; 29.5% precision, 60.0% recall, 8.4% base rate.
- **Previous yards baseline**: 17 flags, 3 hits, 14 false positives; 17.6% precision, 10.0% recall.

**Conclusions:** A simple prior-volume screen finds more future breakouts, but includes many false positives. It does not justify blindly betting 80-/100-yard overs. In this small selected sample, the receiver yardage-baseline screen is actually more precise than the volume screen, though much less sensitive. For profitable decisions, fit as-of opponent defense, man/zone, blitz and actual defender alignment, injuries, QB change, play-script/pace, first read, route and target depth, and available market odds; then validate on **untouched later dates**.

## Implementation / unresolved
- Ten frozen Week 12 boards processed and 160 individual pass-rush candidate rows output by `tools/defender_prop_opportunity.py`; includes defender pressures/game, sacks/game, opposing QB season sack rate, and interception coverage metrics when present.
- The priority index is merely a **research ranking**; no calibrated sack or interception win probability, nor edge-versus-vig or expected profit.
- Active/inactive roster and per-play pressure arrival side remain unverified for each individual candidate. High prior rates based on tiny QB dropback samples can badly overstate risk. Fail closed on any specified LT/RT weakness.
- Required before forward deployment: verified blocker-beaten/pressure-side feed, defender alignment, official game-day active status; separate QB pressure under blitz and four-man rush, target-catchability, interception-worthy throw and total opportunities; evaluate prior five/ten-game stability and out-of-sample reliability.
- Existing tracked deficiency: https://github.com/GhostPapii21/nfl-matchup-database/issues/172

## Roster-collision data quality finding
The frozen historical defensive pass-rush source associated **DeForest Buckner** with both Indianapolis and San Francisco for this slate. Official San Francisco reporting verifies he was acquired from Indianapolis in October 2026. The same-slate defensive ranking now flags both occurrences as `ROSTER_COLLISION_HOLD` until verified current team / active status; it will not present that player's stale IND row as a valid current-day defensive candidate. This is a historical aggregation / transaction timing problem, not evidence he played for two teams simultaneously.
Source: https://www.49ers.com/news/the-49ers-acquire-dl-deforest-buckner
Script guardrail: `tools/defender_prop_opportunity.py`, commit `78217ad1742f2e1733a033b8bd1e63ef35868f1f`.
