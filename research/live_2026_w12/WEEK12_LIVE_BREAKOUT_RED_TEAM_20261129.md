# Week 12, 2026 live early-window model red-team audit
Capture basis: ESPN live scoreboard/summary play-by-play and box scores, inspected November 29, 2026, about 15:43-15:50 America/New_York. **IN PROGRESS: NOT FINAL GAME GRADES.**
Projection basis: actual experimental 100k-per-method/scenario SIM V7.3 research runs from the pregame conversation and Vercel environment. No calibrated hit probabilities. Live data is incomplete and may change. Price board source observed November 28 15:01:01 UTC, 42 stamped pregame book quotes per early game, **not verified closing odds**.

| Player | Pregame modeled market | Model mean | Live actual at audit | Initial discrepancy |
|---|---|---:|---:|---:|
| Bijan Robinson ATL | Rushing yards | 97 | 151 on 27 carries | +54; 36, 16, 15 and 14 yard rushes, volume above projected 19.7 |
| Carnell Tate TEN | Receiving yards | 47.9 | 141 on 8 receptions / 9 targets | +93.1; deep completions 49 and 28 yards; 9 actual vs 5.7 modeled targets |
| Malachi Fields NYG | Receiving yards | 34.8 | 140 on 4 catches / 8 targets | +105.2; catches of 48 (deep), 40 (short catch-and-run), 27 (deep), 25; targets 8 vs modeled 4.1 |
| Drake London ATL | Receiving yards | 77.9 | 108 on 6 receptions / 9 targets | +30.1; model correctly identified target leader |
| Justin Jefferson MIN | Receiving yards | 61.6 | 74 on 8 catches / 13 targets | +12.4 yards, but 13 actual vs modeled 8.1 targets: target-volume underestimation |
| T.J. Hockenson MIN | Receiving yards | 37.8 | 60 on 4 catches / 5 targets | +22.2; favorable share after Addison out |
| Derrick Henry BAL | Rushing yards | 54.8 | 68 on 14 carries | +13.2; no TD at audit, does not invalidate rush-yard read; 14 carries near modeled 14.6 |
| Mark Andrews BAL | Receiving yards | 23.4 | Check final box | route/target role uncertainty |
| Mike Gesicki CIN | Receiving yards | 28.4 | 11 on 1 reception / 2 targets | -17.4; failed to capitalize on absent Higgins; team-level TE allowance != his individual first reads |
| Ja'Marr Chase CIN | Receiving yards | 107.0 in Higgins-out experimental rerun; 98.1 with Higgins | 15 on 1 catch / 5 targets | -92 relative to Higgins-out rerun; Iosivas omitted from model and caught 43-yard deep ball |
| Jack Endries CIN | Receiving yards | 13.9 in Higgins-out rerun | 45 on 3/3 | +31.1; TE replacement/route distribution missed |
| Chris Olave NO | Receiving yards | 67.7 | 75 on 5/9 | +7.3, good yardage expectation |
| Isaiah Likely NYG | Receiving yards | 51.4 (corrected roster research rerun) | 30 on 1/2 | -21.4; missed targets/route role, a 30-yard YAC gain did not offset poor target volume |
| Malik Nabers NYG | Receiving yards | 74.3 | 65 on 3/5 | -9.3, relatively close yardage mean despite low catches |
| Jonathan Taylor IND | Rushing yards | 61.6 | 133 on 21 carries | +71.4; two explosive TD runs of 30 and 32 yards; must audit defensive run fits and explosive-lane tail |
| Brenton Strange JAX | Receiving yards | 31.5 | 58 on 5/5 | +26.5; 5 catches vs ~3.1 modeled |
| Jakobi Meyers JAX | Receiving yards | 60.9 | 60 on 6/7 | -0.9; accurate mean |
| Devontez Walker BAL | Receiving yards | Not included in modeled top receiver pool | 57 on 1/1 | Explicit previously unmodeled explosive gain |
| Andrei Iosivas CIN | Receiving yards | Not included due to missing last-three target history on return | 51 on 2/3, including 43-yard deep catch | Roster-return omission; target-concentration risk |
| Rashod Bateman BAL | Receiving yards | 24.5 | Check final box | Resolve target/route participation before grading |

## Causal audit priorities
1. **Separate opportunity from efficiency:** for each player record actual/model targets, catches/targets, depth per target, explosive gains (20+/30+), and volume of designed rushes; rank anomalies by opportunity error and efficiency error, not just final yards.
2. **Return-from-IR role injection:** restore active players with sparse recent samples (Iosivas) as explicit scenario participants, using prior games/team formation alignment rather than normalizing their opportunities to zero.
3. **Coverage-personnel mapping:** Tennessee's thin secondary vs Tate's vertical routes; Indianapolis outside CB injuries vs Fields; avoid assuming all deep completions come from one named defender in zone.
4. **Run-volume and long-run tails:** model Bijan's potential 27+ carry game and Taylor's 30+ rushes against current personnel and game script, without using the outcome as a fitted forecast.
5. **Target hierarchy for TE:** Gesicki versus Jack Endries and other Cincinnati TEs, and Likely versus NYG wideouts. Positional team allowance does not establish first-read targets.
6. **Prioritize missed-personnel detection:** list every player with ≥1 explosive play or ≥30 receiving yards not represented by pregame projections.
7. **No hindsight:** do not promote projection_ready; these are in-progress descriptive errors, not evidence of calibrated betting edge or a new fitted model.

## Ongoing capture
Active Render job: `crn-dc66rs8u01pc73bdqk4g`. GitHub branch: `claude/sim-v7-three-method-engine-20261128`, collector: `scripts/live_week12_early_monitor.py`. Live monitor has verified successful repeated runs, but every five-minute play snapshot is logged in Render rather than certified as a durable GitHub play archive. Final-game grading only occurs when ESPN marks a game post/final. Separate ChatGPT hourly final-game review automation exists.
