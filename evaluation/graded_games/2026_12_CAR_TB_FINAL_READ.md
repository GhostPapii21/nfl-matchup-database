# Panthers 38, Buccaneers 20: full-game model postmortem

**Date:** November 30, 2026 (Week 12) | **Final:** CAR 38, TB 20 | **Game ID:** 2026_12_CAR_TB

## Verified grading artifacts
- Final ESPN-sourced **183 unique plays**, last event `END GAME`: `research/live_2026_w12/2026_12_CAR_TB_FINAL_183_espn_pbp.jsonl`.
- Render live grader status `FINAL_GRADED`, **55 graded player-market observations**. Grader absolute error by market: receptions **1.67**, receiving yards **23.97**, rushing yards **50.88**, targets **2.02**, carries **5.26**.
- Detailed JSON: `evaluation/graded_games/2026_12_CAR_TB_FINAL.json`, which compares the original pre-inactives 100k-draw baseline and **45 archived book-attributed price observations** (24 distinct player-market combinations). This does not establish a bookmaker-authenticated closing line or calibrated model hit rates.
- Source note: reclassifying play-by-play fumble events as generic `Fumble Recovery (Own)` undercounts the credited McMillan reception and Irving rushing attempt if grouped by event type alone. Use actual official box-score credited statistics rather than summing only `Pass Reception`/`Rush` classes.

## Player result versus initial research model
| Player/market | Full game | DOOE V4 mean | Spatial mean | MC mean | Verdict |
|---|---:|---:|---:|---:|---|
| Jalen Coker rec yards | **162** (6 catches, 1 TD) | 33.0 | 35.4 | 32.0 | **Major miss**: all forecast means ~127–130 yards too low; earlier Coker under 44.5 was decisively wrong |
| Chuba Hubbard rushing | **198** on 25 carries, 3 TD | 59.7 | 64.7 | 79.9 | **Major miss**: right interior and right tackle explosive rushes not sufficiently weighted |
| Bucky Irving rushing | **144** on 15 carries, 2 TD | 60.2 | 77.5 | 96.1 | **Major underprojection**, even in highest MC mean |
| Darren Waller receptions | **1** for 14 yards | 2.2 | 2.3 | 3.0 | Model generally overprojected target conversion; reception over positions lost |
| Tommy Tremble receptions | **1** for 5 yards | 1.9 | 1.9 | 2.5 | Under 2.5 receptions ultimately held, despite some model mean optimism |
| Ted Hurst III receiving | **46** (3 catches) | 25.9 | 23.5 | 22.5 | Underprojected by roughly 20–24 yards |
| Mitchell Evans receiving | **19**, 1 TD | 11.8 | 12.2 | 18.7 | MC yardage mean close; unlikely TD outcome realized |
| Emeka Egbuka | **7 rec, 74 yards, 1 TD** | market-dependent | market-dependent | market-dependent | 7+ catches hit; **80+ yards missed by exactly 6** |
| Tetairoa McMillan | **6 rec, 77 yards** | market-dependent | market-dependent | market-dependent | 70+ yards / 5+ catches hit |
| Chris Godwin Jr. | **5 rec, 39 yards** | market-dependent | market-dependent | market-dependent | Produced despite low initial emphasis |
| Kenny Gainwell | **4 rec, 23 yards** | market-dependent | market-dependent | market-dependent | Route/touch accounting must reflect his actual passing-game usage |
| Bauer Sharp | **3 rec, 36 yards** | No player baseline | No player baseline | No player baseline | **Missed-player alert** from Render scorer |

## Offensive and defensive mechanics seen in the actual plays
**CAR passing against TB:** Coker generated 29 yards deep left (Q2 4:35), 60 deep middle (Q2 0:11), and 45 deep right (Q3 13:33). These three gains alone accounted for **134 of 162 yards (82.7%)**. There was also a 15-yard Q3 touchdown. This is a failure of the target-depth × explosive-tail distribution, not merely target-volume estimation. Named tacklers on those plays are **not proof** of which corner or safety blew coverage; chart routes, shells and assignments from film/NGS before applying permanent CB matchup penalties.

**CAR rushing against TB:** Hubbard produced a 48-yard right-guard run and a 71-yard right-tackle run, accounting for **119 of 198 yards (60.1%)**, plus three short rushing touchdowns. This directly challenges a low-yard, high-run-stop defense prior. Determine whether the repeated same-side gains arose from line displacement, defensive gap fit, scrape/pursuit or game-plan adjustments before modifying a zone-specific defensive weight.

**TB rushing against CAR:** Irving gained 36 and 69 yards through right guard, **105 of 144 yards (72.9%)**, including a 69-yard touchdown. He added an 8-yard rushing touchdown later. His explosive rushing-tail prior and a repeatable right-guard fit risk are underweighted.

**Pass rush vs passing:** The full PBP records **six Baker Mayfield sacks and two Bryce Young sacks**. Mayfield threw two interceptions; Young threw none. The user correctly pointed out the pressure imbalance. Sack totals alone cannot establish the originating offensive-line weak side, man/zone coverage scheme, or whether the sack was a blitz, protection error, coverage sack or QB-created event. Tag those causally from film and dropback records.

**TE / red zone:** Evans scored on a 9-yard TD, despite low modeled anytime-TD likelihood. Waller finished with one reception, losing several reception-heavy props. The three-way Evans/Waller/Tremble route division and target probability by field position must be measured, but one TD from a 5–9% predicted event is not by itself statistical proof of miscalibration.

**Scoring script:** 58 total points versus the observed pregame total near 43.5; the high explosive-play density contributed to the scoring-environment miss. Models need joint game-script tails and pressure-to-explosive transition checks, not only independent player means.

## User tickets graded without outcome inflation
- Six-leg +1266 same-game parlay, **6/6 hit**, screenshot marked settled with $341.61 returned on a $25 stake.
- Three-leg touchdown parlay, **3/3 hit**, screenshot marked settled with $64.48 returned on a $5 stake.
- Eight-leg $10 ticket, **7/8 hit**. Egbuka 80+ receiving yards missed on 74; other legs (including under 60.5 total with 58 points) hit. Its $277.98 display was an **advertised potential payout**, not a win.

## Concrete next regression tests
1. For every WR/TE, store route depth and completed-target explosive category 20+, 40+, 60+ by opponent profile, plus receiving YAC/air-yards distinction where tracking supports.
2. For RBs, classify 15+/30+/60+ runs by true concept, inside/outside front and player-specific share; compare held-out predictive log loss instead of tuning to one game.
3. Improve goal-line opportunity by *actual* <=5 and <=10 carries, TE route share and QB read first/second progression; retain TD uncertainty.
4. Fix shared final-stat parser for `Fumble Recovery (Own)` play types so they retain pass/rush credited stat ownership.
5. Flag all relevant active non-rostered player usage (Bauer Sharp) and test completeness before releasing player board.
6. Reconcile model disagreement against observed errors without using this single game as a sealed calibration set; run a chronological held-out multiweek test with the current engine version.

**Certification:** game graded **complete**; final score and event log verified; model probability calibration **not certified**; film-based coverage responsibility **pending**.

## Additional settled slips from user screenshots

Three more FanDuel screenshots were submitted after the initial audit. The complete leg-level source-derived entries are committed in `2026_12_CAR_TB_FINAL.json`, field `additional_user_ticket_audit`.

| Slip | Stake | Stat thresholds met | Losing legs |
|---|---:|---:|---|
| IMG_3434 | $50 | 7 of 9 | Waller 15+ receiving on **14** (miss 1); Kenny Gainwell 25+ rush+receive on **23** (miss 2) |
| IMG_3435 | $8 | 7 of 9 | Gainwell 25+ rushing on **0** (miss 25); Waller 15+ receiving on **14** (miss 1) |
| IMG_3436 | $50 | 5 of 8 | Tetairoa McMillan 80+ receiving on **77** (miss 3); Waller 25+ receiving on **14** (miss 11); Gainwell 25+ rush+receive on **23** (miss 2) |

**Total:** $108 staked, $0 returned on these three tickets. FanDuel screens label Gainwell `INJURY IN REVIEW` but also show red X and $0 returned. This **does not establish whether an injury-protection void or later adjustment might occur**. Preserve the screenshot and eventual final account settlement if it changes; don't override the visible $0 yet.

**Nonindependent misses:** Waller and Gainwell were repeated across three slips, not six independent player misses. Hedging or using a lower leg count would have reduced exposure to these common bottlenecks, but neither changes the observed results. McMillan's 80+ miss was also only 3 yards despite his 70+ hitting. The 2+ Waller reception bet also lost because he caught just one ball on three targets. Treat this as a role-and-opportunity allocation problem and a correlated-ticket risk, not simply bad luck.

**Audit action:** Add a duplication/correlation gate to candidate ticket construction that flags the same player-market bottleneck across multiple active parlays, especially when predicted usage is highly uncertain. Require a conservative role opportunity bound for Waller/Gainwell before promoting an alt-yard threshold. Do not infer an injury-caused reduction from the on-screen label without an official injury timeline.
