# November 29 Week 12 early finals (17:26 ET audit)
ESPN summary drives and box scores via scripts/live_week12_early_monitor.py; all six state=post. Frozen dashboard baseline, not injury-adjusted replay. Raw MAE includes stale roster and identity errors.
|Game|Final away-home|Plays|Reception MAE|Receiving yards MAE|Rushing yards MAE|ESPN event|
|---|---|---:|---:|---:|---:|---|
|NO-CIN|9-19|182|1.82|22.07|20.17|401873087|
|NYG-IND|34-30|178|1.38|25.53|23.68|401873088|
|NYJ-MIA|23-12|190|1.36|17.07|15.54||
|ATL-MIN|14-28|174|1.36|15.68|26.97||
|TEN-JAX|20-37|179|1.59|16.80|12.85||
|BAL-HOU|23-26|202|1.61|23.72|15.96||
## Major player errors (baseline -> actual)
NO-CIN: Chase receiving 87.4 -> 15; Olave 63 -> 129; Higgins inactive 57.7 -> 0 (roster error). Unmatched producers Iosivas 51 receiving, Estime 21 rushing (possible accent/name mismatch).
NYG-IND: Fields receiving 26.6 -> 140; Taylor rushing 68.4 -> 133; Gould receiving 16.3 -> 61. Unmatched Gipson 49 rushing.
NYJ-MIA: Gordon receiving 11.5 -> 48; Mason Taylor 20.5 -> 50; Hall rushing 52 -> 23.
ATL-MIN: Bijan rushing 87.7 -> 151; Hockenson receiving 39 -> 73.
TEN-JAX: Tate receiving 49.8 -> 141; Strange 31.4 -> 58; Cameron 37.5 -> 58; Rodriguez rushing 55.4 -> 38 despite three short TDs.
BAL-HOU: Flowers receiving 61.9 -> 110; Marvin Harrison Jr. 27.1 -> 63. Unmatched Walker 57, Hibner 37, Klein 29 receiving.
## Market audit
Each game has 42 recorded quotes, 14 each moneyline/spread/total, observed 2026-11-28T15:01:01Z. No player prop quotes in this capture; no player prop settlement or CLV can be claimed. Neither opening nor closing verified.
## Follow-up
Separate roster errors, name matching, opportunity and efficiency errors; validate explosive tails and inside-five roles on held-out games. Full machine-readable files generated locally but direct git push failed; this summary is persisted through GitHub connector.
