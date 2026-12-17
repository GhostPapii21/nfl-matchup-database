# Three-mechanism follow-up — 2026-12-16
**Research only. Reject promotion.** Existing production and frozen champion unchanged. No learning ledger writes, no price/odds, no live forecast lock.

## Executed comparison
The existing 31/60 champion was reconstructed from committed feature and volume caches, archived prior defensive snaps, weekly roster identities, and current-week historical Out/Doubtful report rows using the existing `context._regulars` and `edge_layer.def_injury` rule. All 1,826 deduplicated evaluation identities matched, all three DIB features matched within 1e-10, labels matched, and **all 60 top-10 selections matched** the frozen #329 replay (selection-set parity, not bit-identical probabilities). Existing baseline features and existing logistic/ridge fit were preserved.

Defined a single ablation before running: same weeks 9–14, 10 selections/week, previous weeks for fitting, unchanged breakout labels. No equation retuning after the result. For new features, missing values remain missing in source rows, training-fold medians and explicit missing flags are used by the research model when sufficient data exist. No unseen holdout is claimed.

| Addition | 2026 hits / 60 | Mean weekly PPR RMSE | Mean weekly Brier |
|---|---:|---:|---:|
| Exact frozen champion reconstruction | 31 | 5.5721 | .03933 |
| QB low-volume/high-blitz-context trust proxies | 27 | 5.5753 | .04046 |
| Prior measured archetype × opposing defense outcomes | 26 | 5.6064 | .04031 |
| Explosive 20+ conversion × expected targets, catchable target estimate | 27 | 5.5833 | .03947 |
| All three | 26 | 5.6186 | .04159 |

The full combination loses five breakout hits and worsens both reported errors. QB context alone finds 15/34 WR hits vs champion 13/28, but RB falls from 18/32 to 12/26. No model upgrade.

2025 secondary diagnostic lacks matching 2025 archetype profiles and exact DIB inputs: common volume/efficiency baseline 29/100, QB proxy 27/100, expected 20+ alone 31/100, common QB+20 proxy 30/100. The 2025 20+ gain is not grounds for promotion because the full 2026 conversion version regresses, and 2025 20+ alone worsened RMSE and Brier. The 2025 comparisons are not identical feature-set or champion comparisons.

## Data quality and interpretation
- QB context uses previous-game archived primary passer as next starter proxy, same-team earlier receiver target allocation, low-volume (<=25 named skill targets) and earlier opponent pregame blitz propensity >=30% game context. **Not directly measured pressured-dropback targets or QB trust under actual pressure.** Missing samples stay null (min 2 games/30 targets); do not infer a receiver was unused by QB unless data support it.
- Archetypes come from pinned #338 week-specific historical player profiles (last game strictly before profile as-of week). Select strongest supported member/partial archetype, not unsupported labels or fully historical current-week actual fields. Estimate defense concessions to that type using earlier named player-game targets, receiving yards, 20+ receptions; shrink toward earlier position/archetype league rate. Minimum 10 defense targets, 50 league targets. This is actual outcome/target-role evidence, not per-zone yards or pre-snap alignment, route chart, or coverage-confirmed matchup.
- Conversion uses actual earlier 20+ reception counts/targets (prior seven games, shrink toward position), plus prior profile FTN catchable rate × existing expected targets. Expected count, not a probability of one or more independent events. 30+ remains missing; raw target-event PBP download failed. FTN raw charting and roster/profiles recovered but FTN alone contains no receiver/passer join IDs; do not claim directly measured pressure or route alignment. Full-season QB allocation table through W14 is intentionally not used in retrospective features (future leakage).
- Coverage (1,826 eval rows): both QB proxies 679; both archetype measures 468; both conversion measures 716; all six 134 (7.3%). Sparse coverage contributes uncertainty; the test does not causally prove the theoretical mechanisms are unhelpful.
- Prior cached candidate eligibility/actual QB/absence/weather/market assumptions are retrospective; even exact selection parity does not authenticate pregame forecast timing. No prospective holdout or predictive promotion is claimed.
- Source checks: snaps, roster, injuries, FTN byte SHA-256 match the source pins in #338 coverage report. Profiles have 3,971 as-of rows, immutable downloaded artifact from #338. Source hash manifest in results.json. The raw PBP file on main and the earlier Week 1–12 archive returned connector transport errors.

## Reproduce
Run with an isolated cache directory that contains the pinned input files listed in results.json (the cache artifacts are reused, not duplicated in this PR):
```sh
OPENBLAS_NUM_THREADS=1 python -m engines.matchup12.three_mechanism_validation --cache-dir CACHE --out NEW_DIR
python -m unittest discover -s engines/matchup12/tests -p 'test_three_mechanism_validation.py' -v
```

7 new tests pass; original 11 #340 tests still pass (18/18). All artifacts are research-only. **Keep the 31/60 champion.** Future work should prioritize actual play-level QB pressure/target linkage and route/alignment data rather than further retrospective tuning of these proxies; preserve the untouched Week 15–18 comparison.
