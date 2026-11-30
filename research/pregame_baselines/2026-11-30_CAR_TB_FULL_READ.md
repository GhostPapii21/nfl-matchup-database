# CAR @ TB pre-inactives model read
**Date:** November 30, 2026 | **Research snapshot:** successful 100,000-draw four-engine core run, Render `crn-dc6p696c6qcc73cuo060-1796066307` | **Kickoff:** 8:15 PM ET

**Important:** Simulated probabilities are experimental and **not calibrated** against an exact-engine chronological holdout. Price thresholds are third-party attributed observations at their original timestamps, **not live sportsbook locks**. Do not treat mean-above-line agreement as a hit probability, or as a betting recommendation.

## Anytime touchdown probability from independent methods
| Player | DOOE V4 | Spatial | MC | DK public listing YES odds |
|---|---:|---:|---:|---:|
| Bucky Irving | 49.6% | 43.0% | 71.2% | -150 |
| Chuba Hubbard | 47.0% | 46.3% | 57.8% | +100 |
| Tetairoa McMillan | 24.0% | 28.0% | 27.4% | +185 |
| Jalen Coker | 16.5% | 19.2% | 18.4% | +310 |
| Darren Waller | 12.2% | 25.4% | 14.8% | +380 |
| Tommy Tremble | 8.2% | 14.1% | 23.9% | +425 |
| Mitchell Evans | 5.4% | 9.3% | 7.9% | n/a |
| Emeka Egbuka | 23.4% | 20.7% | 18.9% | +200 |
| Chris Godwin Jr. | 16.3% | 13.6% | 13.4% | +390 |
| Kenny Gainwell | 26.5% | 22.6% | 23.0% | n/a |
| Ted Hurst III | 13.9% | 15.8% | 13.2% | +425 |

## Player markets and model expected values
FanDuel / DraftKings lines shown as originally observed. **3 above/3 below** counts are comparisons of projected *means*, not calibrated over/under odds.

| Player | Market | FD / DK reference line | DOOE V4 mean | SP mean | MC mean | Mean directions |
|---|---|---:|---:|---:|---:|---|
| Bucky Irving | rushing_yards | 81.5 / 83.5 | 60.2 | 77.5 | 96.1 | split |
| Bucky Irving | rush_rec_yards | 102.5 / 105.5 | 77.9 | 93.5 | 109.4 | split |
| Bucky Irving | receiving_yards | 16.5 / 17.5 | 17.7 | 16.0 | 13.3 | split |
| Bucky Irving | receptions | 3.5 / 2.5 | 2.5 | 2.1 | 2.0 | 3 below |
| Chuba Hubbard | rushing_yards | 66.5 / 66.5 | 59.7 | 64.7 | 79.9 | split |
| Chuba Hubbard | rush_rec_yards | 90.5 / 90.5 | 75.0 | 80.9 | 110.8 | split |
| Chuba Hubbard | receiving_yards | 18.5 / 19.5 | 15.4 | 16.1 | 30.8 | split |
| Chuba Hubbard | receptions | 2.5 / 2.5 | 2.2 | 2.2 | 3.7 | split |
| Jalen Coker | receiving_yards | 44.5 / 44.5 | 33.0 | 35.4 | 32.0 | 3 below |
| Jalen Coker | receptions | 3.5 / 3.5 | 3.1 | 3.1 | 2.6 | 3 below |
| Darren Waller | receiving_yards | 28.5 / 28.5 | 25.3 | 26.7 | 34.6 | split |
| Darren Waller | receptions | 2.5 / 2.5 | 2.2 | 2.3 | 3.0 | split |
| Tommy Tremble | receiving_yards | 21.5 / 22.5 | 17.3 | 18.3 | 25.4 | split |
| Tommy Tremble | receptions | 2.5 / 2.5 | 1.9 | 1.9 | 2.5 | split |
| Mitchell Evans | receiving_yards | 10.5 / 9.5 | 11.8 | 12.2 | 18.7 | 3 above |
| Mitchell Evans | receptions | 1.5 / 1.5 | 1.3 | 1.3 | 1.8 | split |
| Ted Hurst III | receiving_yards | 23.5 / 24.5 | 25.9 | 23.5 | 22.5 | split |
| Ted Hurst III | receptions | n/a / 2.5 | 2.1 | 1.8 | 1.7 | 3 below |

## Critical review
- Model agreement is **not** probability calibration, and model-specific error/bias weights are not fitted to the current engine.
- Opposing MC / DOOE reads for Bucky Irving, Chuba Hubbard, and some tight ends mean game-script and personnel assumptions need review.
- Verify both team official inactive lists around 6:45 PM ET, especially questionable skill players and any defensive starters, before re-simulating.
- The last direct market refresh timed out. Saved odds must not be called current accepted FanDuel or DraftKings bet slips.
- Exact-engine calibration gate must remain ineligible until a sealed out-of-time holdout with outcomes and proper raw-vs-calibrated scoring is run. Previous calibration_v7.json is an older engine version.
- Next scheduled official-inactives analysis will retain this pre-inactive baseline and compare actual rerun probability/mean shifts using tools/compare_official_inactives_rerun.py.

**Evidence:** `research/pregame_baselines/2026-11-30_CAR_TB_pre_official_inactives.json`; `research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json`. Research only. `projection_ready=false`.
