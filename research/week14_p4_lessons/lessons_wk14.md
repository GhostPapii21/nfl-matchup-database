# Week 14 - Phase 4: learning from every game (RESEARCH ONLY)

Not validated. Not betting advice. projection_ready=false. Production weight of every finding below = 0.0. No game is marked learning-complete. Nothing here was written to Ghost6 permanent memory or the shared ledger.

Sources: Phase 2 native grades (PR #321, grading/results/2026_14_*.jsonl, research/week14_p2_native_grading/), blueprint grades, nflverse play-by-play (sha256 4db75237...), Wk1-13 team rates computed from the same pbp, Phase 3 film observations (research/week14_p3_film/).

Evidence tags: graded_fact = from Phase 2 grading; pbp_verified_fact = computed from nflverse pbp; hypothesis = an interpretation, not validated; research_question = what to test next.

Week 14 flagged-prop record across 15 games (Phase 2 grades): 884-746. Team-total misses of 15+ points: BUF_GB, NO_CAR, LAC_LV, TB_BAL, MIN_NE, IND_PHI (over/under errors in both directions).

## 2026_14_ATL_CLE - final {'ATL': 13, 'CLE': 27} - flagged props 75-28 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: CLE ML and Over 37.5 (40) won in one engine; flagged props went 75-28 (rec yds 37-16, rush yds 8-0, receptions 30-12).
2. **Why the prediction succeeded** [hypothesis]: Volume-based receiver/RB lines held: CLE run game produced 3 explosive runs (33 L end, 18, 16) and ATL pass volume came late while trailing.
3. **What Ghost6 incorrectly predicted** [graded_fact]: ATL -3 / ATL ML lost; ATL projected 21-22 pts, scored 13; CLE projected 17-21, scored 27. Overprojected J.Dotson (50.1 to 7), D.Boston, J.Jeudy.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: ATL passing offense was weak coming in (Wk1-13 pass EPA/play -0.179) and the packet still had ATL at about 22 pts. All 3 ATL explosive passes came in Q4 (London 27, 24; Herbert 23).
5. **Offensive strengths underestimated** [pbp_verified_fact]: S.Sanders passing (135.6 to 235) and the CLE run game; CLE 1H points 10.3 to 17.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: ATL run D gave up 3 explosive runs; ATL D had allowed 3.58 explosive runs/g before the game (not low).
7. **Pregame indicators that could have identified the outcome** [hypothesis]: ATL pre-game pass EPA (-0.179) and CLE pass D EPA allowed (-0.036) both pointed to low ATL scoring. Also check who started at QB for ATL (A.Dalton threw ATL's passes).
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: a weak passing offense facing an average or better pass D keeps scoring low. Repeatable in direction, unproven in size.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: CLE took 3.92 sacks/g in Wk1-13 but only 1 here. CLE offense EPA before the game was -0.034 and was +0.159 in this game.
10. **What to investigate in future comparable matchups** [research_question]: Check QB identity and status at packet time. Weight team pass EPA from earlier weeks against the opposing pass D. Check whether a WR's projection comes from trailing-script volume.

## 2026_14_BUF_GB - final {'BUF': 40, 'GB': 37} - flagged props 67-79 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: BUF +2.5 and BUF ML won (40-37); rec-yds props 43-28.
2. **Why the prediction succeeded** [hypothesis]: BUF had the more efficient offense in Wk1-13 (EPA 0.104 vs GB 0.007).
3. **What Ghost6 incorrectly predicted** [graded_fact]: Under 51.5 lost by 25 (total 77, projected 47-51); receptions props 15-38; rush props 9-13. Overprojected C.Watson (81.6 to 48).
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: Neither team took a sack (BUF averaged 1.92 taken/g, GB 2.33). Both QBs played from clean pockets: BUF pass EPA 0.529, GB 0.351. GB hit 3 explosive passes to M.Golden (38 middle, 30 right, 20 left).
5. **Offensive strengths underestimated** [pbp_verified_fact]: M.Golden as GB's explosive target; J.Jacobs rushing (35.1 to 76); D.Moore (52.9 to 98); J.Allen passing (211 to 256).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: GB pass D had allowed only 2.33 explosive passes/g and was beaten repeatedly. The BUF run D gave up 3 explosive runs (GB rush EPA 0.207 vs -0.152 before the game).
7. **Pregame indicators that could have identified the outcome** [hypothesis]: No pregame indicator from team rates; the pass-rush vs pass-pro matchup is the candidate to check (0 sacks both ways).
8. **Is the mechanism repeatable** [hypothesis]: Not demonstrated: a shootout at this size is high variance.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: both defenses ranked above average in Wk1-13 EPA allowed (BUF -0.021, GB -0.030), which argued for the Under.
10. **What to investigate in future comparable matchups** [research_question]: Model total variance when both pass rushes are neutralized. Check per-receiver explosive roles (Golden) instead of season target share alone.

## 2026_14_CHI_MIA - final {'CHI': 29, 'MIA': 23} - flagged props 40-34 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: Margin projection -5.5 vs actual -6. CHI ML, MIA spread and Over 39.5 won; rec-yds props 21-15.
2. **Why the prediction succeeded** [hypothesis]: Team-strength gap and MIA's weak pass D (0.172 EPA allowed in Wk1-13) were priced correctly at the game level.
3. **What Ghost6 incorrectly predicted** [graded_fact]: K.McCord (MIA) passing 178.7 to 315; K.Coleman 13.8 to 70; C.Williams 264 to 222; C.Douglas 60 to 34; rush props 2-6.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: The backup QB's volume was underprojected and MIA's trailing script drove pass attempts. CHI passing efficiency (0.019 EPA) came in below what MIA's pass D suggested.
5. **Offensive strengths underestimated** [pbp_verified_fact]: MIA trailing-script pass volume (McCord) and a secondary WR (Coleman).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: CHI pass D gave up 315 yds to a backup QB; CHI D pass EPA allowed in Wk1-13 was -0.091 (strong), so this contradicts the prior.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: MIA was a road-to-home underdog with a weak run game (MIA run EPA -0.032 before the game), which points to a pass-heavy script.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: an underdog with a backup QB gets volume from a trailing script. Plausible, unproven.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: CHI pass D was strong in Wk1-13.
10. **What to investigate in future comparable matchups** [research_question]: Project the backup QB's attempts from the script (spread + total), not his yards per attempt. Watch secondary-WR target spikes when the QB changes.

## 2026_14_DEN_NYJ - final {'DEN': 24, 'NYJ': 22} - flagged props 69-45 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: Team points close (NYJ 19.1 to 22, DEN 25.5 to 24); DEN ML won; rec-yds props 35-26, receptions 24-6.
2. **Why the prediction succeeded** [hypothesis]: Team-level strength estimates were sound.
3. **What Ghost6 incorrectly predicted** [graded_fact]: DEN spread lost (as graded) and Under 43.5 lost (46). B.Nix passing 190 to 314; A.Mitchell 47.4 to 1; G.Smith 213 to 171; J.Coleman combined 97 to 39.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: DEN won through the air (5 explosive passes: Engram 27, Bryant 33, Franklin 37, among others) while its run game failed (rush EPA -0.164, 3.21 ypc).
5. **Offensive strengths underestimated** [pbp_verified_fact]: Nix's vertical passing; DEN TE/WR explosive targets.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: NYJ pass D had allowed 0.075 EPA in Wk1-13 (below average), a hint for Nix that was not reflected in his projection.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: NYJ pass D EPA allowed and DEN's average run game in Wk1-13 pointed to a pass-led DEN offense.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: projected rush share was too high for an offense facing a run-stopping, pass-vulnerable D.
9. **Contradictory historical evidence** [pbp_verified_fact]: DEN offense pass EPA in Wk1-13 was only 0.01, which argued against a 314-yd game.
10. **What to investigate in future comparable matchups** [research_question]: Split the opponent D's pass vs run EPA allowed when splitting offensive play-type shares. Flag RBs (Coleman) facing a strong run D.

## 2026_14_HOU_WAS - final {'HOU': 19, 'WAS': 22} - flagged props 65-48 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: Under 45.5 won (41); receptions props 36-0; HOU team total close-ish.
2. **Why the prediction succeeded** [hypothesis]: Low-event game script (WAS pass EPA -0.262) kept reception counts down.
3. **What Ghost6 incorrectly predicted** [graded_fact]: HOU -3 / ML lost (19-22); J.Croskey-Merritt rush 43.7 to 130; J.Daniels passing 203 to 79; T.Burks 48.3 to 0; rec-yds props 19-34.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: WAS ran: 7 explosive runs, rush EPA 0.343, 7.26 ypc, including a 56-yard middle run, against a HOU run D that had allowed only 3.83 ypc and 1.92 explosive runs/g.
5. **Offensive strengths underestimated** [pbp_verified_fact]: WAS run game (Croskey-Merritt); N.Collins (55.8 to 83) for HOU.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: HOU run D failed against its strong prior.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: None of the prior rates pointed to this; Daniels' low passing total may reflect a game plan or health status, so check injury reports.
8. **Is the mechanism repeatable** [hypothesis]: Not demonstrated; contradicts the prior.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: HOU run D was strong in Wk1-13.
10. **What to investigate in future comparable matchups** [research_question]: Check QB health and limits (Daniels 79 yds). Check RB depth-chart changes (Croskey-Merritt lead role).

## 2026_14_IND_PHI - final {'IND': 27, 'PHI': 0} - flagged props 41-44 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: IND -3 won (27-0); rush/rec mix props 41-44 overall.
2. **Why the prediction succeeded** [hypothesis]: IND D vs a backup-led PHI offense.
3. **What Ghost6 incorrectly predicted** [graded_fact]: PHI ML lost; Over 42.5 lost (27); PHI projected 23.6, scored 0. T.McKee passing 205 to 47; D.Smith 95.3 to 0; A.Richardson passing 94.7 to 210.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: PHI QB carousel (McKee; J.Milton sacked repeatedly in the film-matched clips): PHI pass EPA -0.439, 4 sacks, 2 TOs. IND QB Richardson's projection assumed limited volume.
5. **Offensive strengths underestimated** [pbp_verified_fact]: IND passing (Richardson 210, L.Treadwell 16.6 to 56).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: PHI offensive line vs IND rush (4 sacks); PHI pass offense EPA was already -0.099 in Wk1-13.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: PHI QB status and its weak pass EPA in Wk1-13 should have collapsed the PHI projection.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: a backup QB plus weak pass protection leads to a scoring collapse. Plausible.
9. **Contradictory historical evidence** [pbp_verified_fact]: IND offense pass EPA in Wk1-13 was -0.192, which argued against IND's passing success.
10. **What to investigate in future comparable matchups** [research_question]: Run a hard QB-identity gate at packet time and re-run projections when the QB changes. Check for WR1 inactive or role loss (D.Smith 0).

## 2026_14_KC_CIN - final {'CIN': 30, 'KC': 20} - flagged props 51-66 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: CIN +2.5 won; receptions props 26-15.
2. **Why the prediction succeeded** [hypothesis]: CIN had better offensive efficiency than its record suggested.
3. **What Ghost6 incorrectly predicted** [graded_fact]: KC ML lost; Under 48.5 lost (50); KC projected 24.2, scored 20; CIN projected 21.6, scored 30. J.Burrow 265 to 217; rush props 8-14; rec-yds props 17-37.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: KC turned it over 3 times (0.67/g in Wk1-13). C.Brown rushed for 80 (proj 33); T.Kelce 100 (proj 51.6).
5. **Offensive strengths underestimated** [pbp_verified_fact]: CIN run game (C.Brown) and KC TE usage (Kelce).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: CIN D had allowed 5.09 ypc in Wk1-13 yet held KC to 3.54; KC D had allowed 3.9 ypc but CIN ran well.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: Turnovers are mostly noise. The CIN RB-role shift (C.Brown) was the actionable signal.
8. **Is the mechanism repeatable** [hypothesis]: Turnover-driven: not repeatable.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: priors on KC turnovers and run matchups both point the other way.
10. **What to investigate in future comparable matchups** [research_question]: Track in-season changes in RB snap share. Treat TE volume spikes (Kelce) as WR-injury-dependent and verify inactive lists.

## 2026_14_LAC_LV - final {'LAC': 41, 'LV': 18} - flagged props 62-48 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: LAC -3 and LAC ML won (41-18); rec-yds props 41-17.
2. **Why the prediction succeeded** [hypothesis]: LV pass D was poor in Wk1-13 (0.147 EPA allowed); LAC receivers hit.
3. **What Ghost6 incorrectly predicted** [graded_fact]: Under 43.5 lost (59); LAC projected 23, scored 41. Q.Johnston 28.8 to 136; J.Herbert 183.6 to 272; B.Bowers 86.8 to 55; O.Hampton 73.4 to 52; rush props 3-13.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: Q.Johnston's role was badly underprojected (70-yd TD and a 36-yd catch). LAC's pass rush got 7 sacks on LV after averaging 1.5/g.
5. **Offensive strengths underestimated** [pbp_verified_fact]: LAC deep passing to Johnston; LAC pass rush.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: LV pass protection (7 sacks) and LV deep coverage.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: LV pass D EPA allowed (0.147) and LV run D ypc allowed (5.06) both pointed to LAC efficiency, but the LAC offense's own pass EPA in Wk1-13 was -0.18.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: a weak pass D allows explosive plays to the field-stretching WR. Needs a multi-week test.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: LAC offense pass EPA in Wk1-13 was -0.18 and LAC D averaged 1.5 sacks/g.
10. **What to investigate in future comparable matchups** [research_question]: Model WR projections from deep-target role vs opponent explosive passes allowed. Treat sack rate as a matchup (OL vs rush), not a team constant.

## 2026_14_LA_SF - final {'LA': 12, 'SF': 27} - flagged props 46-63 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: SF ML won; SF team points close (23.6 to 27); rush props 24-8.
2. **Why the prediction succeeded** [hypothesis]: SF run game and LA RB lines.
3. **What Ghost6 incorrectly predicted** [graded_fact]: LA -4.5 lost; Over 46.5 lost (39); LA projected 24.6, scored 12; B.Purdy 283 to 217; M.Evans 70.9 to 18; rec-yds props 10-38.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: LA took 4 sacks (1.58/g in Wk1-13) and 2 TOs; LA pass EPA -0.143. The film-matched sack clips show pressure in the backfield within 1.5s.
5. **Offensive strengths underestimated** [pbp_verified_fact]: SF pass rush; SF RB/explosive (Samuel 52 deep left; McCaffrey 30).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: The LA protection vs the SF front was not flagged.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: SF run D (0.83 explosive runs/g allowed in Wk1-13) suggested limiting LA. Even so, LA rushed for 6.89 ypc.
8. **Is the mechanism repeatable** [hypothesis]: Not demonstrated.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: LA offense was efficient in Wk1-13 (EPA 0.066 pass).
10. **What to investigate in future comparable matchups** [research_question]: Check pass-pro vs pass-rush matchups. Receiving props failed widely (10-38), so check pass-volume assumptions.

## 2026_14_MIN_NE - final {'MIN': 10, 'NE': 9} - flagged props 44-89 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: NE +4.5 won (lost 9-10); the 100k-sim spread probability beat the book (Brier 0.117 vs 0.240).
2. **Why the prediction succeeded** [hypothesis]: The sim's game-level spread view was well calibrated here.
3. **What Ghost6 incorrectly predicted** [graded_fact]: Over 39.5 lost (19 total, projected 42.8); NE ML lost; rush props 5-27; receptions 14-33. R.Stevenson rush 62.4 to 34; E.Raridon 38.2 to 0.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: 5 total turnovers (MIN 3, NE 2), both run games failed (rush EPA MIN -0.287, NE -0.212), and 5 sacks. The highlight reel shows 4 INT clips (e.g., play 1727 deep left INT, 4241 deep right INT).
5. **Offensive strengths underestimated** [pbp_verified_fact]: Neither offense outperformed; the defenses dominated.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: Both run games were stuffed (MIN 3.0 ypc, NE 2.5 ypc); the MIN D had averaged 3.67 sacks/g in Wk1-13.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: MIN D sack rate (3.67/g) and MIN offense pass EPA in Wk1-13 (-0.059) pointed to a lower total than 42.8.
8. **Is the mechanism repeatable** [hypothesis]: Turnover component not repeatable; the run-stuff component is plausible.
9. **Contradictory historical evidence** [pbp_verified_fact]: NE offense in Wk1-13 was average (EPA 0.053), which argued for more scoring.
10. **What to investigate in future comparable matchups** [research_question]: Short-week (TNF) scoring suppression is a candidate to test. Check RB rushing props against opponent run-D EPA and the QB-change context (T.DeVito played).

## 2026_14_NO_CAR - final {'CAR': 52, 'NO': 35} - flagged props 66-53 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: CAR ML won; rec-yds props 41-13.
2. **Why the prediction succeeded** [hypothesis]: Receiver lines on both sides went over in an 87-point game.
3. **What Ghost6 incorrectly predicted** [graded_fact]: NO -5.5 lost; Under 44.5 lost (87 total vs 43.9 projected); CAR projected 22.5, scored 52. C.Hubbard rush 98 to 174; C.Olave 69.8 to 146; T.Etienne 76 to 22; A.Estime 58 to 8; rush props 7-17.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: CAR offense EPA pass 0.432 / rush 0.293; CAR 6 explosive runs, NO 6 explosive passes. Extreme outlier game.
5. **Offensive strengths underestimated** [pbp_verified_fact]: CAR run game (Hubbard) and NO deep passing (Olave, J.Johnson x2 left).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: Both defenses; NO D had allowed 4.45 ypc and CAR D 4.99 ypc in Wk1-13, so the CAR run D weakness existed but NO's RBs still failed.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: CAR run D ypc allowed (4.99) and NO pass D explosive passes allowed (3.42/g) were moderate signals.
8. **Is the mechanism repeatable** [hypothesis]: An outlier; not repeatable at this size.
9. **Contradictory historical evidence** [pbp_verified_fact]: Yes: both offenses were below average in Wk1-13 (NO -0.024/-0.083, CAR 0.049/0.063).
10. **What to investigate in future comparable matchups** [research_question]: Use the tails of the totals distribution. Check the NO RB committee (Etienne/Estime both failed) for role or injury.

## 2026_14_NYG_SEA - final {'NYG': 10, 'SEA': 38} - flagged props 82-43 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: SEA ML and Over 39.5 won; SEA projected margin direction right; props 82-43 (rec yds 38-23, receptions 29-13, rush 15-7).
2. **Why the prediction succeeded** [hypothesis]: SEA D had been elite in Wk1-13 (pass EPA allowed -0.093, 1.83 explosive passes/g) and the packet leaned SEA.
3. **What Ghost6 incorrectly predicted** [graded_fact]: NYG spread lost (as graded); SEA projected 25.5, scored 38; J.Smith-Njigba 105 to 171; M.Fields 46.5 to 0; J.McCarthy 203 to 166.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: NYG took 6 sacks (2.83/g in Wk1-13). SEA pass EPA 0.734 included an 89-yd JSN TD (deep left, Q4).
5. **Offensive strengths underestimated** [pbp_verified_fact]: SEA passing ceiling (Darnold 234, JSN).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: NYG pass protection.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: SEA D strength was a correct indicator; NYG sack proneness (2.83/g) was a moderate signal.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: an elite pass D plus a sack-prone OL suppresses the opponent. Plausible.
9. **Contradictory historical evidence** [pbp_verified_fact]: None significant.
10. **What to investigate in future comparable matchups** [research_question]: Keep the matchup-adjusted QB pressure inputs; look at WR1 explosive ceilings (JSN) in the projection distribution.

## 2026_14_PIT_JAX - final {'JAX': 27, 'PIT': 9} - flagged props 64-52 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: JAX ML won; JAX points close (24.3 to 27); receptions props 30-10.
2. **Why the prediction succeeded** [hypothesis]: JAX D (Wk1-13 EPA allowed -0.086) vs a PIT offense led by backup QB M.Rudolph.
3. **What Ghost6 incorrectly predicted** [graded_fact]: PIT -5.5 lost (as graded) and Over 37.5 lost (36); PIT projected 20.6, scored 9; T.Lawrence 270.6 to 175; B.Strange 36.7 to 0; D.Metcalf 39.5 to 91; Rudolph 163.8 to 231.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: PIT moved the ball only through isolated deep shots (Metcalf 54, Freiermuth 33, Wilson 20). Its run game failed (2.67 ypc, rush EPA -0.333) and it took 3 sacks (one with a fumble) and threw a Q4 INT, settling for three FGs. JAX won with runs (Dobbins 17, Tuten 17 + TD) and short-middle passes (Meyers 24, Cameron 24), not Lawrence volume.
5. **Offensive strengths underestimated** [pbp_verified_fact]: JAX run game and short-middle passing; Metcalf's deep role on a backup-QB offense.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: PIT run D: JAX broke 3 explosive runs vs a PIT D that had allowed 1.83/g.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: PIT QB change (Rudolph) and JAX run D ypc allowed in Wk1-13 (3.98).
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: a backup QB concentrates the offense in deep shots to the WR1, raising WR1 yards while team scoring falls. Needs testing.
9. **Contradictory historical evidence** [pbp_verified_fact]: PIT D was solid in Wk1-13 (EPA -0.041), which argued for a lower JAX total than 27.
10. **What to investigate in future comparable matchups** [research_question]: Separate a WR1's deep-shot share from QB quality. Check JAX run usage when it is favored.

## 2026_14_TB_BAL - final {'BAL': 32, 'TB': 33} - flagged props 62-31 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: TB spread, TB ML and Over 43.5 all won; props 62-31 (receptions 29-1).
2. **Why the prediction succeeded** [hypothesis]: Lines priced on volume held in a high-scoring game.
3. **What Ghost6 incorrectly predicted** [graded_fact]: Team totals: projected 23.6/23.3, actual 33/32. B.Irving rush 106.7 to 48; D.Henry 60 to 26; B.Mayfield passing 201 to 306; T.Hurst 29 to 75.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: Both teams won through the air; both lead RBs were held in check. BAL committed 3 TOs; TB took 6 sacks and still scored 33.
5. **Offensive strengths underestimated** [pbp_verified_fact]: TB passing (Mayfield 306, Hurst 75); BAL explosive passes (Z.Flowers 33, 47; M.Hibner 39).
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: BAL pass D (0.063 EPA allowed in Wk1-13) and TB pass D vs Flowers.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: BAL pass D EPA allowed in Wk1-13 pointed to TB passing success.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis: a pass-vulnerable D shifts the opponent's play mix toward passing, lowering RB yards. Recurs across games this week (DEN, LAC, TB). Still a hypothesis.
9. **Contradictory historical evidence** [pbp_verified_fact]: TB offense pass EPA in Wk1-13 was -0.129.
10. **What to investigate in future comparable matchups** [research_question]: Make RB yards conditional on the opponent's run-D vs pass-D EPA split; this links to the DEN_NYJ and NO_CAR lessons.

## 2026_14_TEN_DET - final {'DET': 31, 'TEN': 24} - flagged props 50-23 (graded, research only)

1. **What Ghost6 correctly predicted** [graded_fact]: TEN +9.5 and DET ML won; team points close (DET 28.2 to 31, TEN 20.9 to 24); rec-yds props 31-8.
2. **Why the prediction succeeded** [hypothesis]: DET offense strength and the TEN pass D weakness (4.25 explosive passes allowed/g in Wk1-13, the worst in this set).
3. **What Ghost6 incorrectly predicted** [graded_fact]: Under 53.5 lost (55); J.Williams 66 to 132; G.Helm 22.9 to 63; rush props 1-8.
4. **Why the prediction failed** [pbp_verified_fact+hypothesis]: J.Williams' deep role (50-yd middle, 33 left) vs a TEN D allowing 4.25 explosive passes/g; the projection did not scale WR explosive potential.
5. **Offensive strengths underestimated** [pbp_verified_fact]: Jameson Williams' explosive ceiling; TEN TE Helm.
6. **Defensive weaknesses overlooked** [pbp_verified_fact+hypothesis]: The TEN deep pass D was already exposed in Wk1-13 and was exposed again.
7. **Pregame indicators that could have identified the outcome** [hypothesis]: TEN explosive passes allowed per game (4.25) directly indicated the Williams outcome.
8. **Is the mechanism repeatable** [hypothesis]: Hypothesis with the best support this week: a defense's explosive passes allowed vs a deep-role WR (seen in TEN_DET, LAC_LV, NYG_SEA). Still needs a holdout test before any weight.
9. **Contradictory historical evidence** [pbp_verified_fact]: None significant.
10. **What to investigate in future comparable matchups** [research_question]: Add an opponent explosive-passes-allowed x WR deep-share interaction as a research feature (weight 0 until validated).

