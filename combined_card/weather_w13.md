Weather is NOT in the engines yet: sim_v7 only raises a weather flag; it does not change volume or efficiency. So the
numbers above do not account for it.

What history says (2,000 team-games, 2018/2020/2022/2026, compared with each team's own average that season;
`python -m combined_card.weather_check`):

| Game-time weather | Team-games | Pass yards | Rush yards |
|---|---:|---|---|
| Rain, wind under 15 | 102 | -13% (CI -19 to -8) | +5% (CI -3 to +14) |
| Wind 15+ and rain | 14 | -17% (CI -35 to 0) | +12% (CI -18 to +43) |
| Wind 15+, dry | 98 | -3% (CI -9 to +2) | +1% (CI -8 to +10) |

So rain cuts passing; it does not cut RB rushing (if anything rushing ticks up as teams run more). Wind alone did
little. This is actual game weather, not forecasts, and it does not test whether lines already moved for it.

Today's forecasts (NWS, pulled 12-05): rain and wind at CIN@CLE (97% rain, wind to 22), WAS@TEN (93%, 20),
JAX@CHI (100%, 15), HOU@PIT (88%, 16); MIA@DEN near freezing with 54% precipitation. DET@ATL is under a roof.
Read for those games: lean away from receiver and QB yardage overs, not from RB rushing.
