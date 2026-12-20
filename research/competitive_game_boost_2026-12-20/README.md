# Do close, high-scoring games boost mid-tier receivers? (Rico, 12-20)

Rico's read after CHI 28 @ BUF 34 (FanDuel spread 3.5, total 55.5): receivers who normally get 40-50 yards got boosted because the game was competitive. Raymond had 46, Burden 92 and Odunze 102.

Data: nflverse play-by-play 2018-2026 wk14, regular season. Baseline = the receiver's season-to-date average before that game (4+ prior games). Dev 2018-23, held out 2024-26.
Mid tier = baseline 35-55 yards. Scripts: `pregame_postgame.py`, `halftime.py`.

| question | mid-tier result | verdict |
|---|---|---|
| After the fact: game ended within 8 and 50+ total points | +5.8 yds vs avg (dev), +7.9 (held-out); 30-33% beat their avg by 20+ vs 20% in other games | **True** |
| Is it special to mid-tier? (close+high minus other, all seasons) | 15-35: +4.8, 35-55: +10.2, 55-75: +13.3, 75+: +19.6 | No: every tier gets boosted, stars the most |
| Before the game: spread 3.5 or less and total 47+ | -1.6 (dev), -0.8 (held-out), same as other games; flag adds +0.5 (se 1.4) after the team implied total | **Not predictive** |
| Only 28% of games that look close and high-scoring pregame actually end that way (18% for other games) | | why the pregame read fails |
| Live: halftime within 7 and 24+ points, 2nd-half yards vs own 2nd-half avg | +0.6 vs -1.5 (dev), +0.9 vs -1.4 (held-out) | Real but tiny (~2 yards) |

Bottom line: Rico describes what happened in a shootout correctly. You can't see it from the pregame spread and total, so it can't move a pregame read. At halftime it is worth about 2 yards, which is too small to change a rung.
