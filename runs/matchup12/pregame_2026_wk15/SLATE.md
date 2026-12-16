# Week 15 pre-game matchup engine (2026)

Champion v004 (promoted refit after week 11). Static baseline v002. P(breakout) = WR/TE: 110+ rec yds or 22+ PPR; RB: 130+ scrimmage yds and a TD, or 22+ PPR.
Data through week 14. Live rows = players who played in their team's last game; re-run after inactives.

Backtest reminder: in 2026 wk9-14 the top 10 hit 23/60 (baseline 22/60); in 2025 wk9-18 32/100 (32/100). The zone features have not beaten the usage-only baseline by a proven margin.

## Top 20 ceiling calls

| # | player | pos | team | opp | P(breakout) | q90 PPR | mismatch | top zone | tgt share l7 | snap l3 | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Jaxon Smith-Njigba | WR | SEA | PHI | 62% | 34.2 | 1.03 | L3 | 38% | 78% | 38% targets; opp #31 PPR to WR; end-zone role |
| 2 | Justin Jefferson | WR | MIN | DET | 59% | 35.2 | 0.97 | M2 | 41% | 90% | 41% targets; end-zone role |
| 3 | Bijan Robinson | RB | ATL | WAS | 58% | 34.7 | 0.91 | R0 | 16% | 80% | 75% carries |
| 4 | Chuba Hubbard | RB | CAR | CIN | 56% | 39.8 | 1.22 | R0 | 14% | 83% | 82% carries |
| 5 | Tony Pollard | RB | TEN | IND | 54% | 35.1 | 1.40 | L0 | 13% | 93% | 76% carries; opp weak where he catches (x1.33) |
| 6 | Ja'Marr Chase | WR | CIN | CAR | 49% | 33.5 | 0.96 | R2 | 37% | 86% | 37% targets; end-zone role |
| 7 | Kenneth Walker III | RB | KC | NE | 44% | 33.0 | 1.33 | R0 | 11% | 69% | 73% carries; opp weak where he catches (x1.14) |
| 8 | Jaylen Warren | RB | PIT | BAL | 43% | 29.1 | 1.10 | R0 | 14% | 67% | 59% carries |
| 9 | Christian McCaffrey | RB | SF | LAC | 42% | 31.7 | 1.00 | L1 | 18% | 80% | volume |
| 10 | DeVonta Smith | WR | PHI | SEA | 40% | 29.7 | 0.90 | L1 | 34% | 79% | 34% targets; end-zone role |
| 11 | Chris Olave | WR | NO | TB | 40% | 30.5 | 1.08 | R1 | 30% | 86% | 30% targets |
| 12 | CeeDee Lamb | WR | DAL | LA | 38% | 32.4 | 1.04 | R1 | 36% | 84% | 36% targets; end-zone role |
| 13 | Carnell Tate | WR | TEN | IND | 34% | 28.6 | 1.07 | L1 | 27% | 83% | 27% targets; end-zone role |
| 14 | George Pickens | WR | DAL | LA | 34% | 27.0 | 1.00 | R1 | 26% | 75% | 26% targets |
| 15 | Jonathan Taylor | RB | IND | TEN | 30% | 32.1 | 1.48 | L0 | 16% | 82% | 60% carries; opp weak where he catches (x1.43) |
| 16 | Blake Corum | RB | LA | DAL | 30% | 30.6 | 1.52 | L0 | 7% | 63% | 58% carries; opp weak where he catches (x1.37); opp #28 PPR to RB |
| 17 | Tyler Allgeier | RB | ARI | NYJ | 26% | 25.3 | 1.04 | R0 | 6% | 70% | 59% carries |
| 18 | James Cook | RB | BUF | CHI | 26% | 29.5 | 1.01 | R0 | 7% | 63% | 63% carries |
| 19 | Amon-Ra St. Brown | WR | DET | MIN | 24% | 28.9 | 0.97 | L1 | 31% | 86% | 31% targets |
| 20 | Drake London | WR | ATL | WAS | 24% | 29.6 | 1.05 | L2 | 31% | 91% | 31% targets |

## Games

- [SF @ LAC](2026_15_SF_LAC.md): Christian McCaffrey 42%, Mike Evans 13%, Ladd McConkey 9% - indoors
- [SEA @ PHI](2026_15_SEA_PHI.md): Jaxon Smith-Njigba 62%, DeVonta Smith 40%, Zach Charbonnet 20% - 42F, wind up to 0.0 mph, 1% precip, Mostly Sunny
- [CHI @ BUF](2026_15_CHI_BUF.md): James Cook 26%, Rome Odunze 24%, DJ Moore 11% - 31F, wind up to 5.0 mph, 15% precip, Slight Chance Snow Showers
- [CIN @ CAR](2026_15_CIN_CAR.md): Chuba Hubbard 56%, Ja'Marr Chase 49%, Chase Brown 23% - 49F, wind up to 8.0 mph, 8% precip, Mostly Sunny
- [MIA @ GB](2026_15_MIA_GB.md): Matthew Golden 23%, Christian Watson 15%, Josh Jacobs 9% - 39F, wind up to 14.0 mph, 5% precip, Mostly Sunny
- [JAX @ HOU](2026_15_JAX_HOU.md): Jakobi Meyers 18%, Nico Collins 12%, Bhayshul Tuten 9% - 60F, wind up to 5.0 mph, 5% precip, Sunny
- [CLE @ NYG](2026_15_CLE_NYG.md): Cam Skattebo 14%, Malik Nabers 11%, Isaiah Likely 10% - 45F, wind up to 7.0 mph, 7% precip, Mostly Sunny
- [BAL @ PIT](2026_15_BAL_PIT.md): Jaylen Warren 43%, Zay Flowers 18%, DK Metcalf 14% - 41F, wind up to 14.0 mph, 24% precip, Slight Chance Light Snow
- [NO @ TB](2026_15_NO_TB.md): Chris Olave 40%, Bucky Irving 24%, Ted Hurst III 9% - 61F, wind up to 7.0 mph, 15% precip, Isolated Rain Showers
- [IND @ TEN](2026_15_IND_TEN.md): Tony Pollard 54%, Carnell Tate 34%, Jonathan Taylor 30% - 50F, wind up to 10.0 mph, 2% precip, Sunny
- [ATL @ WAS](2026_15_ATL_WAS.md): Bijan Robinson 58%, Drake London 24%, Stefon Diggs 6% - 47F, wind up to 6.0 mph, 5% precip, Mostly Sunny
- [NYJ @ ARI](2026_15_NYJ_ARI.md): Tyler Allgeier 26%, Trey McBride 18%, Braelon Allen 17% - 73F, wind up to 0.0 mph, 0% precip, Sunny
- [DAL @ LA](2026_15_DAL_LA.md): CeeDee Lamb 38%, George Pickens 34%, Blake Corum 30% - indoors
- [DEN @ LV](2026_15_DEN_LV.md): Ashton Jeanty 16%, Tre Tucker 11%, Pat Bryant 11% - indoors
- [DET @ MIN](2026_15_DET_MIN.md): Justin Jefferson 59%, Amon-Ra St. Brown 24%, Jameson Williams 16% - indoors
- [NE @ KC](2026_15_NE_KC.md): Kenneth Walker III 44%, Rhamondre Stevenson 13%, Travis Kelce 11% - 54F, wind up to 14.0 mph, 0% precip, Partly Cloudy
