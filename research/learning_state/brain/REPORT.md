# Daily model report

Built 2026-12-26T10:34:27+00:00 by `python -m engines.intelligence.brain run`. Champion: **rush_line_lean**. Research only: it recommends nothing for real money and places no bets.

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

0.1% of these picks are overs. Frozen before kickoff and graded since: 0 picks in 0 games.

## What are we getting wrong?

- Why do we project rushing yards, QB too high? (leans 0.18 of a typical miss, 472 forecasts)
- Why do we project rush + rec yards, RB too low? (leans 0.06 of a typical miss, 1,585 forecasts)
- Why do we project carries, RB too low? (leans 0.05 of a typical miss, 1,603 forecasts)

## Ideas tested

| Idea | Question | 2025 | 2026 | Verdict |
|---|---|---|---|---|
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
| rush_line_lean | Are rushing yards closer when the range moves a quarter of the way to the line? (research/miss_review) | 0.1% | 0.1% | ACCEPTED: beats the champion in both seasons |

Left to test: 11.

## Coming games

Player status read 2026-12-26T10:34:08+00:00 from ESPN, NFL.com, CBS and Sleeper for 24 teams.

- 2026_16_ARI_NO: ARI: out: Kedon Slovis (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 at New Orleans; sleeper: Out)
- 2026_16_ARI_NO: ARI: Jeremiyah Love still has a betting line but is out, so the saved prices are older than the news. This team's picks wait for new prices
- 2026_16_ARI_NO: ARI: no line yet for Bam Knight, Tyler Allgeier. This team's picks wait until that is settled
- 2026_16_ARI_NO: ARI: the schedule feed lists Kedon Slovis. We use Carson Beck
- 2026_16_CAR_PIT: PIT: out: Mason Rudolph (espn_injuries: Out; nfl_com: Out; cbs: Out for Week 16 vs; sleeper: Out)
- 2026_16_CAR_PIT: PIT: Pat Freiermuth is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Did Not Practice on Friday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_CAR_PIT: CAR: Jalen Coker is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Did Not Practice on Friday; sleeper: Questionable), players like this suit up 50% of the time
- 2026_16_CAR_PIT: CAR: no line yet for Tommy Tremble. This team's picks wait until that is settled
- 2026_16_CIN_IND: CIN: Chase Brown is questionable (espn_injuries: Questionable; nfl_com: Questionable; cbs: Full Practice on Thursday; sleeper: Questionable), players like this suit up 87% of the time
- 2026_16_JAX_DAL: DAL: no line yet for Kendre Miller. This team's picks wait until that is settled
- 2026_16_JAX_DAL: JAX: no line yet for Ameer Abdullah. This team's picks wait until that is settled
- 2026_16_LAC_MIA: MIA: no line yet for Jaylen Wright, Kaytron Allen, Ollie Gordon II. This team's picks wait until that is settled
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
- 2026_16_TEN_LV: TEN: no line yet for Gunnar Helm. This team's picks wait until that is settled
- 2026_17_BAL_CIN: no board, spread or total

### Where our number and the price disagree most

EARLY picks use a price from more than two hours before kickoff. Nothing shows an edge that early, so treat them as a watch list.

| Read | Player | Pick | Projection (80% range) | Chance | Price | Needs | Why |
|---|---|---|---|---|---|---|---|
| EARLY | Kenyon Sadiq (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 60.4% | -122 draftkings | 55.0% | usual 3.0 targets, lately 2.9; team is favored by 3, expected to score 22 |
| EARLY | Andrei Iosivas (CIN) | under 1.5 receptions | 0.8 (0 to 2.5) | 71.4% | -190 betmgm | 65.5% | usual 3.1 targets, lately 2.4; snap share down 27 points last game; team is favored by 7.5, expected to score 30 |
| EARLY | Tyrone Tracy (NYG) | under 35.5 rush + rec yards | 15.1 (0 to 57.6) | 58.4% | -118 fanduel | 54.1% | usual 2.1 targets, lately 1.4; team is an underdog by 6, expected to score 22 |
| EARLY | Tyrone Tracy (NYG) | under 22.5 rushing yards | 13.1 (0 to 55.4) | 53.9% | +100 betmgm | 50.0% | usual 8.2 carries, lately 6.9; team is an underdog by 6, expected to score 22 |
| EARLY | KC Concepcion (CLE) | under 4.5 receptions | 4 (1 to 7) | 62.3% | -140 betmgm | 58.3% | usual 6.2 targets, lately 5.9; team is an underdog by 3, expected to score 19 |
| EARLY | Adonai Mitchell (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 62.7% | -145 draftkings | 59.2% | usual 5.2 targets, lately 4.5; snap share down 9 points last game; team is favored by 3, expected to score 22 |
| EARLY | Jahmyr Gibbs (DET) | under 4.5 receptions | 3.1 (1 to 6.9) | 59.7% | -129 draftkings | 56.3% | usual 5.4 targets, lately 4.8; snap share up 14 points last game; team is favored by 6, expected to score 28 |
| EARLY | Josh Downs (KC) | under 3.5 receptions | 3 (1 to 5.9) | 62.5% | -144 draftkings | 59.0% | usual 5.7 targets, lately 4.9; snap share down 19 points last game; team is an underdog by 3, expected to score 22 |
| EARLY | Xavier Worthy (KC) | under 1.5 receptions | 1 (0 to 3.9) | 64.7% | -157 draftkings | 61.1% | usual 4.5 targets, lately 3.1; snap share down 20 points last game; team is an underdog by 3, expected to score 22 |
| EARLY | Travis Kelce (KC) | under 5.5 receptions | 4.9 (1 to 8) | 63.8% | -152 draftkings | 60.3% | usual 6.7 targets, lately 7.6; team is an underdog by 3, expected to score 22 |
| EARLY | Jalen McMillan (TB) | under 2.5 receptions | 2 (0 to 4.1) | 53.9% | -105 betmgm | 51.2% | usual 3.9 targets, lately 4.0; team is favored by 3, expected to score 23 |
| EARLY | Ted Hurst (TB) | under 3.5 receptions | 2.5 (1 to 5.1) | 62.8% | -148 draftkings | 59.7% | usual 4.4 targets, lately 5.6; team is favored by 3, expected to score 23 |
| EARLY | Omar Cooper Jr. (NYJ) | under 2.5 receptions | 2 (0 to 4) | 62.3% | -147 draftkings | 59.5% | usual 3.7 targets, lately 3.2; team is favored by 3, expected to score 22 |
| EARLY | Garrett Wilson (NYJ) | under 4.5 receptions | 4 (1 to 7.1) | 52.2% | +100 betmgm | 50.0% | usual 8.1 targets, lately 7.7; snap share down 11 points last game; team is favored by 3, expected to score 22 |
| EARLY | Breece Hall (NYJ) | under 2.5 receptions | 2 (0 to 4.1) | 62.5% | -150 draftkings | 60.0% | usual 3.4 targets, lately 3.5; snap share down 17 points last game; team is favored by 3, expected to score 22 |
| EARLY | Rachaad White (WAS) | under 1.5 receptions | 0.9 (0 to 2.6) | 66.1% | -174 fanduel | 63.5% | usual 2.2 targets, lately 1.5; snap share down 14 points last game; team is an underdog by 7, expected to score 18 |
| EARLY | Tee Higgins (CIN) | under 4.5 receptions | 4.1 (1.9 to 7.8) | 47.0% | +121 draftkings | 45.2% | usual 7.2 targets, lately 6.6; team is favored by 7.5, expected to score 30 |
| EARLY | Cade Otton (TB) | under 3.5 receptions | 3 (1 to 6.2) | 63.6% | -159 draftkings | 61.4% | usual 4.8 targets, lately 4.8; team is favored by 3, expected to score 23 |
| EARLY | Malik Nabers (NYG) | under 5.5 receptions | 4.9 (2 to 8.6) | 56.3% | -120 betmgm | 54.5% | usual 9.2 targets, lately 8.2; team is an underdog by 6, expected to score 22 |
| EARLY | Cyrus Allen (KC) | under 17.5 receiving yards | 10.8 (0 to 39.6) | 54.3% | -111 draftkings | 52.6% | usual 2.3 targets, lately 2.6; snap share up 12 points last game; team is an underdog by 3, expected to score 22 |

### Big-gap alarm

Picks 2 points or more from the price are checked a second time for injury and quarterback news. CHECK means a question is open, so it is not a pick. Passing the check does not make a pick good: past picks this far from the price hit 53% when we said 57%. Role changes are shown but have not marked the bad ones.

| Result | Player | Pick | Gap | News | Role |
|---|---|---|---|---|---|
| EARLY, checked | Andrei Iosivas (CIN) | under 1.5 receptions | 5.9 points | nothing open | snap share down 27 points last game |
| EARLY, checked | Kenyon Sadiq (NYJ) | under 2.5 receptions | 5.5 points | nothing open | no change |
| EARLY, checked | Tyrone Tracy (NYG) | under 35.5 rush + rec yards | 4.3 points | nothing open | no change |
| EARLY, checked | KC Concepcion (CLE) | under 4.5 receptions | 4.0 points | nothing open | no change |
| EARLY, checked | Tyrone Tracy (NYG) | under 22.5 rushing yards | 3.9 points | nothing open | no change |
| EARLY, checked | Xavier Worthy (KC) | under 1.5 receptions | 3.6 points | nothing open | snap share down 20 points last game |
| EARLY, checked | Adonai Mitchell (NYJ) | under 2.5 receptions | 3.5 points | nothing open | snap share down 9 points last game |
| EARLY, checked | Josh Downs (KC) | under 3.5 receptions | 3.5 points | nothing open | snap share down 19 points last game |
| EARLY, checked | Travis Kelce (KC) | under 5.5 receptions | 3.5 points | nothing open | no change |
| EARLY, checked | Jahmyr Gibbs (DET) | under 4.5 receptions | 3.4 points | nothing open | snap share up 14 points last game |
| EARLY, checked | Ted Hurst (TB) | under 3.5 receptions | 3.1 points | nothing open | no change |
| EARLY, checked | Omar Cooper Jr. (NYJ) | under 2.5 receptions | 2.8 points | nothing open | no change |
| EARLY, checked | Jalen McMillan (TB) | under 2.5 receptions | 2.7 points | nothing open | no change |
| EARLY, checked | Rachaad White (WAS) | under 1.5 receptions | 2.6 points | nothing open | snap share down 14 points last game |
| EARLY, checked | Breece Hall (NYJ) | under 2.5 receptions | 2.5 points | nothing open | snap share down 17 points last game |
| EARLY, checked | Cade Otton (TB) | under 3.5 receptions | 2.2 points | nothing open | no change |
| EARLY, checked | Garrett Wilson (NYJ) | under 4.5 receptions | 2.2 points | nothing open | snap share down 11 points last game |

### Most likely breakouts

| Player | Breakout means | Chance | Projection | Why |
|---|---|---|---|---|
| Sean Tucker (TB) | 60+ rushing yards | 52.0% | 61.8 | usual 5.9 carries, lately 8.6; snap share up 42 points last game; teammates who had 61% of the carries are out or new; team is favored by 3, expected to score 23 |
| Brian Robinson (ATL) | 60+ rushing yards | 42.0% | 50.3 | usual 7.4 carries, lately 8.0; teammates who had 44% of the carries are out or new; team is an underdog by 3, expected to score 20; different starting quarterback than last game |
| Tyler Warren (IND) | 61+ receiving yards | 39.0% | 51.4 | usual 7.1 targets, lately 7.6; team is an underdog by 7.5, expected to score 23 |
| Omarion Hampton (LAC) | 86+ rushing yards | 37.0% | 70.4 | usual 14.3 carries, lately 15.0; snap share up 24 points last game; team is favored by 4.5, expected to score 24 |
| Rhamondre Stevenson (NE) | 81+ rushing yards | 35.0% | 66.3 | usual 13.0 carries, lately 16.2; snap share up 21 points last game; team is an underdog by 3, expected to score 19 |
| Xavier Restrepo (TEN) | 60+ receiving yards | 34.0% | 45.8 | usual 4.7 targets, lately 6.0; snap share up 42 points last game; teammates who had 22% of the targets are out or new; team is an underdog by 3, expected to score 24 |
| Elic Ayomanor (TEN) | 60+ receiving yards | 32.0% | 44.2 | usual 4.5 targets, lately 4.6; snap share up 27 points last game; teammates who had 22% of the targets are out or new; team is an underdog by 3, expected to score 24 |
| Ladd McConkey (LAC) | 79+ receiving yards | 31.0% | 58.3 | usual 5.8 targets, lately 5.8; snap share up 14 points last game; team is favored by 4.5, expected to score 24 |
| Ollie Gordon (MIA) | 69+ rushing yards | 30.0% | 48.6 | usual 11.0 carries, lately 13.1; snap share down 17 points last game; team is an underdog by 4.5, expected to score 19 |
| George Kittle (SF) | 82+ receiving yards | 29.0% | 58.9 | usual 6.2 targets, lately 5.8; team is favored by 3, expected to score 25 |
| Tyler Allgeier (ARI) | 72+ rushing yards | 29.0% | 49.4 | usual 11.7 carries, lately 16.4; snap share up 11 points last game; team is an underdog by 6.5, expected to score 19; different starting quarterback than last game |
| Kyle Pitts (ATL) | 60+ receiving yards | 28.0% | 43.2 | usual 5.7 targets, lately 6.4; snap share down 12 points last game; teammates who had 33% of the targets are out or new; team is an underdog by 3, expected to score 20; different starting quarterback than last game |
| Jordan Addison (MIN) | 68+ receiving yards | 28.0% | 45.9 | usual 5.6 targets, lately 6.1; team is favored by 7, expected to score 25 |
| Anthony Richardson (IND) | 60+ rushing yards | 28.0% | 40.7 | usual 6.7 carries, lately 7.3; snap share up 28 points last game; team is an underdog by 7.5, expected to score 23 |
| Ashton Jeanty (LV) | 68+ rushing yards | 28.0% | 46.4 | usual 13.2 carries, lately 12.9; team is favored by 3, expected to score 27 |

### The line jumped

The book's line is at least 1.25 times the player's usual. Such players broke out 28% of the time in 2025 (196) and 34% in 2026 through week 15 (180), 6 and 10 points more often than we said. It is a breakout sign, not an over: they beat the line itself about half the time.

| Player | Usual | Line | Breakout means | Our chance |
|---|---|---|---|---|
| Sean Tucker (TB) | 25.9 | 75.5 rushing yards | 60+ | 52.0% |
| Brian Robinson (ATL) | 28.8 | 59.5 rushing yards | 60+ | 42.0% |
| Rhamondre Stevenson (NE) | 53.7 | 69.5 rushing yards | 81+ | 35.0% |
| Xavier Restrepo (TEN) | 29.3 | 52.5 receiving yards | 60+ | 34.0% |
| Elic Ayomanor (TEN) | 35.9 | 51.5 receiving yards | 60+ | 32.0% |
| Anthony Richardson (IND) | 35.7 | 49.5 rushing yards | 60+ | 28.0% |
| Jahan Dotson (ATL) | 33.8 | 42.5 receiving yards | 60+ | 25.0% |
| Laquon Treadwell (IND) | 18 | 29.5 receiving yards | 60+ | 17.0% |
| Chris Bell (MIA) | 21.2 | 30.5 receiving yards | 60+ | 17.0% |
| Anthony Gould (IND) | 19.1 | 33.5 receiving yards | 60+ | 14.0% |
| Zachariah Branch (ATL) | 20.2 | 35.5 receiving yards | 60+ | 12.0% |
| Jordan Watkins (SF) | 23.9 | 31.5 receiving yards | 60+ | 10.0% |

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
