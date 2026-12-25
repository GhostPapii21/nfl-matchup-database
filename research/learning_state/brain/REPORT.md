# Daily model report

Built 2026-12-25T15:58:57+00:00 by `python -m engines.intelligence.brain run`. Champion: **first**. Research only: it recommends nothing for real money and places no bets.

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
| Rushing yards | 20.51 | 22.94 | 1,083 |
| Targets | 2.04 | 2.21 | 2,265 |

Breakouts (half again his usual and 60 yards or more) happen 13.6% of the time. Our top tenth broke out 29.8%; we said 28.2%.

## Is it profitable?

Goal: a return of 2% to 3%, then higher.

**Not proven yet.**

Rule: our chance beats the price by 2% or more, one book, last saved price before kickoff.

|  | Picks | We said | Hit | Price needs | Return (95% interval) |
|---|---|---|---|---|---|
| 2025 | 1,062 | 55.5% | 54.5% | 53.5% | 1.6% (-4.6% to 7.7%) |
| 2026 | 844 | 56.5% | 56.2% | 54.5% | 3.1% (-3.4% to 9.7%) |
| together | 1,906 | 55.9% | 55.2% | 54.0% | 2.2% (-2.4% to 6.8%) |

0.1% of these picks are overs. Frozen before kickoff and graded since: 0 picks in 0 games.

## What are we getting wrong?

- Why do we project rush + rec yards, RB too low? (leans 0.06 of a typical miss, 1,585 forecasts)
- Why do we project carries, RB too low? (leans 0.05 of a typical miss, 1,603 forecasts)

## Ideas tested

| Idea | Question | 2025 | 2026 | Verdict |
|---|---|---|---|---|
| no_defense | Do defense rankings against his position earn their place once the book's line is known? | 0.0% | -0.1% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| air_yards | Does knowing how deep his targets are improve yards? | 0.1% | 0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| red_zone | Does red-zone usage say anything recent usage does not? | 0.0% | 0.0% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
| only_since_2024 | Does 2023 hurt, because it has no snap counts? | 0.4% | -0.4% | REJECTED: no clear gain in 2026 |
| ridge_only | Are the trees needed at all? | -0.6% | -0.7% | REJECTED: no clear gain in 2025; no clear gain in 2026 |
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

Left to test: 10.

## Coming games

Player status read 2026-12-25T15:58:32+00:00 from ESPN, NFL.com, CBS and Sleeper for 30 teams.

- 2026_16_ARI_NO: ARI: Kedon Slovis is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_ARI_NO: ARI: no line yet for Bam Knight, Tyler Allgeier. This team's picks wait until that is settled
- 2026_16_ARI_NO: ARI: the schedule feed lists Kedon Slovis. We use Carson Beck
- 2026_16_BUF_DEN: DEN: no line yet for Tyler Badie. This team's picks wait until that is settled
- 2026_16_CAR_PIT: PIT: out: Mason Rudolph (espn_injuries: Out; cbs: Out for Week 16 vs; sleeper: Out)
- 2026_16_CAR_PIT: PIT: Pat Freiermuth is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_CAR_PIT: CAR: Jalen Coker is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_CAR_PIT: CAR: no line yet for Tommy Tremble. This team's picks wait until that is settled
- 2026_16_CIN_IND: CIN: Chase Brown is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Full Practice on Thursday; sleeper: Questionable), players like this suit up 87% of the time
- 2026_16_CLE_BAL: CLE: Quinshon Judkins is questionable (espn_injuries: Questionable; cbs: Full Practice on Thursday; sleeper: Questionable), players like this suit up 87% of the time
- 2026_16_CLE_BAL: CLE: KC Concepcion is questionable (espn_injuries: Questionable; cbs: Questionable for Week 16 at Baltimore; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_JAX_DAL: DAL: no line yet for Kendre Miller. This team's picks wait until that is settled
- 2026_16_JAX_DAL: JAX: Quinn Ewers is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_JAX_DAL: JAX: Bhayshul Tuten is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_JAX_DAL: JAX: no line yet for Ameer Abdullah. This team's picks wait until that is settled
- 2026_16_LAC_MIA: MIA: Jaylen Wright is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_LAC_MIA: MIA: Ollie Gordon II is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_LAC_MIA: MIA: left out Jaylen Wright, Ollie Gordon II (questionable, and no line anywhere while teammates have lines)
- 2026_16_LAC_MIA: MIA: no line yet for Kaytron Allen. This team's picks wait until that is settled
- 2026_16_LAC_MIA: MIA: the schedule feed lists Kyle McCord. We use Malik Willis
- 2026_16_LA_SEA: SEA: out: Zach Charbonnet (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 vs; sleeper: Out; beat_report: Doubtful (https://www.fox13seattle.com/sports/seahawks-charbonnet-unlikely-face-rams))
- 2026_16_NE_NYJ: NE: Rhamondre Stevenson is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_NE_NYJ: NE: Tommy DeVito is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_NYG_DET: DET: Amon-Ra St. Brown is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_NYG_DET: DET: Isiah Pacheco is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_SF_KC: SF: Mike Evans is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_SF_KC: SF: Deebo Samuel Sr. is questionable (espn_injuries: Questionable; cbs: Questionable for Week 16 at Kansas City; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_SF_KC: SF: left out Deebo Samuel Sr. (questionable, and no line anywhere while teammates have lines)
- 2026_16_TB_ATL: ATL: Kyle Pitts is questionable (espn_injuries: Questionable; cbs: Questionable for Week 16 vs; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_TB_ATL: ATL: Drake London is questionable (espn_injuries: Questionable; cbs: Limited Practice on Thursday; sleeper: Questionable), players like this suit up 68% of the time
- 2026_16_TB_ATL: ATL: Bijan Robinson is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_TB_ATL: TB: out: Bucky Irving (espn_injuries: Doubtful; cbs: Did Not Practice on Thursday; sleeper: Doubtful)
- 2026_16_TEN_LV: LV: Michael Mayer is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_TEN_LV: TEN: Carnell Tate is questionable (espn_injuries: Questionable; cbs: Did Not Practice on Thursday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_17_BAL_CIN: no board, spread or total

### Where our number and the price disagree most

EARLY picks use a price from more than two hours before kickoff. Nothing shows an edge that early, so treat them as a watch list.

| Read | Player | Pick | Projection (80% range) | Chance | Price | Needs | Why |
|---|---|---|---|---|---|---|---|
| EARLY | Tyrone Tracy (NYG) | under 22.5 rushing yards | 10 (0 to 42.5) | 55.5% | +100 betmgm | 50.0% | usual 8.2 carries, lately 6.9; team is an underdog by 6, expected to score 22 |
| EARLY | Kenyon Sadiq (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 60.1% | -122 draftkings | 55.0% | usual 3.0 targets, lately 2.9; team is favored by 3, expected to score 22 |
| EARLY | Andrei Iosivas (CIN) | under 1.5 receptions | 0.8 (0 to 2.5) | 71.3% | -190 betmgm | 65.5% | usual 3.1 targets, lately 2.4; snap share down 27 points last game; team is favored by 7.5, expected to score 30 |
| EARLY | Cam Skattebo (NYG) | under 1.5 receptions | 1.9 (0 to 4) | 55.2% | -105 betmgm | 51.2% | usual 2.6 targets, lately 2.0; team is an underdog by 6, expected to score 22 |
| EARLY | Ted Hurst (TB) | under 3.5 receptions | 2.5 (1 to 5.1) | 62.6% | -141 draftkings | 58.5% | usual 4.4 targets, lately 5.6; team is favored by 3, expected to score 23 |
| EARLY | Tyrone Tracy (NYG) | under 35.5 rush + rec yards | 15.1 (0 to 57.6) | 57.2% | -115 fanduel | 53.5% | usual 2.1 targets, lately 1.4; team is an underdog by 6, expected to score 22 |
| EARLY | Ladd McConkey (LAC) | under 4.5 receptions | 4 (1 to 7) | 49.1% | +117 draftkings | 46.1% | usual 5.8 targets, lately 5.8; snap share up 14 points last game; team is favored by 4.5, expected to score 24 |
| EARLY | Adonai Mitchell (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 62.7% | -143 draftkings | 58.8% | usual 5.2 targets, lately 4.5; snap share down 9 points last game; team is favored by 3, expected to score 22 |
| EARLY | Xavier Worthy (KC) | under 1.5 receptions | 1 (0 to 3.9) | 64.9% | -159 draftkings | 61.4% | usual 4.5 targets, lately 3.1; snap share down 20 points last game; team is an underdog by 3, expected to score 22 |
| EARLY | Tee Higgins (CIN) | under 4.5 receptions | 4.1 (1.9 to 7.8) | 46.9% | +125 draftkings | 44.4% | usual 7.2 targets, lately 6.6; team is favored by 7.5, expected to score 30 |
| EARLY | Josh Downs (KC) | under 3.5 receptions | 3 (1 to 5.9) | 62.4% | -145 draftkings | 59.2% | usual 5.7 targets, lately 4.9; snap share down 19 points last game; team is an underdog by 3, expected to score 22 |
| EARLY | Sean Tucker (TB) | under 75.5 rushing yards | 57.2 (24.3 to 105.8) | 55.1% | -110 draftkings | 52.4% | usual 5.9 carries, lately 8.6; snap share up 42 points last game; teammates who had 61% of the carries are out or new; team is favored by 3, expected to score 23 |
| EARLY | Cade Otton (TB) | under 3.5 receptions | 3 (1 to 6.2) | 63.7% | -154 draftkings | 60.6% | usual 4.8 targets, lately 4.8; team is favored by 3, expected to score 23 |
| EARLY | Isaiah Likely (NYG) | under 4.5 receptions | 4 (1 to 7.1) | 51.1% | +105 betmgm | 48.8% | usual 6.4 targets, lately 7.5; snap share up 12 points last game; team is an underdog by 6, expected to score 22 |
| EARLY | Jalen McMillan (TB) | under 2.5 receptions | 2 (0 to 4.1) | 53.7% | -105 betmgm | 51.2% | usual 3.9 targets, lately 4.0; team is favored by 3, expected to score 23 |
| EARLY | Travis Etienne (NO) | under 2.5 receptions | 2 (0 to 4.1) | 60.1% | -135 draftkings | 57.4% | usual 3.3 targets, lately 3.2; snap share down 8 points last game; team is favored by 6.5, expected to score 26 |
| EARLY | Savion Williams (GB) | under 40.5 rush + rec yards | 22 (0 to 65.4) | 55.5% | -113 fanduel | 53.1% | usual 2.5 targets, lately 3.9; snap share up 23 points last game; team is an underdog by 3, expected to score 23 |
| EARLY | Rachaad White (WAS) | under 1.5 receptions | 0.9 (0 to 2.6) | 66.2% | -174 fanduel | 63.5% | usual 2.2 targets, lately 1.5; snap share down 14 points last game; team is an underdog by 7, expected to score 18 |
| EARLY | Luther Burden (CHI) | under 4.5 receptions | 4 (1 to 7) | 54.3% | -109 draftkings | 52.2% | usual 6.3 targets, lately 6.6; team is favored by 3, expected to score 26 |
| EARLY | Breece Hall (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 62.3% | -150 betmgm | 60.0% | usual 3.4 targets, lately 3.5; snap share down 17 points last game; team is favored by 3, expected to score 22 |

### Big-gap alarm

Picks 2 points or more from the price are checked a second time for injury and quarterback news. CHECK means a question is open, so it is not a pick. Passing the check does not make a pick good: past picks this far from the price hit 53% when we said 57%. Role changes are shown but have not marked the bad ones.

| Result | Player | Pick | Gap | News | Role |
|---|---|---|---|---|---|
| EARLY, checked | Andrei Iosivas (CIN) | under 1.5 receptions | 5.8 points | nothing open | snap share down 27 points last game |
| EARLY, checked | Tyrone Tracy (NYG) | under 22.5 rushing yards | 5.5 points | nothing open | no change |
| EARLY, checked | Kenyon Sadiq (NYJ) | under 2.5 receptions | 5.2 points | nothing open | no change |
| EARLY, checked | Ted Hurst (TB) | under 3.5 receptions | 4.1 points | nothing open | no change |
| CHECK | KC Concepcion (CLE) | under 4.5 receptions | 4.0 points | he is questionable (espn_injuries: Questionable; cbs: Questionable for Week 16 at Baltimore; sleeper: Questionable) | no change |
| EARLY, checked | Cam Skattebo (NYG) | under 1.5 receptions | 4.0 points | nothing open | no change |
| EARLY, checked | Adonai Mitchell (NYJ) | under 2.5 receptions | 3.8 points | nothing open | snap share down 9 points last game |
| EARLY, checked | Tyrone Tracy (NYG) | under 35.5 rush + rec yards | 3.7 points | nothing open | no change |
| EARLY, checked | Xavier Worthy (KC) | under 1.5 receptions | 3.6 points | nothing open | snap share down 20 points last game |
| EARLY, checked | Josh Downs (KC) | under 3.5 receptions | 3.2 points | nothing open | snap share down 19 points last game |
| EARLY, checked | Cade Otton (TB) | under 3.5 receptions | 3.0 points | nothing open | no change |
| EARLY, checked | Ladd McConkey (LAC) | under 4.5 receptions | 3.0 points | nothing open | snap share up 14 points last game |
| EARLY, checked | Travis Etienne (NO) | under 2.5 receptions | 2.7 points | nothing open | snap share down 8 points last game |
| EARLY, checked | Sean Tucker (TB) | under 75.5 rushing yards | 2.7 points | nothing open | snap share up 42 points last game; teammates who had a big share of the work are out or new |
| EARLY, checked | Rachaad White (WAS) | under 1.5 receptions | 2.7 points | nothing open | snap share down 14 points last game |
| EARLY, checked | Savion Williams (GB) | under 40.5 rush + rec yards | 2.5 points | nothing open | snap share up 23 points last game |
| EARLY, checked | Tee Higgins (CIN) | under 4.5 receptions | 2.4 points | nothing open | no change |
| EARLY, checked | Jalen McMillan (TB) | under 2.5 receptions | 2.4 points | nothing open | no change |
| EARLY, checked | Isaiah Likely (NYG) | under 4.5 receptions | 2.3 points | nothing open | snap share up 12 points last game |
| CHECK | Eli Raridon (NE) | under 2.5 receptions | 2.3 points | his quarterback is not certain to play | no change |
| EARLY, checked | Breece Hall (NYJ) | under 2.5 receptions | 2.2 points | nothing open | snap share down 17 points last game |
| EARLY, checked | Matthew Golden (GB) | under 5.5 receptions | 2.2 points | nothing open | no change |
| EARLY, checked | Luther Burden (CHI) | under 4.5 receptions | 2.2 points | nothing open | no change |
| EARLY, checked | Omar Cooper Jr. (NYJ) | under 2.5 receptions | 2.1 points | nothing open | no change |

### Most likely breakouts

| Player | Breakout means | Chance | Projection | Why |
|---|---|---|---|---|
| Sean Tucker (TB) | 60+ rushing yards | 46.0% | 57.2 | usual 5.9 carries, lately 8.6; snap share up 42 points last game; teammates who had 61% of the carries are out or new; team is favored by 3, expected to score 23 |
| Emanuel Wilson (SEA) | 74+ rushing yards | 41.0% | 64.5 | usual 11.4 carries, lately 12.9; snap share up 9 points last game; teammates who had 47% of the carries are out or new; team is favored by 3.5, expected to score 21 |
| Tyler Warren (IND) | 61+ receiving yards | 39.0% | 51.4 | usual 7.1 targets, lately 7.6; team is an underdog by 7.5, expected to score 23 |
| Omarion Hampton (LAC) | 86+ rushing yards | 36.0% | 69.7 | usual 14.3 carries, lately 15.0; snap share up 24 points last game; team is favored by 4.5, expected to score 24 |
| Rhamondre Stevenson (NE) | 81+ rushing yards | 32.0% | 64.7 | usual 13.0 carries, lately 16.2; snap share up 21 points last game; team is an underdog by 3, expected to score 19 |
| Tyler Allgeier (ARI) | 72+ rushing yards | 29.0% | 49.4 | usual 11.7 carries, lately 16.4; snap share up 11 points last game; team is an underdog by 6.5, expected to score 19; different starting quarterback than last game |
| Jordan Addison (MIN) | 68+ receiving yards | 28.0% | 45.9 | usual 5.6 targets, lately 6.1; team is favored by 7, expected to score 25 |
| Tony Pollard (TEN) | 121+ rushing yards | 27.0% | 93.1 | usual 18.7 carries, lately 23.0; snap share up 20 points last game; team is an underdog by 3, expected to score 24 |
| Ashton Jeanty (LV) | 68+ rushing yards | 27.0% | 45.7 | usual 13.2 carries, lately 12.9; team is favored by 3, expected to score 27 |
| Bhayshul Tuten (JAX) | 80+ rushing yards | 26.0% | 57.8 | usual 13.6 carries, lately 18.0; team is favored by 3.5, expected to score 29; different starting quarterback than last game |
| Ladd McConkey (LAC) | 79+ receiving yards | 25.0% | 51.1 | usual 5.8 targets, lately 5.8; snap share up 14 points last game; team is favored by 4.5, expected to score 24 |
| Isaiah Likely (NYG) | 69+ receiving yards | 25.0% | 47.6 | usual 6.4 targets, lately 7.5; snap share up 12 points last game; team is an underdog by 6, expected to score 22 |
| Emeka Egbuka (TB) | 63+ receiving yards | 25.0% | 42.7 | usual 6.9 targets, lately 5.9; team is favored by 3, expected to score 23 |
| Chase Brown (CIN) | 80+ rushing yards | 25.0% | 58.6 | usual 12.2 carries, lately 11.6; team is favored by 7.5, expected to score 30 |
| Denzel Boston (CLE) | 60+ receiving yards | 24.0% | 37 | usual 5.1 targets, lately 4.1; snap share up 8 points last game; team is an underdog by 3, expected to score 19 |
