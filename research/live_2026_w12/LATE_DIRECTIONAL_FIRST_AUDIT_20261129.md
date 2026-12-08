# Week 12 live directional capture: three 4 PM games

Date: November 29, 2026. Research audit snapshot collected from ESPN public event summaries by `tools/live_directional_audit.py`. **Live and not final** at capture. The relevant run processed SEA–SF 118 plays, NE–LAC 139 plays, and WAS–ARI 122 plays. No PFF/NGS sideline or blocking assignment data was supplied.

## Pass destination chart
| Team / QB | Left | Middle | Right | Interpretation |
|---|---:|---:|---:|---|
| SF / Mac Jones | 4 | 10 | 6 | Middle is predominant in this limited in-game sample |
| SEA / Sam Darnold | 6 | 2 | 11 | Right is predominant in this limited in-game sample |
| NE / Tommy DeVito | 10 | 2 | 8 | More balanced left/right than middle |
| LAC / DJ Uiagalelei | 7 | 5 | 6 | Relatively balanced |
| WAS / Jayden Daniels | 12 | 3 | 8 | Left-skewed at this point |
| ARI / Josh Johnson | 7 | 2 | 4 | Left-skewed in small sample |

Pass direction is **destination** in ESPN `pass short/deep left/middle/right` descriptions; NOT the pocket's pressure side or defense's offensive alignment. Those raw observations are current-game counts only and do not establish future repeatability.

## Run lanes and named stops
- SF rushing: middle 3 attempts/4 yards; left guard 3/5; left end 2/23; right guard 2/15. Seahawks players named after stops: Ernest Jones 7, D. Thomas 4, B. Murphy 3, D. Hall 3. These are mentions/tackler labels, **not official solo+assist totals**.
- SEA rushing: up the middle 10 attempts/46 yards, right end 3/8; left end 2/5. SF defenders named in play text include Fred Warner 7, Dre Greenlaw 5, DeForest Buckner 5, Renardo Green 5. Defender assignment or coverage responsibility cannot be inferred merely from tackle text.
- NE rushing: up the middle 4/22; left end 4/43. Chargers defender D. Phillips named in 7 stops.
- LAC rushing: left end 7/44; middle 7/41. Patriots defenders K. Byard 8 and C. Elliss 7 named in stop descriptions.
- ARI rushing: middle 11/41; left tackle 8/52. Short sample suggests a possible left-tackle run-lane vulnerability for Washington to research against recent weeks, but neither assignment nor repeatability is verified.

## Pressure
- At sample point, Mac Jones 1 sack. Text names D. Hall, but offensive protection breakdown side **UNKNOWN_UNCHARTED**.
- Darnold 5 sacks in current sample. Sacks alone do not establish left/right pressure frequency, because pass plays' target side is distinct from pass-rush approach.
- Full pass-rush left/right/center and blocker lost metrics require official advanced tracking, licensed charting or verified film. Do not attribute them by projection or proximity.

## Model examples at this live capture
- JSN: 109 receiving yards, 6 catches/6 targets vs board 89.9 receiving-yard mean. A confirmed volume-plus-explosive candidate (56-yard gain in PBP).
- Evans: 0 receiving yards on 5 targets vs 51.5 mean, indicates failed conversion despite opportunity.
- Kittle: 37 receiving yards on 1 of 6 targets vs 40.8 mean, close yardage but receptions weak.
- Rhamondre Stevenson: 97 rushing yards on 16 carries and 3 rushing TD vs 44.8 rushing-yards mean: major volume, explosive and goal-line miss.
- Omarion Hampton: 97 rushing yards on 18 carries vs 71.3 mean: high workload validated.
- Eli Raridon: 69 receiving yards on 3 catches vs 29.9 mean: overlooked TE yardage ceiling.
- Trey McBride: 24 receiving yards, 3 catches on 6 targets vs 63 yard mean: QB/turnover conversion problem.
- Tyler Allgeier: 72 rushing yards on 19 carries vs 50.4 yard mean.

## What must be built for repeatable directional edge
1. Freeze the directional splits by QB and opponent **as of kickoff** and compare last-five, last-ten, and full season; require sample sizes and intervals.
2. Compare play counts and success by QB target side/depth vs defense allowed left/middle/right/deep/short.
3. Match offensive rush lanes against defense's lane-specific yards/attempt, stopped-run rate, explosive runs allowed and personnel.
4. For tackles/sacks require actual credited defender, snap/alignments, rushing side, blocking assignment, protection call, blitz vs four-man pressure, time to throw, and pressure attribution. If data are missing, mark UNKNOWN rather than projecting.
5. Candidate pass-rush player only after charted repeated pressure from that side AND opposing protection loss rate, with snap/route matchup and game script; no guaranteed sack picks.
6. Post-final: grade pass-side distributions, rush gap efficiency, defensive named stop rates vs actual official tackles and sack charting separately.

## Capture infrastructure
- Existing Render cron `crn-dc66rs8u01pc73bdqk4g` ran successfully during its original UTC scheduled window (18-22 Nov 29) but ended at 22:55Z; this does not provide ongoing five-minute recording at 23Z.
- Attempt to create a new five-minute late window Render cron was denied with 403 Forbidden. **Do not claim it is deployed**.
- The latest three-game ESPN directional audit ran successfully in an isolated Vercel sandbox.
- Hourly ChatGPT follow-up task: `Automation_3b8057e32b988191a7409f1c0152de82`, first check 19:00 EST through evening; this is not five-minute capture.
- Source code: `tools/live_directional_audit.py`; unit tests: `tests/test_live_directional_audit.py`, 2/2 passed.
