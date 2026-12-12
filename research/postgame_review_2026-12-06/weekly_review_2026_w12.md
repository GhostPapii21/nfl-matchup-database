# Post-game review: 2026 week 12

Every projection graded vs outcome and book. 'Why' = biggest error component, then the game facts behind it.

## rec_yds

- graded: 195, engine MAE 18.1, learned MAE 17.1
- with a FanDuel line: 167, book MAE 18.4, learned side hit 50%

| player | team | engine | learned | line | actual | result | why |
|---|---|---:|---:|---:|---:|---|---|
| DeVonta Smith | PHI | 55 | 63 | 66.5 | 200 | breakout | efficiency_over |
| Malachi Fields | NYG | 30 | 28 | 29.5 | 140 | breakout | efficiency_over, role_up, team_pass_volume_down |
| Carnell Tate | TEN | 34 | 46 | 52.5 | 141 | breakout | efficiency_over, snaps_down |
| D'Andre Swift | CHI | 9 | 15 | 15.5 | 97 | breakout | efficiency_over, defense_collapsed, role_up, snaps_down, team_pass_volume_up |
| Amon-Ra St. Brown | DET | 68 | 81 | 82.5 | 148 | breakout | efficiency_over, team_pass_volume_up |
| Ja'Marr Chase | CIN | 94 | 92 | 92.5 | 15 | dud | volume_under, team_pass_volume_down, defense_dominated, weather |
| Deebo Samuel Sr. | SF | 12 | 20 | 21.5 | 87 | breakout | efficiency_over, defense_collapsed, role_up, qb_change |
| Chris Olave | NO | 60 | 56 | 61.5 | 129 | breakout | efficiency_over, weather |

## receptions

- graded: 195, engine MAE 1.3, learned MAE 1.3
- with a FanDuel line: 167, book MAE 1.5, learned side hit 62%

| player | team | engine | learned | line | actual | result | why |
|---|---|---:|---:|---:|---:|---|---|
| DeVonta Smith | PHI | 5 | 5 | 5.5 | 11 | breakout | volume_over, one_big_play |
| Ja'Marr Chase | CIN | 7 | 8 | 8.5 | 1 | dud | volume_under, team_pass_volume_down, defense_dominated, weather |
| Ollie Gordon II | MIA | 1 | 2 | 2.5 | 7 | breakout | efficiency_over, team_pass_volume_up |
| Greg Dulcich | MIA | 2 | 2 | 2.5 | 7 | breakout | efficiency_over, one_big_play, team_pass_volume_up |
| Jonah Coleman | DEN | 3 | 3 | 3.5 | 8 | breakout | volume_over, role_up, trailed_more_than_expected, team_pass_volume_up, weather |
| Carnell Tate | TEN | 3 | 4 | 4.5 | 8 | breakout | volume_over, snaps_down, one_big_play |
| Deebo Samuel Sr. | SF | 1 | 2 | 2.5 | 6 | breakout | volume_over, role_up, qb_change, defense_collapsed |
| D'Andre Swift | CHI | 2 | 2 | 2.5 | 7 | breakout | volume_over, role_up, snaps_down, team_pass_volume_up, defense_collapsed, one_big_play |

## rush_yds

- graded: 217, engine MAE 8.0, learned MAE 8.2
- with a FanDuel line: 79, book MAE 19.7, learned side hit 57%

| player | team | engine | learned | line | actual | result | why |
|---|---|---:|---:|---:|---:|---|---|
| Blake Corum | LA | 34 | 54 | 57.5 | 184 | breakout | volume_over, teammate_absent_more_volume, role_up, snaps_up, led_more_than_expected, team_pass_volume_down, defense_collapsed |
| Jahmyr Gibbs | DET | 101 | 87 | 92.5 | 205 | breakout | efficiency_over, defense_collapsed, role_down, team_pass_volume_up |
| Jonathan Taylor | IND | 65 | 71 | 69.5 | 133 | breakout | efficiency_over, defense_collapsed, snaps_up, qb_change |
| Rhamondre Stevenson | NE | 46 | 49 | 48.5 | 109 | breakout | efficiency_over, teammate_absent_more_volume, role_up, led_more_than_expected, team_pass_volume_down |
| Emmett Johnson | KC | 23 | 41 | 80.5 | 72 | in_range | volume_over, role_up, snaps_up, team_pass_volume_down, weather |
| Bijan Robinson | ATL | 102 | 86 | 77.5 | 151 | in_range | efficiency_over, defense_collapsed, team_pass_volume_down |
| Tyler Allgeier | ARI | 35 | 34 | 27.5 | 83 | in_range | volume_over, defense_collapsed |
| Rico Dowdle | PIT | 24 | 33 | 32.5 | 71 | breakout | efficiency_over, weather, teammate_absent_more_volume, led_more_than_expected, team_pass_volume_down, qb_change |

## pass_yds

- graded: 22, engine MAE 69.5, learned MAE 67.2

| player | team | engine | learned | line | actual | result | why |
|---|---|---:|---:|---:|---:|---|---|
| Josh Johnson | ARI | 258 | 163 |  | 66 | dud | volume_under, snaps_down, defense_dominated |
| Joe Burrow | CIN | 319 | 335 |  | 141 | dud | volume_under, team_pass_volume_down, defense_dominated, weather |
| Josh Allen | BUF | 225 | 231 |  | 81 | dud | efficiency_under, defense_dominated, weather, team_pass_volume_down |
| Matthew Stafford | LA | 272 | 254 |  | 140 | dud | volume_under, led_more_than_expected, team_pass_volume_down, defense_dominated |
| C.J. Stroud | HOU | 234 | 229 |  | 346 | in_range | volume_over, team_pass_volume_up, defense_collapsed |
| Joe Milton III | PHI | 226 | 203 |  | 331 | in_range | efficiency_over, snaps_up |
| Caleb Williams | CHI | 254 | 256 |  | 345 | in_range | volume_over, team_pass_volume_up, defense_collapsed |
| Jayden Daniels | WAS | 245 | 228 |  | 160 | in_range | efficiency_under, defense_dominated |

## combined_yds

- graded: 195, engine MAE 23.1, learned MAE 22.7

| player | team | engine | learned | line | actual | result | why |
|---|---|---:|---:|---:|---:|---|---|
| Blake Corum | LA | 47 | 52 |  | 205 | breakout | defense_dominated, teammate_absent_more_volume, snaps_up, led_more_than_expected, team_pass_volume_down |
| DeVonta Smith | PHI | 55 | 60 |  | 200 | breakout | no_visible_reason |
| Jahmyr Gibbs | DET | 133 | 134 |  | 247 | breakout | team_pass_volume_up |
| Malachi Fields | NYG | 30 | 33 |  | 140 | breakout | team_pass_volume_down |
| Carnell Tate | TEN | 34 | 36 |  | 141 | breakout | snaps_down |
| D'Andre Swift | CHI | 60 | 59 |  | 162 | breakout | defense_collapsed, snaps_down, team_pass_volume_up |
| Jonathan Taylor | IND | 89 | 89 |  | 179 | breakout | snaps_up, qb_change |
| Deebo Samuel Sr. | SF | 25 | 28 |  | 109 | breakout | defense_collapsed, qb_change |
