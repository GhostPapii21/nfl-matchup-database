# Opportunity check backtest (2024, 2025, 2026, weeks 5+)

Every projection uses only earlier weeks. Brier score: lower is better; the baseline is the player's own hit rate in his previous games.

## Pass catchers: 6806 player-games, average yardage miss 20.24 yards

| Stat | Line | Hit rate | Avg predicted | Brier (simulation) | Brier (own history) |
| --- | --- | --- | --- | --- | --- |
| yards | 40+ | 30.5% | 27.6% | 0.1637 | 0.1721 |
| yards | 60+ | 16.9% | 15.1% | 0.1127 | 0.1182 |
| yards | 70+ | 12.4% | 11.2% | 0.0898 | 0.0962 |
| yards | 80+ | 9.2% | 8.2% | 0.0715 | 0.0774 |
| yards | 90+ | 6.7% | 6.1% | 0.0546 | 0.0597 |
| yards | 100+ | 4.4% | 4.5% | 0.0383 | 0.0439 |
| receptions | 4+ | 31.5% | 29.4% | 0.1649 | 0.1738 |
| receptions | 6+ | 13.1% | 12.1% | 0.0925 | 0.0979 |

Calibration (when the simulation said this, it happened this often):

- yards 40+: [0.0, 0.1) said 6%, hit 7% (n=1633), [0.1, 0.2) said 15%, hit 16% (n=1495), [0.2, 0.3) said 25%, hit 28% (n=1066), [0.3, 0.4) said 35%, hit 39% (n=819), [0.4, 0.5) said 45%, hit 48% (n=636), [0.5, 0.6) said 55%, hit 60% (n=499), [0.6, 0.7) said 65%, hit 72% (n=365), [0.7, 0.8) said 74%, hit 83% (n=233), [0.8, 0.9) said 84%, hit 80% (n=60)
- yards 60+: [0.0, 0.1) said 4%, hit 4% (n=3546), [0.1, 0.2) said 14%, hit 16% (n=1341), [0.2, 0.3) said 25%, hit 28% (n=766), [0.3, 0.4) said 34%, hit 40% (n=508), [0.4, 0.5) said 45%, hit 49% (n=342), [0.5, 0.6) said 55%, hit 60% (n=206), [0.6, 0.7) said 64%, hit 64% (n=74), [0.7, 0.8) said 74%, hit 61% (n=23)
- yards 70+: [0.0, 0.1) said 3%, hit 4% (n=4298), [0.1, 0.2) said 14%, hit 17% (n=1167), [0.2, 0.3) said 25%, hit 28% (n=632), [0.3, 0.4) said 35%, hit 39% (n=372), [0.4, 0.5) said 45%, hit 48% (n=221), [0.5, 0.6) said 54%, hit 51% (n=88), [0.6, 0.7) said 65%, hit 64% (n=25), [0.7, 0.8) said 70%, hit 67% (n=3)
- yards 80+: [0.0, 0.1) said 3%, hit 3% (n=4906), [0.1, 0.2) said 14%, hit 17% (n=998), [0.2, 0.3) said 24%, hit 29% (n=491), [0.3, 0.4) said 35%, hit 33% (n=258), [0.4, 0.5) said 44%, hit 42% (n=114), [0.5, 0.6) said 54%, hit 47% (n=30), [0.6, 0.7) said 62%, hit 56% (n=9)
- yards 90+: [0.0, 0.1) said 2%, hit 3% (n=5408), [0.1, 0.2) said 14%, hit 18% (n=824), [0.2, 0.3) said 24%, hit 26% (n=348), [0.3, 0.4) said 34%, hit 31% (n=165), [0.4, 0.5) said 44%, hit 33% (n=46), [0.5, 0.6) said 54%, hit 53% (n=15)
- yards 100+: [0.0, 0.1) said 2%, hit 2% (n=5792), [0.1, 0.2) said 14%, hit 16% (n=667), [0.2, 0.3) said 24%, hit 18% (n=245), [0.3, 0.4) said 34%, hit 29% (n=77), [0.4, 0.5) said 44%, hit 32% (n=22), [0.5, 0.6) said 51%, hit 67% (n=3)
- receptions 4+: [0.0, 0.1) said 6%, hit 6% (n=1561), [0.1, 0.2) said 15%, hit 17% (n=1314), [0.2, 0.3) said 25%, hit 25% (n=1067), [0.3, 0.4) said 35%, hit 36% (n=862), [0.4, 0.5) said 45%, hit 49% (n=673), [0.5, 0.6) said 55%, hit 60% (n=550), [0.6, 0.7) said 65%, hit 68% (n=392), [0.7, 0.8) said 75%, hit 79% (n=268), [0.8, 0.9) said 84%, hit 90% (n=113), [0.9, 1.0) said 92%, hit 50% (n=6)
- receptions 6+: [0.0, 0.1) said 3%, hit 4% (n=4128), [0.1, 0.2) said 15%, hit 16% (n=1193), [0.2, 0.3) said 24%, hit 26% (n=676), [0.3, 0.4) said 35%, hit 35% (n=389), [0.4, 0.5) said 45%, hit 47% (n=222), [0.5, 0.6) said 54%, hit 60% (n=134), [0.6, 0.7) said 63%, hit 67% (n=55), [0.7, 0.8) said 74%, hit 62% (n=8), [0.8, 0.9) said 81%, hit 0% (n=1)

## Running backs: 2003 player-games, average yardage miss 24.15 yards

| Stat | Line | Hit rate | Avg predicted | Brier (simulation) | Brier (own history) |
| --- | --- | --- | --- | --- | --- |
| yards | 50+ | 37.0% | 34.3% | 0.1726 | 0.1849 |
| yards | 70+ | 22.7% | 20.2% | 0.1439 | 0.1486 |
| yards | 80+ | 17.3% | 15.3% | 0.1197 | 0.1257 |
| yards | 90+ | 13.1% | 11.5% | 0.0984 | 0.1034 |
| yards | 100+ | 10.2% | 8.5% | 0.0813 | 0.0869 |
| carries | 12+ | 40.3% | 35.3% | 0.1596 | 0.1671 |
| carries | 15+ | 26.3% | 23.2% | 0.1457 | 0.1511 |

Calibration (when the simulation said this, it happened this often):

- yards 50+: [0.0, 0.1) said 6%, hit 8% (n=416), [0.1, 0.2) said 14%, hit 16% (n=362), [0.2, 0.3) said 25%, hit 26% (n=249), [0.3, 0.4) said 35%, hit 39% (n=174), [0.4, 0.5) said 45%, hit 56% (n=187), [0.5, 0.6) said 55%, hit 62% (n=219), [0.6, 0.7) said 65%, hit 65% (n=208), [0.7, 0.8) said 75%, hit 72% (n=119), [0.8, 0.9) said 85%, hit 86% (n=62), [0.9, 1.0) said 93%, hit 100% (n=7)
- yards 70+: [0.0, 0.1) said 4%, hit 7% (n=847), [0.1, 0.2) said 14%, hit 16% (n=333), [0.2, 0.3) said 25%, hit 28% (n=236), [0.3, 0.4) said 35%, hit 43% (n=259), [0.4, 0.5) said 44%, hit 40% (n=165), [0.5, 0.6) said 54%, hit 55% (n=91), [0.6, 0.7) said 63%, hit 67% (n=43), [0.7, 0.8) said 74%, hit 68% (n=25), [0.8, 0.9) said 84%, hit 67% (n=3), [0.9, 1.0) said 92%, hit 100% (n=1)
- yards 80+: [0.0, 0.1) said 4%, hit 5% (n=1028), [0.1, 0.2) said 15%, hit 17% (n=331), [0.2, 0.3) said 25%, hit 31% (n=300), [0.3, 0.4) said 34%, hit 32% (n=179), [0.4, 0.5) said 44%, hit 48% (n=96), [0.5, 0.6) said 54%, hit 57% (n=40), [0.6, 0.7) said 65%, hit 60% (n=25), [0.7, 0.8) said 75%, hit 100% (n=2), [0.8, 0.9) said 84%, hit 50% (n=2)
- yards 90+: [0.0, 0.1) said 3%, hit 4% (n=1189), [0.1, 0.2) said 15%, hit 16% (n=371), [0.2, 0.3) said 24%, hit 28% (n=254), [0.3, 0.4) said 34%, hit 38% (n=118), [0.4, 0.5) said 44%, hit 39% (n=41), [0.5, 0.6) said 54%, hit 52% (n=23), [0.6, 0.7) said 63%, hit 80% (n=5), [0.7, 0.8) said 74%, hit 0% (n=1), [0.8, 0.9) said 81%, hit 100% (n=1)
- yards 100+: [0.0, 0.1) said 3%, hit 4% (n=1351), [0.1, 0.2) said 14%, hit 17% (n=394), [0.2, 0.3) said 24%, hit 25% (n=167), [0.3, 0.4) said 34%, hit 34% (n=56), [0.4, 0.5) said 45%, hit 50% (n=28), [0.5, 0.6) said 54%, hit 60% (n=5), [0.6, 0.7) said 66%, hit 0% (n=1), [0.7, 0.8) said 74%, hit 100% (n=1)
- carries 12+: [0.0, 0.1) said 4%, hit 8% (n=561), [0.1, 0.2) said 14%, hit 18% (n=261), [0.2, 0.3) said 25%, hit 22% (n=179), [0.3, 0.4) said 35%, hit 42% (n=138), [0.4, 0.5) said 46%, hit 55% (n=160), [0.5, 0.6) said 55%, hit 68% (n=183), [0.6, 0.7) said 65%, hit 74% (n=207), [0.7, 0.8) said 75%, hit 75% (n=191), [0.8, 0.9) said 84%, hit 86% (n=111), [0.9, 1.0) said 92%, hit 92% (n=12)
- carries 15+: [0.0, 0.1) said 3%, hit 5% (n=842), [0.1, 0.2) said 15%, hit 17% (n=248), [0.2, 0.3) said 25%, hit 30% (n=192), [0.3, 0.4) said 35%, hit 39% (n=203), [0.4, 0.5) said 45%, hit 53% (n=190), [0.5, 0.6) said 55%, hit 58% (n=175), [0.6, 0.7) said 65%, hit 66% (n=107), [0.7, 0.8) said 73%, hit 68% (n=38), [0.8, 0.9) said 83%, hit 62% (n=8)

