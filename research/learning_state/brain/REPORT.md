# Daily model report

Built 2026-12-24T13:43:43+00:00 by `python -m engines.intelligence.brain run`. Champion: **first**. Research only: it recommends nothing for real money and places no bets.

## Is it accurate?

Past weeks, each forecast from earlier weeks only. The 80% range held 81.5% of the time in 2026.

| 2026 | Average miss | Using his usual game | Forecasts |
|---|---|---|---|
| Carries | 3.44 | 4.07 | 996 |
| Pass attempts | 6.18 | 7.01 | 421 |
| Passing yards | 53.51 | 60.61 | 421 |
| Receiving yards | 21.54 | 23.08 | 2,420 |
| Receptions | 1.56 | 1.68 | 2,226 |
| Rush + rec yards | 25.27 | 27.04 | 2,378 |
| Rushing yards | 20.49 | 22.94 | 1,083 |
| Targets | 2.04 | 2.21 | 2,265 |

Breakouts (half again his usual and 60 yards or more) happen 13.6% of the time. Our top tenth broke out 30.5%; we said 28.5%.

## Is it profitable?

**Not proven yet.**

Rule: our chance beats the price by 2% or more, one book, last saved price before kickoff.

|  | Picks | We said | Hit | Price needs | Return (95% interval) |
|---|---|---|---|---|---|
| 2025 | 1,110 | 55.5% | 55.9% | 53.5% | 4.2% (-1.7% to 9.9%) |
| 2026 | 943 | 56.4% | 55.6% | 54.3% | 2.4% (-3.9% to 9.0%) |
| together | 2,053 | 56.0% | 55.7% | 53.9% | 3.4% (-0.9% to 7.7%) |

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

EXHAUSTED: every idea in the list has been tested. New ones are needed.

## Coming games

- 2026_16_ARI_NO: ARI: no line yet for Bam Knight, Tyler Allgeier. This team's picks wait until that is settled
- 2026_16_BUF_DEN: DEN: left out Tyler Badie (a regular with no line anywhere while teammates have lines)
- 2026_16_CAR_PIT: CAR: no line yet for Tommy Tremble. This team's picks wait until that is settled
- 2026_16_CIN_IND: CIN: left out Chase Brown (a regular with no line anywhere while teammates have lines)
- 2026_16_CLE_BAL: BAL: no line yet for Ja'Kobi Lane. This team's picks wait until that is settled
- 2026_16_CLE_BAL: CLE: no line yet for Dylan Sampson. This team's picks wait until that is settled
- 2026_16_HOU_PHI: PHI: left out Saquon Barkley (a regular with no line anywhere while teammates have lines)
- 2026_16_HOU_PHI: PHI schedule feed lists Joe Milton III; a dated report names Tanner McKee, and we use the report
- 2026_16_JAX_DAL: DAL: no line yet for Kendre Miller. This team's picks wait until that is settled
- 2026_16_JAX_DAL: JAX: no line yet for Ameer Abdullah. This team's picks wait until that is settled
- 2026_16_LAC_MIA: MIA: left out Jaylen Wright, Ollie Gordon II (a regular with no line anywhere while teammates have lines)
- 2026_16_LAC_MIA: MIA: no line yet for Kaytron Allen. This team's picks wait until that is settled
- 2026_16_LA_SEA: SEA: left out Emanuel Wilson, Zach Charbonnet (a regular with no line anywhere while teammates have lines)
- 2026_16_NE_NYJ: NE: no line yet for Rhamondre Stevenson. This team's picks wait until that is settled
- 2026_16_SF_KC: SF: left out Deebo Samuel Sr. (a regular with no line anywhere while teammates have lines)

### Where our number and the price disagree most

| Player | Pick | Projection (80% range) | Chance | Price | Needs | Why |
|---|---|---|---|---|---|---|
| Makai Lemon (PHI) | under 3.5 receptions | 2.9 (1 to 5.1) | 61.7% | -115 draftkings | 53.5% | usual 5.6 targets, lately 5.3; team is an underdog by 7, expected to score 14; different starting quarterback than last game |
| Woody Marks (HOU) | under 2.5 receptions | 1.9 (0 to 4) | 63.1% | -126 draftkings | 55.8% | usual 3.1 targets, lately 4.2; team is favored by 7, expected to score 21 |
| Kenyon Sadiq (NYJ) | under 2.5 receptions | 1.9 (0 to 4) | 61.1% | -118 draftkings | 54.1% | usual 3.0 targets, lately 2.9; team is favored by 2.5, expected to score 22 |
| Dallas Goedert (PHI) | under 3.5 receptions | 2 (0.9 to 5) | 62.1% | -126 draftkings | 55.8% | usual 5.0 targets, lately 3.7; snap share down 59 points last game; team is an underdog by 7, expected to score 14; different starting quarterback than last game |
| Adonai Mitchell (NYJ) | under 2.5 receptions | 2 (0 to 4.9) | 62.7% | -129 draftkings | 56.3% | usual 5.2 targets, lately 4.5; snap share down 9 points last game; team is favored by 2.5, expected to score 22 |
| Jaylen Warren (PIT) | under 2.5 receptions | 2 (0 to 4.1) | 52.5% | +111 draftkings | 47.4% | usual 3.5 targets, lately 3.3; team is an underdog by 3, expected to score 20; different starting quarterback than last game |
| Jalen McMillan (TB) | under 2.5 receptions | 2 (0 to 4.8) | 53.8% | +105 draftkings | 48.8% | usual 3.9 targets, lately 4.0; team is favored by 3, expected to score 23 |
| Savion Williams (GB) | under 43.5 rush + rec yards | 20 (0 to 55.7) | 58.0% | -114 fanduel | 53.3% | usual 2.5 targets, lately 3.9; snap share up 23 points last game; team is an underdog by 3.5, expected to score 22 |
| Omar Cooper Jr. (NYJ) | under 2.5 receptions | 2 (0 to 4) | 60.4% | -125 betmgm | 55.6% | usual 3.7 targets, lately 3.2; team is favored by 2.5, expected to score 22 |
| Germie Bernard (PIT) | under 3.5 receptions | 3 (1 to 5.1) | 62.8% | -138 draftkings | 58.0% | usual 5.3 targets, lately 5.6; team is an underdog by 3, expected to score 20; different starting quarterback than last game |
| Tyrone Tracy (NYG) | under 23.5 rushing yards | 7.7 (0 to 38.6) | 57.4% | -114 fanduel | 53.3% | usual 8.2 carries, lately 6.9; team is an underdog by 6, expected to score 22 |
| Tyrone Tracy (NYG) | under 36.5 rush + rec yards | 15.1 (0 to 56.6) | 58.1% | -118 fanduel | 54.1% | usual 2.1 targets, lately 1.4; team is an underdog by 6, expected to score 22 |
| Pat Bryant (DEN) | under 4.5 receptions | 4 (1 to 7) | 50.1% | +114 draftkings | 46.7% | usual 4.8 targets, lately 6.7; snap share up 14 points last game; team is an underdog by 3, expected to score 25 |
| Colston Loveland (CHI) | under 3.5 receptions | 3 (1 to 5.1) | 57.8% | -117 draftkings | 53.9% | usual 6.1 targets, lately 4.7; snap share down 65 points last game; team is favored by 3.5, expected to score 26 |
| Malik Nabers (NYG) | under 5.5 receptions | 5 (2 to 8.7) | 56.1% | -110 betmgm | 52.4% | usual 9.2 targets, lately 8.2; team is an underdog by 6, expected to score 22 |
| Jaylen Warren (PIT) | under 17.5 receiving yards | 4.7 (0 to 34) | 56.9% | -114 fanduel | 53.3% | usual 3.5 targets, lately 3.3; team is an underdog by 3, expected to score 20; different starting quarterback than last game |
| Jahmyr Gibbs (DET) | under 4.5 receptions | 3.9 (1 to 7) | 59.4% | -128 draftkings | 56.1% | usual 5.4 targets, lately 4.8; snap share up 14 points last game; team is favored by 6, expected to score 28 |
| Xavier Worthy (KC) | under 1.5 receptions | 1 (0 to 3.9) | 65.0% | -159 draftkings | 61.4% | usual 4.5 targets, lately 3.1; snap share down 20 points last game; team is an underdog by 3, expected to score 22 |
| Kyle Pitts (ATL) | under 4.5 receptions | 3.1 (1 to 6.9) | 58.8% | -125 betmgm | 55.6% | usual 5.7 targets, lately 6.4; snap share down 12 points last game; team is an underdog by 3, expected to score 20; different starting quarterback than last game |
| Tank Bigsby (PHI) | under 54.5 rushing yards | 33.5 (8.7 to 74.8) | 56.4% | -114 fanduel | 53.3% | usual 6.4 carries, lately 5.5; teammates who had 30% of the carries are out or new; team is an underdog by 7, expected to score 14; different starting quarterback than last game |

### Most likely breakouts

| Player | Breakout means | Chance | Projection | Why |
|---|---|---|---|---|
| Sean Tucker (TB) | 60+ rushing yards | 47.0% | 58.8 | usual 5.9 carries, lately 8.6; snap share up 42 points last game; teammates who had 61% of the carries are out or new; team is favored by 3, expected to score 23 |
| Tyler Warren (IND) | 61+ receiving yards | 35.0% | 44.5 | usual 7.1 targets, lately 7.6; team is an underdog by 7, expected to score 23 |
| Jordan Addison (MIN) | 68+ receiving yards | 29.0% | 47.8 | usual 5.6 targets, lately 6.1; team is favored by 7, expected to score 25 |
| Omarion Hampton (LAC) | 86+ rushing yards | 28.0% | 65.4 | usual 14.3 carries, lately 15.0; snap share up 24 points last game; team is favored by 4.5, expected to score 23 |
| Tyler Allgeier (ARI) | 72+ rushing yards | 27.0% | 49 | usual 11.7 carries, lately 16.4; snap share up 11 points last game; team is an underdog by 6, expected to score 19; different starting quarterback than last game |
| Rhamondre Stevenson (NE) | 81+ rushing yards | 27.0% | 58.7 | usual 13.0 carries, lately 16.2; snap share up 21 points last game; team is an underdog by 2.5, expected to score 19 |
| Tony Pollard (TEN) | 121+ rushing yards | 27.0% | 94.4 | usual 18.7 carries, lately 23.0; snap share up 20 points last game; team is an underdog by 3, expected to score 24 |
| Ashton Jeanty (LV) | 68+ rushing yards | 27.0% | 45.7 | usual 13.2 carries, lately 12.9; team is favored by 3, expected to score 27 |
| Dalton Kincaid (BUF) | 61+ receiving yards | 25.0% | 35.9 | usual 4.5 targets, lately 4.5; team is favored by 3, expected to score 28 |
| Konata Mumpfield (LA) | 60+ receiving yards | 24.0% | 37 | usual 3.4 targets, lately 5.0; snap share up 28 points last game; teammates who had 26% of the targets are out or new; team is an underdog by 3.5, expected to score 18 |
| Malachi Fields (NYG) | 60+ receiving yards | 24.0% | 37.3 | usual 4.7 targets, lately 4.4; team is an underdog by 6, expected to score 22 |
| Emeka Egbuka (TB) | 63+ receiving yards | 24.0% | 39.8 | usual 6.9 targets, lately 5.9; team is favored by 3, expected to score 23 |
| Bhayshul Tuten (JAX) | 80+ rushing yards | 24.0% | 55.6 | usual 13.6 carries, lately 18.0; team is favored by 3.5, expected to score 29; different starting quarterback than last game |
| Jordyn Tyson (NO) | 60+ receiving yards | 23.0% | 36.3 | usual 5.4 targets, lately 5.0; team is favored by 6, expected to score 25 |
| Jaylen Waddle (DEN) | 66+ receiving yards | 23.0% | 42 | usual 5.9 targets, lately 6.0; team is an underdog by 3, expected to score 25 |
