# FanDuel NFL parlays, Sun Dec 6, 2026: loss diagnosis (read-only, shadow)

Source: "Rico FD app screenshots, received 1:39 PM ET Dec 11" (transcribed by Ghost6). Stats pulled Dec 11, 1:54 PM ET from nflverse (nflreadpy 0.1.5: player stats, snap counts, injury reports, play-by-play), ESPN game summaries (play wall-clock times) and news (The Athletic, Reuters, CBS/RotoWire, Dolphins Wire, Mile High Report, Acme Packing Company). Ledger and repo untouched. Input data: `/workspace/nfl-sim/bets/fd_settled_20261206.json`.

Note: nflverse labels Dec 6 as **Week 13** (the brief said Week 14). Clock times are ET and approximate (ESPN wall-clock matched about 66% of plays directly, the rest interpolated).

## 1. Totals (arithmetic verified)

| | |
|---|---|
| Slips / legs | 7 slips, 83 legs transcribed |
| Stakes (before fee) | $91.50 |
| Bet Protect+ fee (3%) | $2.75 (charged $94.25 = $25.75 + 15.45 + 11.85 + 10.30 x 4) |
| Returned | $10.73 (S3 cash-out) |
| Net | **-$83.52** (-88.6% of cash charged) |
| Legs | **61 W / 16 L / 6 V**. Non-void leg hit rate 79.2% |

Slip results: S1 3 L, S2 3 L + 1 V, S3 1 L + 1 V (cashed out), S4 3 L, S5 4 L + 3 V, S6 1 L, S7 1 L + 1 V.

**Data gaps:** S5's header says 25 legs but only 24 were listed (3+3+3+2+3+2+3+2+3), so one leg is missing. S2 Fields 20+ / Nabers 25+ and S5 Sutton 10+ were treated as receiving yards. S5 Nabers alt threshold is unknown (he finished with 27 yds, so any alt of 28+ loses). The FD market line behind each alt is not in the transcription, so "over-reach vs the market line" is not scored. Over-reach uses his last-5-games median (L5).

## 2. Mistake vs bad luck (16 losing legs)

Definitions (set before counting): **mistake** = the information or rule was available at placement (first-TD / 1H-TD / 2+TD market, a known injury designation or a visible in-game injury, a threshold well above recent form). **Game flow** = a normal-role player was taken out by score or scheme (partly anticipatable). **Variance** = normal role and volume, bad outcome.

| Bucket | Legs | % of 16 |
|---|---|---|
| Mistake | 9: high_variance_market 4, injured_pregame_known 2 (both Nabers), over_reach 2 (Likely, Waddle S7), visible in-game injury at bet 1 (Godwin) | **56%** |
| Game flow | 5: game_script 3 (Bijan, Hampton S4, Waddle S6), schemed_out/isolated 2 (Olave, Sutton) | 31% |
| Pure variance | 2 (Hampton S2, Rodriguez Jr.) | 12.5% |

So **56% mistake, 44% game variance / bad luck**. Labels are my judgment: Waddle S6 also carries an over-reach tag (6+ rec happened in 1 of his 12 games), so the mistake share could reach 63%.

**Voids (6, not losses):** 4 in-game injuries not knowable at placement (Gibbs x3, Daniels), 1 Questionable tag public at placement (Higgins), 1 injury already visible when the live bet was placed (Gordon).

**By slip:** 6 of 7 slips (86%) had at least one mistake-class losing leg (S1, S2, S3, S4, S5, S7). 3 of 7 (S1, S3, S7) lost **only** on mistake-class legs. 1 of 7 (S6) lost only on a game-flow leg. S2, S4, S5 were mixed. Cutting only the mistake legs and Waddle 6+ would have left S1, S3, S6 and S7 with every other leg won or void (4 of 7 slips cash, at lower odds that I did not price).

## 3. Your specific questions

- **Gibbs: not known at any placement time.** He is not on the Week 13 injury report. He hurt his right ankle in Q4 (last carry Q4 12:05, ~3:31 PM ET) and was carted off, then cleared but held out with DET up. All four bets were placed earlier: 5:45 AM (S5), 9:05 AM (S1), 12:50 PM (S2), 2:41 PM (S3). He had 34 rush yds on 17 carries at exit, so the 90+ and 70+ rush legs were already off track. LT Penei Sewell left in Q1. **Anomaly:** pbp shows Gibbs scored a 3-yd TD at Q3 1:35 (~3:18 PM), after the 2:41 PM S3 bet, yet S3's Gibbs ATTD shows void. A scored ATTD should have won, so please check that bet detail or the transcription.
- **Daniels (S5):** not known. Hurt on WAS's first drive (~1:08 PM), returned briefly, ruled out at halftime. Only an elbow with full practice was on the report. 9 snaps.
- **Higgins (S5):** the Questionable (hamstring) tag and a missed Week 12 were public at the 5:45 AM bet. The inactive call came ~11:30 AM. Void.
- **Ollie Gordon II (S7):** healthy pregame (off the report Dec 4). He was hurt on the last play of Q1 (~4:33 PM, helped to the blue tent), returned, then had no touch after Q2 8:12 (~5:03 PM). The 5:12 PM bet was placed after the visible injury and after his last touch.
- **Nabers:** played through a heel injury (no practice Wed-Fri, Questionable), 42 snaps (67% vs 77% prior-5 avg), 2 of 6 targets for 27 yds, and did not leave. A 38-yd catch was overturned on an SF challenge. I found no source for shadow coverage, so I can't confirm it. Labelled injured_pregame_known plus near miss (27 vs 30).
- **Waddle (S6 and S7):** a 6-catch line is rare for him (6+ in 1 of 12 games this season, L5 max 5, median 3), and DEN's blowout cut passing. S6 was placed at halftime with 5 catches and he got 0 in the 2H (1 involvement; DEN led 20-3 at half, won 41-10). S7 had 4 at the bet and finished with 5. Both slips lost only on him.
- **Hampton:** role normal (16 carries, 54% snaps, no targets), poor efficiency (3.1 ypc) while LAC trailed 3-13 at half. S2's leg is variance. S4's live 60+ at halftime was game script. **Godwin:** hurt Q2 (~1:31 PM), snap share fell to 52% vs 84%, and he had 0 2H catches. The injury was visible before the 2:32 PM live bet.
- **Olave:** schemed out. GB sent 5+ rushers on 63% of dropbacks (35% norm), Nixon covered 4 of 7 targets, 1 catch for 9 yds on 82% snaps. **Sutton:** 0 targets on 52% snaps in a 41-10 blowout (Payton: "four-minute, we're not throwing"). **Likely:** 11 targets, 7 rec, 57 yds (missed 60 by 3). **Rodriguez Jr.:** RB2, 7 carries / 17 yds, normal 27% role, no exit.
- **Bijan 80+ rush:** 15 carries for 18 yds (1.2 ypc). Penix left after 2 attempts, so Dalton threw 40 and ATL threw on 68% of plays. The threshold was 5% over his L5 median (76), cleared in 2 of 5. He made it up in the air (11 tgts, 74 rec yds).

## 4. Leg-by-leg (all 16 L and 6 V)

| Leg | Slip | Res | Leg | Actual | Class | Reason |
|---|---|---|---|---|---|---|
| S1-01 | S1 | L | Bijan Robinson / Jahmyr Gibbs first td scorer either | see reason | high_variance_market | First-TD-scorer (Bijan or Gibbs): first TD of the game was WR Isaac TeSlaa (38-yd pass, Q1 9:20); Gibbs' only TD came Q3 1:35, Bijan scored 0. Single-play lottery leg. |
| S1-02 | S1 | L | Jahmyr Gibbs anytime 1h td | see reason | high_variance_market | Gibbs anytime 1st-half TD: DET scored 7 in the 1H (TeSlaa); Gibbs had 14 1H touches and no TD, his TD was Q3 1:35 (2H). |
| S1-06 | S1 | L | Malik Nabers 30+ rec yds | 27 | injured_pregame_known | Nabers 30+ rec: 2 rec / 27 yds on 6 tgts; he practiced 0 days (heel, DNP Wed-Fri, Questionable), snap share 67% vs 77% prior-5 avg; a 38-yd catch was erased by an SF challenge in Q3. Missed by 3 yds. Status was public before the 9:05 AM bet; 'active' news came 11:39 AM. |
| S2-01 | S2 | L | Jahmyr Gibbs anytime 1h td | see reason | high_variance_market | Gibbs anytime 1st-half TD (same leg as S1-02): TD was Q3 1:35, 2H. |
| S2-02 | S2 | V | Jahmyr Gibbs 90+ rush yds | 34 | in_game_injury_or_exit | Gibbs 90+ rush: right ankle injury in Q4 (~3:31 PM ET, last carry Q4 12:05, carted to locker room, later cleared but held out with DET leading); he had 34 rush yds on 17 carries at exit. Injury was ~2h40m AFTER the 12:50 PM bet; not on the Wk13 injury report. |
| S2-03 | S2 | L | Bijan Robinson 80+ rush yds | 18 | game_script | Bijan 80+ rush: 15 car / 18 yds (1.2 ypc) but 11 tgts, 6 rec, 74 yds. ATL QB Penix left after 2 attempts, Dalton threw 40; ATL pass rate 68% (season-week range 39-70%) and trailed from Q1. Threshold 80 was above his L5 median 76 (cleared in 2 of 5). |
| S2-06 | S2 | L | Omarion Hampton 70+ rush rec yds | 49 | variance | Hampton 70+ rush+rec: 16 car / 49 yds (3.1 ypc), 0 targets. Role normal (54% snaps vs 51% prior-5 avg, 16 car vs L5 median 14; L5 rush+rec median 93, cleared 70 in 3 of 5) - efficiency miss while LAC trailed 3-13 at half and lost 12-20. |
| S3-01 | S3 | L | Bucky Irving td 2plus 2+ | see reason | high_variance_market | Irving 2+ TD: scored 1 TD (16-yd rec TD, 2:14 PM ET) on 30 carries / 85 yds + 3 rec. Bet was placed live at 2:41 PM needing one more TD; slip was cashed out for $10.73. |
| S3-06 | S3 | V | Jahmyr Gibbs attd | see reason | in_game_injury_or_exit | Gibbs ATTD shown VOID ('injury covered'): BUT pbp shows Gibbs scored a 3-yd TD at Q3 1:35 (3:18 PM ET), ~37 min AFTER this 2:41 PM live bet and BEFORE his Q4 ankle exit (~3:31 PM). A winning ATTD should not void - transcription or FD settlement anomaly; verify the S3 bet detail. |
| S4-03 | S4 | L | Omarion Hampton 60+ rush yds | 49 | game_script | Hampton 60+ rush (live at halftime): had 38 at the bet, needed 22 more; LAC trailed 3-13 at half and 12-20 final; he got 11 more yds on 7 2H touches (final 16 car / 49 yds, 3.1 ypc). |
| S4-05 | S4 | L | Chris Godwin 40+ rec yds | 34 | in_game_injury_or_exit | Godwin 40+ rec (live at halftime): hurt Q2 14:57 (1:31 PM ET), returned Q2 4:33; snap share fell to 52% vs 84% prior-5 avg and he had 1 2H involvement (0 2H catches); final 4 rec / 34 yds. Injury was visible before the 2:32 PM bet (stat at bet 34 of 40). |
| S4-09 | S4 | L | Isaiah Likely 60+ rec yds | 57 | over_reach | Likely 60+ rec (live at halftime): had 42 at bet, finished 7 rec / 57 yds on 11 tgts (79% snaps). Missed by 3 yds. Threshold 60 vs L5 median 35 (cleared only once in L5: 127 in Wk10). |
| S5-03 | S5 | L | Chris Rodriguez Jr. 25+ rush yds | 17 | variance | Rodriguez Jr. 25+ rush: JAX RB2 behind Abdullah (12 car/51); Rodriguez 7 car / 17 yds (2.4 ypc), 27% snaps (33% prior-5 avg), 1 2H touch as JAX fell behind (9-27 final). L5 rush median 28, cleared 25 in 3 of 5. Normal committee role, bad efficiency; no exit found. |
| S5-05 | S5 | V | Jahmyr Gibbs 70+ rush yds | 34 | in_game_injury_or_exit | Gibbs 70+ rush: same Q4 ankle exit (~3:31 PM ET); 34 yds at exit. Placed 5:45 AM, not on injury report, injury ~9h45m after the bet. |
| S5-07 | S5 | V | Jayden Daniels 20+ rush yds | 4 | in_game_injury_or_exit | Daniels 20+ rush: ankle injury on WAS's 1st drive (~1:08 PM ET), hobbled off, returned mid-Q1, left again; ruled out at halftime. 9 snaps (17%), 1 carry / 4 yds, 0 pass yds. Only an elbow (full practice) on the report, so not knowable at 5:45 AM. |
| S5-10 | S5 | L | Chris Olave 4+ receptions | 1 | schemed_out/isolated | Olave 4+ rec: 82% snaps, 7 tgts but 1 rec / 9 yds. GB sent 5+ rushers on 19 of 30 dropbacks (63% vs 35% Wk1-12), Keisean Nixon covered 4 of 7 targets, NO ran 41 times vs 28 passes. Normal role, taken away by scheme. |
| S5-14 | S5 | V | Tee Higgins 30+ rec yds | 0 | injured_pregame_known | Higgins 30+ rec: inactive (hamstring) - Questionable on the Wk13 report and missed Wk12 too; the 'inactive' call came ~11:30 AM, but the Questionable tag was public at the 5:45 AM bet. Void, no loss. |
| S5-16 | S5 | L | Malik Nabers alt rec yds (thr unknown) | 27 | injured_pregame_known | Nabers alt rec yds (threshold cut off in screenshot): finished 27 yds; same heel/DNP-all-week, Questionable status as S1-06; any alt >=28 loses. |
| S5-18 | S5 | L | Courtland Sutton 10+ rec yds | 0 | schemed_out/isolated | Sutton 10+ rec: 0 targets on 39 snaps (52% vs 75% prior-5 avg; last 2 games 0 and 4 yds). DEN won 41-10, ran 37 times vs 30 passes; Payton: 'we're in four-minute... we're not throwing' and said it was not intentional. 0 targets in both halves. |
| S6-01 | S6 | L | Jaylen Waddle 6+ receptions | 5 | game_script | Waddle 6+ rec (live at halftime): had 5 at the bet, got 0 in the 2H (1 2H involvement, 43% snaps vs 48% prior-5 avg) as DEN led 20-3 at half and won 41-10 (DEN pass rate 45%). Season: 6+ rec in only 1 of 12 games (8 in Wk2). |
| S7-04 | S7 | L | Jaylen Waddle 6+ receptions | 5 | over_reach | Waddle 6+ rec (live, 4 at bet, 2 needed): finished 5 (one short). 6+ happened in 1 of 12 games this season (L5 max 5, median 3); DEN blowout (41-10) cut 2H passing. |
| S7-05 | S7 | V | Ollie Gordon II 60+ rush yds | 32 | in_game_injury_or_exit | Gordon 60+ rush: hurt (ankle) on last play of Q1 (~4:33 PM ET, 'helped to the sideline, blue tent'), returned Q2, last touch Q2 8:12 (~5:03 PM); 32 yds, 17 snaps (34% vs 76% prior-5 avg). Live bet at 5:12 PM was placed after the visible injury and after his last touch. |

Passing-yards legs (rule_violation, all won): Ward 250+ (285), Mayfield 125+ (234), DeVito 250+ (265), Cousins 300+ (382). S6 and S7, the two near-hit slips, each contained one.

## 5. Slip-level lessons (every number from the data)

1. **Leg count:** 8 to 24 legs per slip (S3 8, S1/S2/S4/S7 10, S6 11, S5 24 listed). Slips lost 1 to 4 legs each. 3 of 7 died on exactly one leg (S3, S6, S7; none died on exactly two). At the observed 79.2% leg rate, a clean slip is 3 legs 49.7%, 8 legs 15.5%, 10 legs 9.7%, 24 legs 0.4% (independence assumed). The displayed odds imply 4.3% (S1) down to 0.84% (S5 at +11738).
2. **Same leg in several slips:** Waddle 6+ in S6 and S7 killed both near-hit slips (all other legs won or void). Returns would have been $282.70 (S6, +2727 on $10) and about $286.10 (S7; its Gordon void lowers this a little). Gibbs was in 4 slips (6 legs: 2 L, 3 V, 1 first-TD miss) and none cashed. Nabers was in 3 (2 L, 1 W). Hampton in 2 (2 L). 20 players appear in 2+ slips.
3. **First-TD / 1H-TD / 2+TD legs:** 0 for 4 (S1 x2, S2, S3). The first TD of DET-ATL was a WR (TeSlaa) and Gibbs' TD came in the 3rd quarter. Plain anytime-TD legs went 6 for 6 (Irving x2, McCaffrey, Etienne/Golden, Pollard/CM x2).
4. **Injury gate:** Nabers (0 practices, Questionable) cost two losing legs and Higgins a void. S1 and S5 were placed at 9:05 and 5:45 AM, before inactives (~11:30 AM). Gibbs and Daniels could not have been caught. Gordon and Godwin could have, on the live slips.
5. **Live bets:** 4 slips were placed at or after halftime of the early games (S3 2:41 PM, S4 2:32 PM) or the late games (S7 5:12, S6 5:40). Live legs won 31 of 37 (83.8%) against 30 of 40 (75.0%) on pregame slips, yet 0 of 4 live slips paid (S3 cashed out for $10.73). The 35 live stat legs were on average 73% complete at the bet, and 19 were 75%+ done (17 won). 5 live legs failed after being 63-85% done, 3 of them in games with a 10+ point halftime margin (Hampton LAC -10, Godwin TB +10, Waddle S6 DEN +17). Blowouts and injuries kill the second half.
6. **Heavy juice:** 8 SGP groups priced -310 to -650 (S1 -340, S2 -330, S3 -650/-470/-310, S4 -330/-490, S5 -590) all won (8 of 8). But S3's three juiced groups multiplied the payout by only 1.85x while carrying a 46% implied chance that at least one failed. S4's two multiplied it 1.57x (36% fail). Juicy legs add risk for little price.
7. **Alt cushion** (pregame stat legs, n small): legs that had cleared the line in 4 or 5 of the last 5 games hit 18 of 20 (90%); legs cleared in 3 or fewer hit 6 of 10 (60%). Across all 65 stat legs, those at or below his L5 median hit 34 of 40 (85%), those 60%+ above it 11 of 15 (73%).
8. **Bet Protect+:** the 3% fee ($2.75) voided 6 legs, but no slip was saved by it. Every slip still had another losing leg.

## 6. Rules that would have saved slips

1. Max 4 legs per slip (3-leg SGP, or singles / 2-leg pairs). Every slip here had 8 to 24.
2. One fragile player per day, across all slips. Waddle 6+ twice cost two near-hit slips.
3. No first-TD, 1H-TD or 2+TD legs (0 for 4 here).
4. Injury gate: no legs on players who are Questionable and did not practice (Nabers, Higgins) unless confirmed active. For live bets, check the player is on the field and was not hurt earlier in the game (Gordon, Godwin).
5. Alt-cushion: threshold at or below his L5 median and cleared in 4 of 5. For count markets, check the season frequency of the number (Waddle 6+ rec: 1 of 12).
6. No live legs from a game with a 10+ point margin unless the leg is about the trailing team's passing, and no live legs more than 75% complete that depend on second-half volume.
7. Skip legs priced -300 or shorter: they added up to 1.85x for 46% fail risk.
8. Passing-yards legs stay banned (4 slipped in, all won).

## 7. Open items

- Confirm S5's missing 25th leg and the S3 Gibbs ATTD void (screenshot or FD bet detail).
- Provide the FD market line behind each alt so over-reach can be scored against the market, not only his L5.
- Next: load the JSON into the slip auditor (another worker). It is read-only input, so the ledger was not edited.

## Files

- `/workspace/nfl-sim/bets/fd_settled_20261206.json`: slips, legs, actuals, diagnosis
- `/workspace/nfl-sim/bets/fd_20261206_leg_diagnosis.csv`: 22 L/V legs
- `/workspace/nfl-sim/bets/fd_20261206_loss_diagnosis.md`: this file
- `/workspace/nfl-sim/bets/fd_20261206_data/`: raw facts and scripts. Run `build_json.py` first, then `facts.py`, `legs.py`, `enrich.py`, `diag.py`; `build_json.py` overwrites the JSON.
