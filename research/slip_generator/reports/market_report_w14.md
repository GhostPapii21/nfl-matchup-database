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

Files: pregame/direct_lines/2026_14_ATL_CLE.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_BUF_GB.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_CHI_MIA.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_DEN_NYJ.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_HOU_WAS.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_IND_PHI.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_KC_CIN.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_LAC_LV.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_LA_SF.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_MIN_NE.json (pulled 2026-12-11T06:54:42+00:00 UTC), pregame/direct_lines/2026_14_NO_CAR.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_NYG_SEA.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_PIT_JAX.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_TB_BAL.json (pulled 2026-12-12T23:22:44+00:00 UTC), pregame/direct_lines/2026_14_TEN_DET.json (pulled 2026-12-12T23:22:44+00:00 UTC)

No-vig fair odds computed for 6835 two-way book markets (both sides; multiplicative + power), full table in the JSON. 5347 one-sided quotes: fair unknown.

## Arbitrage flags (2), detection only

| game | market | line | side A (book, price, stake/100) | side B | implied sum | profit/100 |
|---|---|---|---|---|---|---|
| 2026_14_ATL_CLE | receptions Drake London | 4.5 | over 4.5 bovada 110 USD 48.78 | under 4.5 fanatics 100 USD 51.22 | 0.97619 | USD 2.44 |
| 2026_14_CHI_MIA | receptions Jaylen Wright | 1.5 | over 1.5 betmgm -110 USD 53.31 | under 1.5 fanduel 118 USD 46.69 | 0.98253 | USD 1.78 |

## Cross-book mismatches (333; first 60)

| type | game | market | player | side | detail |
|---|---|---|---|---|---|
| line | 2026_14_ATL_CLE | receptions | harold fannin | over | gap 1.0 (thr 1.0): betmgm 4.5 (150), betonlineag 3.5 (-123), bovada 3.5 (-130), caesars 3.5 (-120), draftkings 3.5 (-128), fanduel 3.5 (-122) |
| line | 2026_14_ATL_CLE | receptions | harold fannin | under | gap 1.0 (thr 1.0): betmgm 4.5 (-210), betonlineag 3.5 (-104), bovada 3.5 (100), caesars 3.5 (-110), draftkings 3.5 (100), fanduel 3.5 (-108) |
| line | 2026_14_ATL_CLE | receiving_yards | harold fannin | over | gap 11.0 (thr 5.0): betmgm 39.5 (-125), betonlineag 40.5 (-114), betrivers 39.5 (-118), bovada 50.5 (145), caesars 40.5 (-114), circasports 40.5 (-110), draftkings 40.5 (-110), fanduel 40.5 (-113) |
| line | 2026_14_ATL_CLE | receiving_yards | harold fannin | under | gap 11.0 (thr 5.0): betmgm 39.5 (-105), betonlineag 40.5 (-114), betrivers 39.5 (-112), bovada 50.5 (-190), caesars 40.5 (-115), circasports 40.5 (-110), draftkings 40.5 (-114), fanduel 40.5 (-113) |
| line | 2026_14_ATL_CLE | receiving_yards | drake london | over | gap 10.0 (thr 5.0): betmgm 55.5 (-115), betonlineag 55.5 (-123), betrivers 54.5 (-118), bovada 64.5 (135), caesars 55.5 (-114), circasports 56.5 (-110), draftkings 54.5 (-114), fanduel 56.5 (-113) |
| line | 2026_14_ATL_CLE | receiving_yards | drake london | under | gap 10.0 (thr 5.0): betmgm 55.5 (-115), betonlineag 55.5 (-104), betrivers 54.5 (-112), bovada 64.5 (-180), caesars 55.5 (-115), circasports 56.5 (-110), draftkings 54.5 (-110), fanduel 56.5 (-113) |
| line | 2026_14_ATL_CLE | receptions | bijan robinson | over | gap 2.0 (thr 1.0): betmgm 3.5 (-145), betonlineag 3.5 (-130), bovada 3.5 (-135), caesars 3.5 (-127), draftkings 3.5 (-134), fanduel 1.5 (-1100) |
| line | 2026_14_ATL_CLE | receiving_yards | denzel boston | over | gap 10.0 (thr 5.0): betmgm 32.5 (-115), betonlineag 30.5 (-125), betrivers 31.5 (-122), bovada 40.5 (160), caesars 32.5 (-113), circasports 32.5 (-110), draftkings 30.5 (-109), fanatics 30.5 (-125), fanduel 33.5 (-113) |
| line | 2026_14_ATL_CLE | receiving_yards | denzel boston | under | gap 10.0 (thr 5.0): betmgm 32.5 (-115), betonlineag 30.5 (-103), betrivers 31.5 (-108), bovada 40.5 (-215), caesars 32.5 (-117), circasports 32.5 (-110), draftkings 30.5 (-115), fanatics 30.5 (-105), fanduel 33.5 (-113) |
| line | 2026_14_ATL_CLE | receptions | kc concepcion | over | gap 2.0 (thr 1.0): betmgm 3.5 (-111), betonlineag 3.5 (-116), bovada 3.5 (-120), caesars 3.5 (-115), draftkings 3.5 (-115), fanduel 1.5 (-850) |
| line | 2026_14_ATL_CLE | receiving_yards | kc concepcion | over | gap 10.0 (thr 5.0): betmgm 34.5 (-115), betonlineag 34.5 (-114), betrivers 34.5 (-115), bovada 43.5 (145), caesars 34.5 (-117), circasports 34.5 (-110), draftkings 33.5 (-115), fanduel 34.5 (-113) |
| line | 2026_14_ATL_CLE | receiving_yards | kc concepcion | under | gap 10.0 (thr 5.0): betmgm 34.5 (-115), betonlineag 34.5 (-114), betrivers 34.5 (-114), bovada 43.5 (-190), caesars 34.5 (-112), circasports 34.5 (-110), draftkings 33.5 (-109), fanduel 34.5 (-113) |
| line | 2026_14_ATL_CLE | rushing_yards | raheim sanders | over | gap 10.0 (thr 5.0): betmgm 28.5 (-120), betonlineag 29.5 (-114), betrivers 28.5 (-122), bovada 38.5 (175), caesars 29.5 (-121), draftkings 28.5 (-113), fanduel 29.5 (-113) |
| line | 2026_14_ATL_CLE | rushing_yards | raheim sanders | under | gap 10.0 (thr 5.0): betmgm 28.5 (-111), betonlineag 29.5 (-114), betrivers 28.5 (-108), bovada 38.5 (-240), caesars 29.5 (-111), draftkings 28.5 (-111), fanduel 29.5 (-113) |
| line | 2026_14_ATL_CLE | rushing_yards | dylan sampson | over | gap 13.0 (thr 5.0): betmgm 46.5 (-115), betonlineag 48.5 (-114), betrivers 48.5 (-124), bovada 57.5 (155), caesars 48.5 (-115), circasports 48.5 (-110), draftkings 47.5 (-112), fanduel 44.5 (-113) |
| line | 2026_14_ATL_CLE | rushing_yards | dylan sampson | under | gap 13.0 (thr 5.0): betmgm 46.5 (-115), betonlineag 48.5 (-114), betrivers 48.5 (-107), bovada 57.5 (-210), caesars 48.5 (-114), circasports 48.5 (-110), draftkings 47.5 (-112), fanduel 44.5 (-113) |
| line | 2026_14_ATL_CLE | rushing_yards | bijan robinson | over | gap 21.0 (thr 5.0): betmgm 88.5 (-115), betonlineag 89.5 (-114), betrivers 87.5 (-112), bovada 108.5 (200), caesars 88.5 (-113), circasports 89.5 (-110), draftkings 88.5 (-111), fanduel 89.5 (-113) |
| line | 2026_14_ATL_CLE | rushing_yards | bijan robinson | under | gap 21.0 (thr 5.0): betmgm 88.5 (-115), betonlineag 89.5 (-114), betrivers 87.5 (-118), bovada 108.5 (-275), caesars 88.5 (-115), circasports 89.5 (-110), draftkings 88.5 (-113), fanduel 89.5 (-113) |
| line | 2026_14_BUF_GB | receiving_yards | tucker kraft | over | gap 10.0 (thr 5.0): betmgm 34.5 (-105), betonlineag 32.5 (-114), betrivers 33.5 (-120), bovada 42.5 (150), caesars 32.5 (-115), circasports 32.5 (-110), draftkings 32.5 (-110), fanduel 32.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | tucker kraft | under | gap 10.0 (thr 5.0): betmgm 34.5 (-125), betonlineag 32.5 (-114), betrivers 33.5 (-112), bovada 42.5 (-200), caesars 32.5 (-113), circasports 32.5 (-110), draftkings 32.5 (-114), fanduel 32.5 (-114) |
| line | 2026_14_BUF_GB | receptions | khalil shakir | over | gap 2.0 (thr 1.0): betmgm 3.5 (-145), betonlineag 3.5 (-132), bovada 3.5 (-135), caesars 3.5 (-130), draftkings 3.5 (-134), fanduel 1.5 (-1400) |
| line | 2026_14_BUF_GB | receptions | savion williams | over | gap 1.0 (thr 1.0): betmgm 1.5 (-135), betonlineag 1.5 (-123), bovada 1.5 (-120), caesars 1.5 (-124), draftkings 1.5 (-118), fanduel 0.5 (-600) |
| line | 2026_14_BUF_GB | receptions | dawson knox | over | gap 1.0 (thr 1.0): betmgm 1.5 (100), betonlineag 1.5 (104), bovada 1.5 (115), caesars 1.5 (105), draftkings 1.5 (115), fanduel 0.5 (-550) |
| line | 2026_14_BUF_GB | receiving_yards | matthew golden | over | gap 13.0 (thr 5.0): betmgm 73.5 (-115), betonlineag 73.5 (-112), betrivers 75.5 (-115), bovada 83.5 (130), caesars 71.5 (-113), circasports 71.5 (-110), draftkings 73.5 (-110), fanduel 70.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | matthew golden | under | gap 13.0 (thr 5.0): betmgm 73.5 (-115), betonlineag 73.5 (-115), betrivers 75.5 (-115), bovada 83.5 (-170), caesars 71.5 (-117), circasports 71.5 (-110), draftkings 73.5 (-114), fanduel 70.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | dalton kincaid | over | gap 12.0 (thr 5.0): betmgm 35.5 (-115), betonlineag 37.5 (-118), betrivers 37.5 (-114), bovada 47.5 (150), caesars 38.5 (-115), circasports 38.5 (-110), draftkings 37.5 (-113), fanduel 38.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | dalton kincaid | under | gap 12.0 (thr 5.0): betmgm 35.5 (-115), betonlineag 37.5 (-110), betrivers 37.5 (-117), bovada 47.5 (-200), caesars 38.5 (-113), circasports 38.5 (-110), draftkings 37.5 (-111), fanduel 38.5 (-114) |
| line | 2026_14_BUF_GB | receptions | tucker kraft | over | gap 2.0 (thr 1.0): betmgm 3.5 (-105), betonlineag 3.5 (102), bovada 3.5 (100), caesars 3.5 (104), draftkings 3.5 (101), fanduel 1.5 (-750) |
| line | 2026_14_BUF_GB | receptions | christian watson | over | gap 2.0 (thr 1.0): betmgm 4.5 (-120), betonlineag 4.5 (-116), bovada 4.5 (-120), caesars 4.5 (-112), draftkings 4.5 (-116), fanduel 2.5 (-700) |
| line | 2026_14_BUF_GB | receiving_yards | christian watson | over | gap 11.0 (thr 5.0): betmgm 73.5 (-115), betonlineag 73.5 (-114), betrivers 74.5 (-117), bovada 83.5 (130), caesars 73.5 (-113), circasports 72.5 (-110), draftkings 73.5 (-112), fanduel 72.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | christian watson | under | gap 11.0 (thr 5.0): betmgm 73.5 (-115), betonlineag 73.5 (-114), betrivers 74.5 (-114), bovada 83.5 (-170), caesars 73.5 (-117), circasports 72.5 (-110), draftkings 73.5 (-112), fanduel 72.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | khalil shakir | over | gap 15.0 (thr 5.0): betmgm 39.5 (-115), betonlineag 40.5 (-114), betrivers 41.5 (-113), bovada 54.5 (140), caesars 41.5 (-115), circasports 41.5 (-110), draftkings 44.5 (-110), fanduel 41.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | khalil shakir | under | gap 15.0 (thr 5.0): betmgm 39.5 (-115), betonlineag 40.5 (-114), betrivers 41.5 (-118), bovada 54.5 (-185), caesars 41.5 (-113), circasports 41.5 (-110), draftkings 44.5 (-114), fanduel 41.5 (-114) |
| line | 2026_14_BUF_GB | receptions | ty johnson | over | gap 1.0 (thr 1.0): betmgm 1.5 (-200), betonlineag 2.5 (146), bovada 1.5 (-185), caesars 2.5 (143), draftkings 1.5 (-181), fanduel 2.5 (148) |
| line | 2026_14_BUF_GB | receptions | ty johnson | under | gap 1.0 (thr 1.0): betmgm 1.5 (145), betonlineag 2.5 (-192), bovada 1.5 (140), caesars 2.5 (-190), draftkings 1.5 (141), fanduel 2.5 (-200) |
| line | 2026_14_BUF_GB | receptions | josh jacobs | over | gap 2.0 (thr 1.0): betmgm 2.5 (-200), betonlineag 3.5 (125), bovada 3.5 (125), caesars 3.5 (120), draftkings 3.5 (125), fanduel 1.5 (-580) |
| line | 2026_14_BUF_GB | receptions | josh jacobs | under | gap 1.0 (thr 1.0): betmgm 2.5 (145), betonlineag 3.5 (-164), bovada 3.5 (-165), caesars 3.5 (-150), draftkings 3.5 (-160), fanduel 3.5 (-160) |
| line | 2026_14_BUF_GB | receiving_yards | dj moore | over | gap 11.0 (thr 5.0): betmgm 50.5 (-115), betonlineag 50.5 (-116), betrivers 49.5 (-114), bovada 60.5 (130), caesars 51.5 (-114), circasports 50.5 (-110), draftkings 50.5 (-115), fanatics 50.5 (-110), fanduel 51.5 (-114) |
| line | 2026_14_BUF_GB | receiving_yards | dj moore | under | gap 11.0 (thr 5.0): betmgm 50.5 (-115), betonlineag 50.5 (-111), betrivers 49.5 (-117), bovada 60.5 (-170), caesars 51.5 (-115), circasports 50.5 (-110), draftkings 50.5 (-109), fanatics 50.5 (-120), fanduel 51.5 (-114) |
| line | 2026_14_BUF_GB | rushing_yards | josh jacobs | over | gap 11.0 (thr 5.0): betmgm 56.5 (-110), betonlineag 55.5 (-122), betrivers 55.5 (-114), bovada 65.5 (150), caesars 55.5 (-115), draftkings 55.5 (-114), fanduel 54.5 (-114) |
| line | 2026_14_BUF_GB | rushing_yards | josh jacobs | under | gap 11.0 (thr 5.0): betmgm 56.5 (-120), betonlineag 55.5 (-106), betrivers 55.5 (-117), bovada 65.5 (-200), caesars 55.5 (-113), draftkings 55.5 (-110), fanduel 54.5 (-114) |
| line | 2026_14_BUF_GB | rushing_yards | james cook | over | gap 23.0 (thr 5.0): betmgm 95.5 (-105), betonlineag 93.5 (-114), betrivers 94.5 (-118), bovada 116.5 (190), caesars 94.5 (-118), circasports 93.5 (-110), draftkings 96.5 (-111), fanatics 95.5 (-125), fanduel 93.5 (-114) |
| line | 2026_14_BUF_GB | rushing_yards | james cook | under | gap 23.0 (thr 5.0): betmgm 95.5 (-125), betonlineag 93.5 (-114), betrivers 94.5 (-113), bovada 116.5 (-260), caesars 94.5 (-112), circasports 93.5 (-110), draftkings 96.5 (-113), fanatics 95.5 (-105), fanduel 93.5 (-114) |
| line | 2026_14_CHI_MIA | spread |  | CHI | gap 1.0 (thr 1.0): bet365 -16.5 (-120), betmgm -17.0 (-108), betrivers -16.5 (-115), draftkings -17.5 (-102), fanduel -16.5 (-115), williamhill_us -16.5 (-120) |
| line | 2026_14_CHI_MIA | spread |  | MIA | gap 1.0 (thr 1.0): bet365 16.5 (100), betmgm 17.0 (-110), betrivers 16.5 (-106), draftkings 17.5 (-118), fanduel 16.5 (-105), williamhill_us 16.5 (100) |
| line | 2026_14_CHI_MIA | receiving_yards | rome odunze | over | gap 11.0 (thr 5.0): betmgm 51.5 (-115), betonlineag 51.5 (-112), betrivers 53.5 (-115), bovada 62.5 (135), caesars 52.5 (-113), circasports 51.5 (-110), draftkings 52.5 (-114), fanduel 51.5 (-113) |
| line | 2026_14_CHI_MIA | receiving_yards | rome odunze | under | gap 11.0 (thr 5.0): betmgm 51.5 (-115), betonlineag 51.5 (-115), betrivers 53.5 (-115), bovada 62.5 (-180), caesars 52.5 (-115), circasports 51.5 (-110), draftkings 52.5 (-110), fanduel 51.5 (-113) |
| line | 2026_14_CHI_MIA | receptions | stephen carlson | over | gap 1.0 (thr 1.0): betmgm 1.5 (-105), betonlineag 1.5 (-114), bovada 1.5 (-120), caesars 1.5 (-110), draftkings 1.5 (-115), fanduel 0.5 (-550) |
| line | 2026_14_CHI_MIA | receptions | luther burden | over | gap 2.0 (thr 1.0): betmgm 4.5 (-125), betonlineag 4.5 (-118), bovada 4.5 (-125), caesars 4.5 (-115), draftkings 4.5 (-124), fanduel 2.5 (-670) |
| line | 2026_14_CHI_MIA | receptions | rome odunze | over | gap 2.0 (thr 1.0): betmgm 3.5 (-140), betonlineag 3.5 (-133), bovada 3.5 (-135), caesars 3.5 (-129), draftkings 3.5 (-132), fanduel 1.5 (-1450) |
| line | 2026_14_CHI_MIA | receptions | jaylen wright | over | gap 1.0 (thr 1.0): betmgm 1.5 (-110), betonlineag 1.5 (-114), bovada 1.5 (-120), caesars 1.5 (-112), draftkings 1.5 (-120), fanduel 0.5 (-750) |
| line | 2026_14_CHI_MIA | receptions | kyle monangai | over | gap 1.0 (thr 1.0): betonlineag 1.5 (178), bovada 1.5 (160), caesars 1.5 (173), draftkings 1.5 (161), fanduel 0.5 (-250) |
| line | 2026_14_CHI_MIA | receptions | greg dulcich | over | gap 1.0 (thr 1.0): caesars 2.5 (-157), fanduel 1.5 (-490) |
| line | 2026_14_CHI_MIA | receiving_yards | luther burden | over | gap 13.0 (thr 5.0): betmgm 56.5 (-115), betonlineag 56.5 (-112), betrivers 57.5 (-113), bovada 68.5 (135), caesars 57.5 (-112), circasports 55.5 (-110), draftkings 58.5 (-111), fanatics 55.5 (-125), fanduel 56.5 (-113) |
| line | 2026_14_CHI_MIA | receiving_yards | luther burden | under | gap 13.0 (thr 5.0): betmgm 56.5 (-115), betonlineag 56.5 (-115), betrivers 57.5 (-118), bovada 68.5 (-180), caesars 57.5 (-117), circasports 55.5 (-110), draftkings 58.5 (-113), fanatics 55.5 (-105), fanduel 56.5 (-113) |
| line | 2026_14_CHI_MIA | receptions | kevin coleman | over | gap 1.0 (thr 1.0): caesars 1.5 (-157), fanduel 0.5 (-600) |
| line | 2026_14_CHI_MIA | receiving_yards | caleb douglas | over | gap 6.0 (thr 5.0): caesars 56.5 (-113), fanduel 50.5 (-113) |
| line | 2026_14_CHI_MIA | receiving_yards | caleb douglas | under | gap 6.0 (thr 5.0): caesars 56.5 (-115), fanduel 50.5 (-113) |
| line | 2026_14_CHI_MIA | rushing_yards | jaylen wright | over | gap 11.0 (thr 5.0): betmgm 28.5 (-115), betonlineag 27.5 (-110), betrivers 27.5 (-120), bovada 37.5 (180), caesars 27.5 (-110), circasports 26.5 (-110), draftkings 27.5 (-113), fanduel 28.5 (-113) |
| line | 2026_14_CHI_MIA | rushing_yards | jaylen wright | under | gap 11.0 (thr 5.0): betmgm 28.5 (-115), betonlineag 27.5 (-118), betrivers 27.5 (-112), bovada 37.5 (-245), caesars 27.5 (-118), circasports 26.5 (-110), draftkings 27.5 (-111), fanduel 28.5 (-113) |
