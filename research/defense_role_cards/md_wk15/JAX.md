# JAX defensive role card (through week 15)

Roles are set before each game from prior target share (not the box score). `vs norm` = yards minus that player's own average before the game. Recall only.

| Role | last-5 yds/g | vs norm | season yds/g | league yds/g |
|---|---|---|---|---|
| WR1 | 71.8 | 9.7 | 40.1 | 59.4 |
| WR2 | 46.4 | 5.5 | 55.0 | 41.8 |
| WR3 | 24.6 | -7.6 | 35.5 | 25.9 |
| TE1 | 29.6 | -3.6 | 25.4 | 33.6 |
| TE2 | 6.0 | -12.5 | 4.6 | 12.8 |
| RB1 | 12.4 | -7.3 | 19.4 | 18.1 |
| RB2 | 5.0 | -1.4 | 2.7 | 9.5 |

RB room last 5: 52.8 rush + 17.4 rec = 70.2 per game (5 games).

**WR1 (no leak)**: over own norm in 2/5, mean +9.7. Longest-play share 0.4, top opponent {'team': 'TEN', 'share': 0.39}.
- wk11 NYG Malik Nabers: 7/12 for 55 rec (own avg 76.9, -21.9 vs norm, longest 11)
- wk12 TEN Carnell Tate: 8/9 for 141 rec (own avg 58.9, +82.1 vs norm, longest 49)
- wk13 CHI Luther Burden III: 5/6 for 35 rec (own avg 63.5, -28.5 vs norm, longest 14)
- wk14 PIT DK Metcalf: 3/6 for 91 rec (own avg 44.1, +46.9 vs norm, longest 54)
- wk15 HOU Nico Collins: 5/7 for 37 rec (own avg 66.9, -29.9 vs norm, longest 14)
- counterexamples: wk11 NYG Malik Nabers -22 vs own norm; wk13 CHI Luther Burden III -28 vs own norm; wk15 HOU Nico Collins -30 vs own norm

**WR2 (no leak)**: over own norm in 1/5, mean +5.5. Longest-play share 0.55, top opponent {'team': 'CHI', 'share': 0.56}.
- wk11 NYG Malachi Fields: 2/5 for 25 rec (own avg 38.9, -13.9 vs norm, longest 19)
- wk12 TEN Elic Ayomanor: 2/4 for 28 rec (own avg 31.7, -3.7 vs norm, longest 27)
- wk13 CHI Rome Odunze: 5/7 for 129 rec (own avg 60.0, +69.0 vs norm, longest 49)
- wk14 PIT Germie Bernard: 3/4 for 26 rec (own avg 35.4, -9.4 vs norm, longest 20)
- wk15 HOU Xavier Hutchinson: 4/6 for 24 rec (own avg 38.4, -14.4 vs norm, longest 12)
- counterexamples: wk11 NYG Malachi Fields -14 vs own norm; wk12 TEN Elic Ayomanor -4 vs own norm; wk14 PIT Germie Bernard -9 vs own norm; wk15 HOU Xavier Hutchinson -14 vs own norm

**WR3 (no leak)**: over own norm in 1/5, mean -7.6. Longest-play share 0.46, top opponent {'team': 'HOU', 'share': 0.55}.
- wk11 NYG Darnell Mooney: 0/5 for 0 rec (own avg 19.4, -19.4 vs norm, longest 0)
- wk12 TEN Chimere Dike: 6/8 for 27 rec (own avg 29.9, -2.9 vs norm, longest 7)
- wk13 CHI Kalif Raymond: 2/4 for 8 rec (own avg 29.5, -21.5 vs norm, longest 5)
- wk14 PIT Roman Wilson: 1/1 for 20 rec (own avg 37.4, -17.4 vs norm, longest 20)
- wk15 HOU Tank Dell: 5/7 for 68 rec (own avg 45.0, +23.0 vs norm, longest 24)
- counterexamples: wk11 NYG Darnell Mooney -19 vs own norm; wk12 TEN Chimere Dike -3 vs own norm; wk13 CHI Kalif Raymond -22 vs own norm; wk14 PIT Roman Wilson -17 vs own norm

**TE1 (no leak)**: over own norm in 3/5, mean -3.6. Longest-play share 0.63, top opponent {'team': 'PIT', 'share': 0.35}.
- wk11 NYG Isaiah Likely: 1/3 for 35 rec (own avg 63.9, -28.9 vs norm, longest 35)
- wk12 TEN Gunnar Helm: 3/4 for 25 rec (own avg 21.9, +3.1 vs norm, longest 14)
- wk13 CHI Sam Roush: 0/2 for 0 rec (own avg 17.7, -17.7 vs norm, longest 0)
- wk14 PIT Pat Freiermuth: 4/4 for 52 rec (own avg 28.2, +23.8 vs norm, longest 33)
- wk15 HOU Dalton Schultz: 5/8 for 36 rec (own avg 34.5, +1.5 vs norm, longest 11)
- counterexamples: wk11 NYG Isaiah Likely -29 vs own norm; wk13 CHI Sam Roush -18 vs own norm

**TE2 (no leak)**: over own norm in 1/5, mean -12.5. Longest-play share 0.87, top opponent {'team': 'NYG', 'share': 0.5}.
- wk11 NYG Theo Johnson: 1/1 for 15 rec (own avg 12.6, +2.4 vs norm, longest 15)
- wk12 TEN Daniel Bellinger: 1/2 for -1 rec (own avg 8.1, -9.1 vs norm, longest 0)
- wk13 CHI Stephen Carlson: 2/4 for 10 rec (own avg 30.0, -20.0 vs norm, longest 5)
- wk14 PIT Darnell Washington: 1/2 for 6 rec (own avg 30.5, -24.5 vs norm, longest 6)
- wk15 HOU Foster Moreau: 0/0 for 0 rec (own avg 11.4, -11.4 vs norm, longest 0)
- counterexamples: wk12 TEN Daniel Bellinger -9 vs own norm; wk13 CHI Stephen Carlson -20 vs own norm; wk14 PIT Darnell Washington -24 vs own norm; wk15 HOU Foster Moreau -11 vs own norm

**RB1 (no leak)**: over own norm in 1/5, mean -32.7. Longest-play share None, top opponent {'team': 'TEN', 'share': 0.36}.
- wk11 NYG Cam Skattebo: 3/7 for 14 rec, 34 rush (own avg 17.1, -40.0 vs norm, longest 11)
- wk12 TEN Tony Pollard: 5/5 for 17 rec, 75 rush (own avg 13.6, +4.6 vs norm, longest 10)
- wk13 CHI D'Andre Swift: 0/1 for 0 rec, 35 rush (own avg 24.3, -52.2 vs norm, longest 9)
- wk14 PIT Jaylen Warren: 3/5 for 22 rec, 42 rush (own avg 28.8, -36.1 vs norm, longest 17)
- wk15 HOU Woody Marks: 3/5 for 9 rec, 7 rush (own avg 14.8, -39.6 vs norm, longest 9)
- counterexamples: wk11 NYG Cam Skattebo -40 vs own norm; wk13 CHI D'Andre Swift -52 vs own norm; wk14 PIT Jaylen Warren -36 vs own norm; wk15 HOU Woody Marks -40 vs own norm

**RB2 (no leak)**: over own norm in 0/5, mean -14.8. Longest-play share None, top opponent {'team': 'CHI', 'share': 0.71}.
- wk11 NYG Devin Singletary: 1/1 for 5 rec, 5 rush (own avg 10.5, -19.5 vs norm, longest 5)
- wk12 TEN Nicholas Singleton: 0/0 for 0 rec, 3 rush (own avg 0.0, -3.0 vs norm, longest 3)
- wk13 CHI Kyle Monangai: 1/1 for 13 rec, 55 rush (own avg 8.8, -0.3 vs norm, longest 13)
- wk14 PIT Rico Dowdle: 3/3 for 7 rec, 8 rush (own avg 11.7, -28.5 vs norm, longest 7)
- wk15 HOU Emari Demercado: 0/0 for 0 rec, 0 rush (own avg 1.0, -22.7 vs norm, longest 0)
- counterexamples: wk11 NYG Devin Singletary -20 vs own norm; wk12 TEN Nicholas Singleton -3 vs own norm; wk13 CHI Kyle Monangai -0 vs own norm; wk14 PIT Rico Dowdle -28 vs own norm; wk15 HOU Emari Demercado -23 vs own norm

**Top-2 WRs vs everyone else** (rest beat both its own norm and the top 2 in 1/5; share moved 10+ pts to the rest in 1/5; top 2 held 40+ under norm in 1/5):
- wk11 NYG: top-2 80 yds (-35.8), rest 93 (-31.0), rest share 54% vs usual 52%, best other Isaiah Likely (35), longest 35
- wk12 TEN: top-2 169 yds (+78.4), rest 84 (-30.2), rest share 33% vs usual 56%, best other Chimere Dike (27), longest 14
- wk13 CHI: top-2 164 yds (+40.5), rest 70 (-79.4), rest share 30% vs usual 55%, best other Zavion Thomas (39), longest 32
- wk14 PIT: top-2 117 yds (+37.5), rest 114 (-108.9), rest share 49% vs usual 74%, best other Pat Freiermuth (52), longest 33
- wk15 HOU: top-2 61 yds (-44.3), rest 174 (+13.3), rest share 74% vs usual 60%, best other Tank Dell (68), longest 27

Third read (best of WR3/TE1/TE2) over own norm in 4 of last 5: leak=False.
