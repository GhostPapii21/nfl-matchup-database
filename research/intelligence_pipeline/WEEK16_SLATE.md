# Week 16 slate, full intelligence runs

Built on 20261224 from one code version. 16 games. Every game is **blocked** from certification, and no game produced a slip.

| Game | Stages | Simulations, 100,000 games each | Forecasts certified / provisional / research | Eligible picks | Slip |
|---|---|---|---|---|---|
| ARI at NO | 23 of 23 | all three | 0 / 54 / 52 | 0 of 209 | abstained |
| BUF at DEN | 23 of 23 | missing gr | 0 / 0 / 124 | 0 of 425 | abstained |
| CAR at PIT | 23 of 23 | all three | 0 / 67 / 52 | 0 of 303 | abstained |
| CIN at IND | 23 of 23 | all three | 0 / 54 / 76 | 0 of 319 | abstained |
| CLE at BAL | 23 of 23 | all three | 0 / 63 / 37 | 0 of 239 | abstained |
| GB at CHI | 23 of 23 | all three | 0 / 59 / 53 | 0 of 403 | abstained |
| HOU at PHI | 23 of 23 | all three | 0 / 54 / 82 | 0 of 305 | abstained |
| JAX at DAL | 23 of 23 | all three | 0 / 57 / 55 | 0 of 352 | abstained |
| LAC at MIA | 23 of 23 | all three | 0 / 53 / 59 | 0 of 130 | abstained |
| LA at SEA | 23 of 23 | all three | 0 / 55 / 45 | 0 of 303 | abstained |
| NE at NYJ | 23 of 23 | all three | 0 / 65 / 53 | 0 of 350 | abstained |
| NYG at DET | 23 of 23 | all three | 0 / 53 / 41 | 0 of 243 | abstained |
| SF at KC | 23 of 23 | all three | 0 / 62 / 56 | 0 of 328 | abstained |
| TB at ATL | 23 of 23 | all three | 0 / 54 / 64 | 0 of 169 | abstained |
| TEN at LV | 23 of 23 | all three | 0 / 57 / 37 | 0 of 196 | abstained |
| WAS at MIN | 23 of 23 | all three | 0 / 58 / 42 | 0 of 322 | abstained |

## Why each game is blocked

**Every game:** both starting quarterbacks were expected but not officially confirmed, and official inactives were not published yet. No probability is calibrated. Each game also lacks:

| Game | Tactical V5 evidence | Rushing V4 lanes | Other |
|---|---|---|---|
| ARI at NO | `ARI:defensive_zones`; `ARI:qb_zones`; `ARI:receiving_zones.00-0037157`; `NO:defensive_zones`; `NO:qb_zones`; `NO:receiving_zones.00-0038551`; `NO:receiving_zones.00-0041041` | `ARI:rushing_lanes.00-0038397`; `ARI:rushing_lanes.00-0033119`; `NO:rushing_lanes.00-0038551`; `NO:rushing_lanes.00-0040743` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| BUF at DEN | `BUF:defensive_zones`; `BUF:qb_zones`; `BUF:receiving_zones.00-0037261`; `BUF:receiving_zones.00-0038679`; `BUF:receiving_zones.00-0040194`; `DEN:defensive_zones`; `DEN:qb_zones` | `BUF:rushing_lanes.00-0034857`; `BUF:rushing_lanes.00-0037261`; `DEN:rushing_lanes.00-0036158`; `DEN:rushing_lanes.00-0039732` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| CAR at PIT | `CAR:defensive_zones`; `CAR:qb_zones`; `CAR:receiving_zones.00-0039491`; `CAR:receiving_zones.00-0038840`; `CAR:receiving_zones.00-0039344`; `PIT:defensive_zones`; `PIT:qb_zones` | `CAR:rushing_lanes.00-0039491`; `PIT:rushing_lanes.00-0036139`; `PIT:rushing_lanes.00-0034771`; `PIT:rushing_lanes.00-0036894` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| CIN at IND | `CIN:defensive_zones`; `CIN:qb_zones`; `IND:defensive_zones`; `IND:qb_zones`; `IND:receiving_zones.00-0030279`; `IND:receiving_zones.00-0038997`; `IND:receiving_zones.00-0036271` | `CIN:rushing_lanes.00-0036442`; `CIN:rushing_lanes.00-0040785`; `IND:rushing_lanes.00-0036223`; `IND:rushing_lanes.00-0039164`; `IND:rushing_lanes.00-0035710` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| CLE at BAL | `CLE:defensive_zones`; `CLE:qb_zones`; `CLE:receiving_zones.00-0039920`; `CLE:receiving_zones.00-0038710`; `BAL:defensive_zones`; `BAL:qb_zones`; `BAL:receiving_zones.00-0039792` | `CLE:rushing_lanes.00-0040668`; `CLE:rushing_lanes.00-0033537`; `BAL:rushing_lanes.00-0033119`; `BAL:rushing_lanes.00-0039064`; `BAL:rushing_lanes.00-0039796` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| GB at CHI | `GB:defensive_zones`; `GB:qb_zones`; `GB:receiving_zones.00-0039811`; `GB:receiving_zones.00-0040948`; `CHI:defensive_zones`; `CHI:qb_zones`; `CHI:receiving_zones.00-0040236` | `GB:rushing_lanes.00-0040009`; `CHI:rushing_lanes.00-0039021`; `CHI:rushing_lanes.00-0039918` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| HOU at PHI | `HOU:defensive_zones`; `HOU:qb_zones`; `HOU:receiving_zones.00-0035685`; `PHI:defensive_zones`; `PHI:qb_zones` | `HOU:rushing_lanes.00-0039163`; `PHI:rushing_lanes.00-0039398` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| JAX at DAL | `JAX:defensive_zones`; `JAX:qb_zones`; `JAX:receiving_zones.00-0040238`; `DAL:defensive_zones`; `DAL:qb_zones`; `DAL:receiving_zones.00-0037801`; `DAL:receiving_zones.00-0038547`; `DAL:receiving_zones.00-0039062`; `DAL:receiving_zones.00-0037120` | `JAX:rushing_lanes.00-0036158`; `JAX:rushing_lanes.00-0036971`; `DAL:rushing_lanes.00-0033077`; `DAL:rushing_lanes.00-0038551` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| LAC at MIA | `LAC:defensive_zones`; `LAC:qb_zones`; `MIA:defensive_zones`; `MIA:qb_zones` | `LAC:rushing_lanes.00-0036355`; `LAC:rushing_lanes.00-0038544`; `MIA:rushing_lanes.00-0040014`; `MIA:rushing_lanes.00-0041525` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| LA at SEA | `LA:defensive_zones`; `LA:qb_zones`; `SEA:defensive_zones`; `SEA:qb_zones`; `SEA:receiving_zones.00-0038797`; `SEA:receiving_zones.00-0033576` | `LA:rushing_lanes.00-0038359`; `LA:rushing_lanes.00-0039075`; `SEA:rushing_lanes.00-0039793`; `SEA:rushing_lanes.00-0037745` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| NE at NYJ | `NE:defensive_zones`; `NE:qb_zones`; `NE:receiving_zones.00-0036875`; `NYJ:defensive_zones`; `NYJ:qb_zones`; `NYJ:receiving_zones.00-0037805` | `NE:rushing_lanes.00-0038476`; `NE:rushing_lanes.00-0039851`; `NYJ:rushing_lanes.00-0039798`; `NYJ:rushing_lanes.00-0034959`; `NYJ:rushing_lanes.00-0030565` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| NYG at DET | `NYG:defensive_zones`; `NYG:qb_zones`; `NYG:receiving_zones.00-0037838`; `NYG:receiving_zones.00-0038938`; `NYG:receiving_zones.00-0039847`; `NYG:receiving_zones.00-0040225`; `DET:defensive_zones`; `DET:qb_zones`; `DET:receiving_zones.00-0039139`; `DET:receiving_zones.00-0034270`; `DET:receiving_zones.00-0036754`; `DET:receiving_zones.00-0037524` | `NYG:rushing_lanes.00-0031503`; `NYG:rushing_lanes.00-0039923`; `DET:rushing_lanes.00-0033106`; `DET:rushing_lanes.00-0038896` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| SF at KC | `SF:defensive_zones`; `SF:qb_zones`; `SF:receiving_zones.00-0030279`; `SF:receiving_zones.00-0036887`; `KC:defensive_zones`; `KC:qb_zones`; `KC:receiving_zones.00-0038997`; `KC:receiving_zones.00-0040081` | `SF:rushing_lanes.00-0035719`; `SF:rushing_lanes.00-0037834`; `KC:rushing_lanes.00-0033873`; `KC:rushing_lanes.00-0040547` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| TB at ATL | `TB:defensive_zones`; `TB:qb_zones`; `ATL:defensive_zones`; `ATL:qb_zones`; `ATL:receiving_zones.00-0038542` | `TB:rushing_lanes.00-0039361`; `TB:rushing_lanes.00-0034855`; `TB:rushing_lanes.00-0040237`; `ATL:rushing_lanes.00-0039917`; `ATL:rushing_lanes.00-0036906`; `ATL:rushing_lanes.00-0041129` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| TEN at LV | `TEN:defensive_zones`; `TEN:qb_zones`; `LV:defensive_zones`; `LV:qb_zones`; `LV:receiving_zones.00-0038563`; `LV:receiving_zones.00-0034365`; `LV:receiving_zones.00-0037304`; `LV:receiving_zones.00-0035891` | `TEN:rushing_lanes.00-0040676`; `TEN:rushing_lanes.00-0036924`; `TEN:rushing_lanes.00-0039032`; `TEN:rushing_lanes.00-0040705`; `LV:rushing_lanes.00-0040122`; `LV:rushing_lanes.00-0041562`; `LV:rushing_lanes.00-0029604`; `LV:rushing_lanes.00-0037304` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |
| WAS at MIN | `WAS:defensive_zones`; `WAS:qb_zones`; `WAS:receiving_zones.00-0039912`; `MIN:defensive_zones`; `MIN:qb_zones` | `WAS:rushing_lanes.00-0039910`; `WAS:rushing_lanes.00-0033955`; `MIN:rushing_lanes.00-0029604`; `MIN:rushing_lanes.00-0035228`; `MIN:rushing_lanes.00-0038994` | `NO_REVIEWED_SPATIAL_GAME_ARTIFACT` |

`NO_REVIEWED_SPATIAL_GAME_ARTIFACT` means nobody has reviewed a tracked-location file for the game. Number codes are player ids.
