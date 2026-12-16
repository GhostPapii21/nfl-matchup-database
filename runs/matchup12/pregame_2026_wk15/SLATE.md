# Week 15 pre-game matchup engine (2026)

Champion v003 (promoted refit after week 11). Static baseline v002. P(breakout) = WR/TE: 110+ rec yds or 22+ PPR; RB: 130+ scrimmage yds and a TD, or 22+ PPR.
Data through week 14. Live rows = players who played in their team's last game; re-run after inactives.
Injury report for week 15 is not out yet: teammate-out and defense-out columns are empty until it is (python -m engines.matchup12.refresh_ngs pulls it), or pass --out TEAM=Player.

Backtest (loop, drift-capped): 2026 wk9-14 top 10 hit 29/60 (usage-only 22/60); 2025 wk9-18 31/100 (32/100). Most of the gain comes from the opportunity model (betting-line team total + expected volume).

## Top 20 ceiling calls

| # | player | pos | team | opp | P(breakout) | q90 PPR | exp opps | PPR/opp | team total | mismatch | top zone | tgt share l7 | snap l3 | why |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Jaxon Smith-Njigba | WR | SEA | PHI | 66% | 33.0 | 9.1 | 1.73 | 25.0 | 1.03 | L3 | 38% | 78% | 38% targets; opp #31 PPR to WR; end-zone role |
| 2 | Ja'Marr Chase | WR | CIN | CAR | 60% | 34.4 | 8.6 | 1.73 | 30.0 | 0.96 | R2 | 37% | 86% | 37% targets; end-zone role |
| 3 | Tony Pollard | RB | TEN | IND | 60% | 33.5 | 23.1 | 0.81 | 24.5 | 1.40 | L0 | 13% | 93% | 76% carries; opp weak where he catches (x1.33) |
| 4 | Chuba Hubbard | RB | CAR | CIN | 58% | 34.8 | 23.1 | 0.87 | 26.5 | 1.22 | R0 | 14% | 83% | 82% carries |
| 5 | Justin Jefferson | WR | MIN | DET | 57% | 35.4 | 9.3 | 1.61 | 24.5 | 0.97 | M2 | 41% | 90% | 41% targets; end-zone role |
| 6 | Christian McCaffrey | RB | SF | LAC | 48% | 32.0 | 18.8 | 0.89 | 30.5 | 1.00 | L1 | 18% | 80% | volume |
| 7 | CeeDee Lamb | WR | DAL | LA | 41% | 32.8 | 9.5 | 1.73 | 24.0 | 1.04 | R1 | 36% | 84% | 36% targets; end-zone role |
| 8 | Bijan Robinson | RB | ATL | WAS | 37% | 31.2 | 22.7 | 0.75 | 18.0 | 0.91 | R0 | 16% | 80% | 75% carries |
| 9 | George Pickens | WR | DAL | LA | 36% | 26.2 | 7.3 | 1.64 | 24.0 | 1.00 | R1 | 26% | 75% | 26% targets |
| 10 | James Cook | RB | BUF | CHI | 36% | 26.5 | 19.8 | 0.72 | 29.5 | 1.01 | R0 | 7% | 63% | 63% carries |
| 11 | Jonathan Taylor | RB | IND | TEN | 36% | 32.1 | 20.5 | 0.85 | 23.0 | 1.48 | L0 | 16% | 82% | 60% carries; opp weak where he catches (x1.43) |
| 12 | Carnell Tate | WR | TEN | IND | 34% | 27.9 | 7.7 | 1.76 | 24.5 | 1.07 | L1 | 27% | 83% | 27% targets; end-zone role |
| 13 | Chris Olave | WR | NO | TB | 33% | 28.1 | 8.3 | 1.63 | 18.5 | 1.08 | R1 | 30% | 86% | 30% targets |
| 14 | Kenneth Walker III | RB | KC | NE | 33% | 30.6 | 24.9 | 0.84 | 24.5 | 1.33 | R0 | 11% | 69% | 73% carries; opp weak where he catches (x1.14) |
| 15 | Rome Odunze | WR | CHI | BUF | 32% | 25.9 | 6.3 | 1.88 | 27.0 | 1.01 | R1 | 22% | 86% | end-zone role |
| 16 | Matthew Golden | WR | GB | MIA | 30% | 27.1 | 7.5 | 1.79 | 28.0 | 1.20 | R3 | 25% | 80% | 25% targets; end-zone role |
| 17 | Javonte Williams | RB | DAL | LA | 28% | 27.0 | 19.3 | 0.80 | 24.0 | 0.88 | R0 | 9% | 70% | 64% carries |
| 18 | Blake Corum | RB | LA | DAL | 28% | 25.9 | 16.1 | 0.89 | 27.5 | 1.52 | L0 | 7% | 63% | 58% carries; opp weak where he catches (x1.37); opp #28 PPR to RB |
| 19 | DeVonta Smith | WR | PHI | SEA | 27% | 27.9 | 9.5 | 1.59 | 14.5 | 0.90 | L1 | 34% | 79% | 34% targets; end-zone role |
| 20 | Chase Brown | RB | CIN | CAR | 25% | 25.4 | 17.2 | 0.82 | 30.0 | 0.80 | M1 | 15% | 68% | opp #32 PPR to RB |

## Games

- [SF @ LAC](2026_15_SF_LAC.md): Christian McCaffrey 48%, Mike Evans 17%, George Kittle 14% - indoors
- [SEA @ PHI](2026_15_SEA_PHI.md): Jaxon Smith-Njigba 66%, DeVonta Smith 27%, Emanuel Wilson 18% - 42F, wind up to 0.0 mph, 1% precip, Mostly Sunny
- [CHI @ BUF](2026_15_CHI_BUF.md): James Cook 36%, Rome Odunze 32%, DJ Moore 16% - 31F, wind up to 5.0 mph, 15% precip, Slight Chance Snow Showers
- [CIN @ CAR](2026_15_CIN_CAR.md): Ja'Marr Chase 60%, Chuba Hubbard 58%, Chase Brown 25% - 49F, wind up to 8.0 mph, 8% precip, Mostly Sunny
- [MIA @ GB](2026_15_MIA_GB.md): Matthew Golden 30%, Christian Watson 20%, Josh Jacobs 11% - 39F, wind up to 14.0 mph, 5% precip, Mostly Sunny
- [JAX @ HOU](2026_15_JAX_HOU.md): Jakobi Meyers 17%, Bhayshul Tuten 11%, Nico Collins 10% - 60F, wind up to 5.0 mph, 5% precip, Sunny
- [CLE @ NYG](2026_15_CLE_NYG.md): Cam Skattebo 12%, Malachi Fields 11%, Isaiah Likely 8% - 45F, wind up to 7.0 mph, 7% precip, Mostly Sunny
- [BAL @ PIT](2026_15_BAL_PIT.md): Jaylen Warren 22%, DK Metcalf 14%, Zay Flowers 14% - 41F, wind up to 14.0 mph, 24% precip, Slight Chance Light Snow
- [NO @ TB](2026_15_NO_TB.md): Chris Olave 33%, Bucky Irving 18%, Ted Hurst III 10% - 61F, wind up to 7.0 mph, 15% precip, Isolated Rain Showers
- [IND @ TEN](2026_15_IND_TEN.md): Tony Pollard 60%, Jonathan Taylor 36%, Carnell Tate 34% - 50F, wind up to 10.0 mph, 2% precip, Sunny
- [ATL @ WAS](2026_15_ATL_WAS.md): Bijan Robinson 37%, Drake London 18%, Stefon Diggs 6% - 47F, wind up to 6.0 mph, 5% precip, Mostly Sunny
- [NYJ @ ARI](2026_15_NYJ_ARI.md): Tyler Allgeier 22%, Trey McBride 15%, Adonai Mitchell 14% - 73F, wind up to 0.0 mph, 0% precip, Sunny
- [DAL @ LA](2026_15_DAL_LA.md): CeeDee Lamb 41%, George Pickens 36%, Javonte Williams 28% - indoors
- [DEN @ LV](2026_15_DEN_LV.md): Ashton Jeanty 19%, Jonah Coleman 14%, Pat Bryant 11% - indoors
- [DET @ MIN](2026_15_DET_MIN.md): Justin Jefferson 57%, Amon-Ra St. Brown 21%, Jameson Williams 18% - indoors
- [NE @ KC](2026_15_NE_KC.md): Kenneth Walker III 33%, Travis Kelce 12%, Rhamondre Stevenson 9% - 54F, wind up to 14.0 mph, 0% precip, Partly Cloudy
