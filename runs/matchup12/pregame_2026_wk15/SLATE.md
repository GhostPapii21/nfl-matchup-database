# Week 15 pre-game matchup engine (2026)

Champion v005 (promoted refit after week 14). Static baseline v002. P(breakout) = WR/TE: 110+ rec yds or 22+ PPR; RB: 130+ scrimmage yds and a TD, or 22+ PPR.
Data through week 14. Live rows = players who played in their team's last game; re-run after inactives.
Injury report for week 15 is not out yet: teammate-out and defense-out columns are empty until it is (python -m engines.matchup12.refresh_ngs pulls it), or pass --out TEAM=Player.

Backtest reminder: in 2026 wk9-14 the top 10 hit 22/60 (usage-only baseline 22/60); in 2025 wk9-18 33/100 (32/100). The zone features have not beaten the usage-only baseline by a proven margin.

## Top 20 ceiling calls

| # | player | pos | team | opp | P(breakout) | q90 PPR | mismatch | top zone | tgt share l7 | snap l3 | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Chuba Hubbard | RB | CAR | CIN | 51% | 36.8 | 1.22 | R0 | 14% | 83% | 82% carries |
| 2 | Bijan Robinson | RB | ATL | WAS | 50% | 32.3 | 0.91 | R0 | 16% | 80% | 75% carries |
| 3 | Justin Jefferson | WR | MIN | DET | 50% | 35.6 | 0.97 | M2 | 41% | 90% | 41% targets; end-zone role |
| 4 | Jaxon Smith-Njigba | WR | SEA | PHI | 48% | 31.7 | 1.03 | L3 | 38% | 78% | 38% targets; opp #31 PPR to WR; end-zone role |
| 5 | Tony Pollard | RB | TEN | IND | 48% | 34.2 | 1.40 | L0 | 13% | 93% | 76% carries; opp weak where he catches (x1.33) |
| 6 | Christian McCaffrey | RB | SF | LAC | 45% | 32.2 | 1.00 | L1 | 18% | 80% | volume |
| 7 | Ja'Marr Chase | WR | CIN | CAR | 44% | 33.8 | 0.96 | R2 | 37% | 86% | 37% targets; end-zone role |
| 8 | Kenneth Walker III | RB | KC | NE | 44% | 31.0 | 1.33 | R0 | 11% | 69% | 73% carries; opp weak where he catches (x1.14) |
| 9 | Jaylen Warren | RB | PIT | BAL | 39% | 26.8 | 1.10 | R0 | 14% | 67% | 59% carries |
| 10 | CeeDee Lamb | WR | DAL | LA | 32% | 32.3 | 1.04 | R1 | 36% | 84% | 36% targets; end-zone role |
| 11 | Chris Olave | WR | NO | TB | 32% | 28.5 | 1.08 | R1 | 30% | 86% | 30% targets |
| 12 | George Pickens | WR | DAL | LA | 29% | 26.2 | 1.00 | R1 | 26% | 75% | 26% targets |
| 13 | Blake Corum | RB | LA | DAL | 28% | 28.6 | 1.52 | L0 | 7% | 63% | 58% carries; opp weak where he catches (x1.37); opp #28 PPR to RB |
| 14 | Jonathan Taylor | RB | IND | TEN | 27% | 32.0 | 1.48 | L0 | 16% | 82% | 60% carries; opp weak where he catches (x1.43) |
| 15 | Tyler Allgeier | RB | ARI | NYJ | 26% | 24.4 | 1.04 | R0 | 6% | 70% | 59% carries |
| 16 | DeVonta Smith | WR | PHI | SEA | 26% | 28.1 | 0.90 | L1 | 34% | 79% | 34% targets; end-zone role |
| 17 | James Cook | RB | BUF | CHI | 25% | 27.8 | 1.01 | R0 | 7% | 63% | 63% carries |
| 18 | Carnell Tate | WR | TEN | IND | 24% | 26.2 | 1.07 | L1 | 27% | 83% | 27% targets; end-zone role |
| 19 | Chase Brown | RB | CIN | CAR | 22% | 24.1 | 0.80 | M1 | 15% | 68% | opp #32 PPR to RB |
| 20 | Javonte Williams | RB | DAL | LA | 22% | 27.1 | 0.88 | R0 | 9% | 70% | 64% carries |

## Games

- [SF @ LAC](2026_15_SF_LAC.md): Christian McCaffrey 45%, Mike Evans 14%, George Kittle 9% - indoors
- [SEA @ PHI](2026_15_SEA_PHI.md): Jaxon Smith-Njigba 48%, DeVonta Smith 26%, Zach Charbonnet 18% - 42F, wind up to 0.0 mph, 1% precip, Mostly Sunny
- [CHI @ BUF](2026_15_CHI_BUF.md): James Cook 25%, Rome Odunze 20%, DJ Moore 9% - 31F, wind up to 5.0 mph, 15% precip, Slight Chance Snow Showers
- [CIN @ CAR](2026_15_CIN_CAR.md): Chuba Hubbard 51%, Ja'Marr Chase 44%, Chase Brown 22% - 49F, wind up to 8.0 mph, 8% precip, Mostly Sunny
- [MIA @ GB](2026_15_MIA_GB.md): Matthew Golden 20%, Christian Watson 12%, Josh Jacobs 8% - 39F, wind up to 14.0 mph, 5% precip, Mostly Sunny
- [JAX @ HOU](2026_15_JAX_HOU.md): Jakobi Meyers 16%, Nico Collins 10%, Bhayshul Tuten 8% - 60F, wind up to 5.0 mph, 5% precip, Sunny
- [CLE @ NYG](2026_15_CLE_NYG.md): Cam Skattebo 12%, KC Concepcion 8%, Harold Fannin Jr. 8% - 45F, wind up to 7.0 mph, 7% precip, Mostly Sunny
- [BAL @ PIT](2026_15_BAL_PIT.md): Jaylen Warren 39%, DK Metcalf 12%, Zay Flowers 11% - 41F, wind up to 14.0 mph, 24% precip, Slight Chance Light Snow
- [NO @ TB](2026_15_NO_TB.md): Chris Olave 32%, Bucky Irving 19%, Ted Hurst III 6% - 61F, wind up to 7.0 mph, 15% precip, Isolated Rain Showers
- [IND @ TEN](2026_15_IND_TEN.md): Tony Pollard 48%, Jonathan Taylor 27%, Carnell Tate 24% - 50F, wind up to 10.0 mph, 2% precip, Sunny
- [ATL @ WAS](2026_15_ATL_WAS.md): Bijan Robinson 50%, Drake London 16%, Jacory Croskey-Merritt 4% - 47F, wind up to 6.0 mph, 5% precip, Mostly Sunny
- [NYJ @ ARI](2026_15_NYJ_ARI.md): Tyler Allgeier 26%, Braelon Allen 15%, Trey McBride 15% - 73F, wind up to 0.0 mph, 0% precip, Sunny
- [DAL @ LA](2026_15_DAL_LA.md): CeeDee Lamb 32%, George Pickens 29%, Blake Corum 28% - indoors
- [DEN @ LV](2026_15_DEN_LV.md): Ashton Jeanty 12%, Jonah Coleman 8%, Pat Bryant 8% - indoors
- [DET @ MIN](2026_15_DET_MIN.md): Justin Jefferson 50%, Amon-Ra St. Brown 22%, Jameson Williams 15% - indoors
- [NE @ KC](2026_15_NE_KC.md): Kenneth Walker III 44%, Travis Kelce 10%, Emmett Johnson 10% - 54F, wind up to 14.0 mph, 0% precip, Partly Cloudy
