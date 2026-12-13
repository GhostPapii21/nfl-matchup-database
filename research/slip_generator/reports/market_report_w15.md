<details open>
<summary><b>Correlated Leg Rules</b></summary>

# Correlated Leg Rules

Reference panel, always shown with Slip Generator output (shadow / research only). Single source of truth for `rules_panel.py`.

## Rules

1. Build around one game script — not a list of players you like.
2. Stay at 2–3 legs for SGPs. Beyond 3 the margin compounds faster than any correlation benefit.
3. Price every leg straight first. If you wouldn’t bet the leg alone, don’t add it.
4. Check the correlation tax. Multiply the straight prices and compare to the SGP price. If the SGP pays less than ~70% of the independent price, the correlation discount is steep.
5. Avoid negative pairs unless you have a specific reason the book is wrong about the script.

## Strongest positive NFL pairs

- QB + WR1
- QB TDs + WR1 TD
- favorite + RB1 rushing
- high total + QB pass yards — *Reference only — passing-yards legs stay off NFL slips (standing rule); the generator excludes them.*

## Common traps

- team Under + star Over
- opposing RBs both Over
- RB1 rush over + his own team's pass volume over (etc.)
- QB pass yards over + own RB1 rush yards over (etc.; QB passing-yards legs are banned on slips anyway)
- RB1 rush over + game total under (etc.)
- same-player stacks such as WR1 receiving yards + WR1 receptions (etc.; one bet priced twice)

## Study evidence (reference only)

Source: `research/sgp_correlation/data/empirical_pairs.json` (SGP correlation study, research/sgp-correlation-20261211@c15f8c2e; see also `research/sgp_correlation/REPORT.md`). Lift = joint hit rate ÷ independent product; 1.00 = independent. These figures do not change any generator number or exclusion.

| pair | lift [95% CI] | n team-games |
|---|---|---|
| QB1 pass yds x R1 rec yds | 1.315 [1.277, 1.357] | 3,059 |
| QB1 2+ pass TD x R1 anytime TD | 1.501 [1.45, 1.56] | 3,059 |
| RB1 rush yds x team win, team favored 3+ | 1.117 [1.082, 1.153] | 1,362 |
| QB1 pass yds x game total over | 1.235 [1.2, 1.272] | 3,249 |
| R1 rec yds x game total under | 0.876 [0.84, 0.911] | 3,573 |
| RB1 rush yds x opp RB1 rush yds | 0.909 [0.851, 0.963] | 3,110 |
| RB1 rush yds x team pass attempts | 0.793 [0.757, 0.827] | 3,448 |
| QB1 pass yds x RB1 rush yds | 0.912 [0.873, 0.95] | 2,957 |
| RB1 rush yds x game total under | 0.956 [0.922, 0.989] | 3,451 |
| R1 rec yds x R1 receptions (same player) | 1.746 [1.694, 1.801] | 3,603 |

</details>

# Market report (free direct_lines board)

**SHADOW / RESEARCH ONLY - generator rules NOT adopted; projection_ready=false; no NFL cash until NFL-49 and NFL-56 pass; not a bet recommendation**
Generated 2026-12-12 11:24 PM ET

Files: pregame/direct_lines/2026_15_ATL_WAS.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_BAL_PIT.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_CHI_BUF.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_CIN_CAR.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_CLE_NYG.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_DAL_LA.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_DEN_LV.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_DET_MIN.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_IND_TEN.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_JAX_HOU.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_MIA_GB.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_NE_KC.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_NO_TB.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_NYJ_ARI.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_SEA_PHI.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_15_SF_LAC.json (pulled 2026-12-12T23:22:44+00:00 UTC)

No-vig fair odds computed for 335 two-way book markets (both sides; multiplicative + power), full table in the JSON. 2 one-sided quotes: fair unknown.

## Arbitrage flags (2), detection only

| game | market | line | side A (book, price, stake/100) | side B | implied sum | profit/100 |
|---|---|---|---|---|---|---|
| 2026_15_NE_KC | moneyline  | None | NE 0.0 fanduel 410 USD 23.37 | KC None williamhill_us -180 USD 76.63 | 0.83894 | USD 19.2 | LIKELY STALE/OUTLIER QUOTE |
| 2026_15_DET_MIN | moneyline  | None | DET 0.0 fanduel 118 USD 49.07 | MIN None williamhill_us 110 USD 50.93 | 0.93491 | USD 6.96 | LIKELY STALE/OUTLIER QUOTE |

## Cross-book mismatches (24; first 60)

| type | game | market | player | side | detail |
|---|---|---|---|---|---|
| line | 2026_15_ATL_WAS | total |  | over | gap 1.0 (thr 1.0): bet365 41.5 (-114), betrivers 41.5 (-109), draftkings 42.5 (-109), fanduel 41.5 (-115), williamhill_us 42.0 (-110) |
| line | 2026_15_ATL_WAS | total |  | under | gap 1.0 (thr 1.0): bet365 41.5 (-106), betrivers 41.5 (-112), draftkings 42.5 (-110), fanduel 41.5 (-105), williamhill_us 42.0 (-110) |
| line | 2026_15_CHI_BUF | total |  | over | gap 1.0 (thr 1.0): bet365 52.5 (-104), betrivers 51.5 (-104), draftkings 52.5 (-104), fanduel 52.5 (-105), williamhill_us 52.0 (-110) |
| line | 2026_15_CHI_BUF | total |  | under | gap 1.0 (thr 1.0): bet365 52.5 (-116), betrivers 51.5 (-118), draftkings 52.5 (-115), fanduel 52.5 (-115), williamhill_us 52.0 (-109) |
| line | 2026_15_CIN_CAR | total |  | over | gap 1.0 (thr 1.0): bet365 50.5 (-115), betrivers 50.5 (-118), draftkings 50.5 (-115), fanduel 51.5 (-110), williamhill_us 51.5 (-109) |
| line | 2026_15_CIN_CAR | total |  | under | gap 1.0 (thr 1.0): bet365 50.5 (-105), betrivers 50.5 (-104), draftkings 50.5 (-104), fanduel 51.5 (-110), williamhill_us 51.5 (-110) |
| line | 2026_15_CLE_NYG | total |  | over | gap 1.0 (thr 1.0): bet365 41.5 (-105), betrivers 41.5 (-108), draftkings 40.5 (-114), fanduel 41.5 (-105), williamhill_us 41.0 (-112) |
| line | 2026_15_CLE_NYG | total |  | under | gap 1.0 (thr 1.0): bet365 41.5 (-115), betrivers 41.5 (-113), draftkings 40.5 (-105), fanduel 41.5 (-115), williamhill_us 41.0 (-109) |
| line | 2026_15_DEN_LV | total |  | over | gap 1.0 (thr 1.0): bet365 43.5 (-105), betrivers 42.5 (-118), draftkings 43.5 (-110), fanduel 43.5 (100), williamhill_us 43.5 (-107) |
| line | 2026_15_DEN_LV | total |  | under | gap 1.0 (thr 1.0): bet365 43.5 (-115), betrivers 42.5 (-103), draftkings 43.5 (-110), fanduel 43.5 (-120), williamhill_us 43.5 (-113) |
| line | 2026_15_DET_MIN | spread |  | DET | gap 5.0 (thr 1.0): bet365 2.5 (-109), betrivers 2.5 (-110), draftkings 2.5 (-110), fanduel 1.5 (100), williamhill_us -2.5 (-110) |
| line | 2026_15_DET_MIN | spread |  | MIN | gap 5.0 (thr 1.0): bet365 -2.5 (-111), betrivers -2.5 (-110), draftkings -2.5 (-110), fanduel -1.5 (-120), williamhill_us 2.5 (-120) |
| line | 2026_15_IND_TEN | spread |  | IND | gap 1.0 (thr 1.0): bet365 2.5 (-110), betrivers 2.5 (-110), draftkings 2.5 (-110), fanduel 1.5 (-105), williamhill_us 2.5 (-107) |
| line | 2026_15_IND_TEN | spread |  | TEN | gap 1.0 (thr 1.0): bet365 -2.5 (-110), betrivers -2.5 (-110), draftkings -2.5 (-110), fanduel -1.5 (-115), williamhill_us -2.5 (-112) |
| line | 2026_15_NE_KC | total |  | over | gap 4.0 (thr 1.0): bet365 42.5 (-108), betrivers 41.5 (-114), draftkings 41.5 (-104), fanduel 41.5 (100), williamhill_us 45.5 (-115) |
| line | 2026_15_NE_KC | total |  | under | gap 4.0 (thr 1.0): bet365 42.5 (-112), betrivers 41.5 (-107), draftkings 41.5 (-115), fanduel 41.5 (-120), williamhill_us 45.5 (-115) |
| line | 2026_15_NE_KC | spread |  | NE | gap 6.5 (thr 1.0): bet365 9.5 (-108), betrivers 9.5 (-109), draftkings 8.5 (-110), fanduel 9.5 (100), williamhill_us 3.0 (-115) |
| line | 2026_15_NE_KC | spread |  | KC | gap 6.5 (thr 1.0): bet365 -9.5 (-112), betrivers -9.5 (-112), draftkings -8.5 (-109), fanduel -9.5 (-120), williamhill_us -3.0 (-115) |
| line | 2026_15_SEA_PHI | spread |  | SEA | gap 1.0 (thr 1.0): bet365 -7.5 (-107), betrivers -8.0 (-108), draftkings -7.0 (-111), fanduel -7.5 (-110), williamhill_us -7.5 (-108) |
| line | 2026_15_SEA_PHI | spread |  | PHI | gap 1.0 (thr 1.0): bet365 7.5 (-113), betrivers 8.0 (-113), draftkings 7.0 (-108), fanduel 7.5 (-110), williamhill_us 7.5 (-112) |
| novig | 2026_15_DET_MIN | moneyline |  | DET | williamhill_us fair 0.55056 vs others 0.44856 at None (+0.102) |
| novig | 2026_15_DET_MIN | moneyline |  | MIN | williamhill_us fair 0.44944 vs others 0.55144 at None (-0.102) |
| novig | 2026_15_NE_KC | moneyline |  | KC | williamhill_us fair 0.60674 vs others 0.80882 at None (-0.202) |
| novig | 2026_15_NE_KC | moneyline |  | NE | williamhill_us fair 0.39326 vs others 0.19118 at None (+0.202) |
