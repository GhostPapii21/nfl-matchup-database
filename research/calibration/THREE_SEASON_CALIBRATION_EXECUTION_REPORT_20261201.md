# V7.3.3 NFL historical replay execution report

**Status:** research proof of execution, **not historical calibration certification**.

## Verified historical source preflight
Render `crn-dc7a9juq1p3s73eg7ul0` passed 4/4 checks. Data files for 2024, 2025 and 2026 PBP, snaps and players exist on Render. Manifested 2026 PBP and some charting artifacts matched stored SHA. Twelve files assessed: six SHA-verified, six present but not covered by central manifest. See `HISTORICAL_REPLAY_SOURCE_PREFLIGHT_20261201.json`.

## Three actual 100,000-trial historical game replays
- **2024_09_CHI_ARI** (2024-11-03): static-schedule-only inputs, 100k accepted per primary script and residual for MC and GR; derived bias sensitivity; 1,434 method-threshold rows; source log SHA `3ed9f33b35be4c6b4ade6446291b17b924d1a49ca1ac24ad29eb25e89627771f`. Full rows: `replay_rows/2024_09_CHI_ARI_V733_FIXED_THRESHOLDS.json`; raw chunks: `replay_chunks/2024_09_CHI_ARI_V733_RAW_RENDER_CHUNKS.jsonl`.
- **2025_09_ARI_DAL** (2025-11-03): static-schedule-only inputs, 100k MC/GR, bias sensitivity; 1,530 method-threshold rows; SHA `8f23ec0048f77b3b57a546775bb4622d30b514b259b80edf2f6594586db89068`. Full rows and source chunks saved. First 2GB attempt ran out of memory after simulation; rerun on 4GB passed.
- **2026_10_BUF_NYJ** (2026-11-15): genuine board built November 14 before game, exclusive kickoff-date cutoff; 100k MC/GR, bias sensitivity; 1,530 method-threshold rows; SHA `d2c5f7d209cb53fff3efcb0d16fc5328e3ee04115ebf1e02a76e9101e9ca6818`. Full rows and source chunks saved. First 2GB attempt OOM after simulation; 4GB rerun passed.

**4,494 method-level fixed-threshold outcomes** across three games, or 1,498 underlying player-threshold events, with MC, GR and derived bias. These are overlapping alt thresholds, not independent observations or bets. Every raw chunk archive passed Python SHA-256 and value-equivalence checks on Render `crn-dc7aj83rjlhs739doh4g` on December 1.

## Initial research diagnostics (MC)
| Market | Modeled mean event rate | Observed outcome frequency | Brier | Market threshold-event sample |
|---|---:|---:|---:|---:|
| Receiving yards | 13.2% | 17.7% | 0.08719 | 220 |
| Rush + receiving yards | 22.2% | 30.5% | 0.12943 | 220 |
| Receptions | 18.8% | 20.5% | 0.08035 | 220 |
| Rushing attempts | 7.5% | 8.4% | 0.02668 | 250 |
| Rushing yards | 6.5% | 10.0% | 0.04122 | 250 |
| Anytime touchdowns | 12.0% | 9.1% | 0.08528 | 88 |

Raw MC predictions underrepresent observed higher fixed-yard thresholds in this 3-game pilot, consistent with a *hypothesis* of thin explosive tails. **The current evidence does NOT establish a calibratable population-wide effect**, because the game sample is 3, threshold events within each game are correlated and the 2024–25 feature sets are incomplete.

## Further replay attempt
2026_11_ARI_KC launched on a 4GB Render worker, but failed strictly because the archived listed Arizona QB Gardner Minshew did not map to a unique GSIS identity. No replacement was invented, no game-grade accepted. Requires validated as-of historical QB identity mapping.

## Model gates and future acceptance
1. Add historical **pregame injury/weather, quarterback starter, roster, spread/total and authenticated bookmaker line snapshots** to earlier-season reconstructed inputs, or explicitly keep results separate as schedule-only.
2. Expand beyond 3 unique games with many independent games in 2024 fit, 2025 validation, and chronological later 2026 heldout. Do not split different player props from one game across train and test.
3. Compare current-engine probabilities to later settled results and nontrivial no-vig bookmaker baselines; use game-clustered confidence intervals and market-specific calibration plots.
4. Certify each market only if relevant validation gates pass, with the exact engine commit and complete source-hash attestation. Preserve `projection_ready=false` otherwise.
5. Do not infer better bets or profitability from low Brier of rare zero-positive thresholds: many players at high thresholds have nearly zero chance, which can give misleadingly low aggregate errors.

**Conclusion:** Historical data transfer, actual 2024/2025/2026 simulation execution, real outcome scoring, and persistent verified evidence are demonstrated. Probability certification and betting readiness are still **blocked by missing full-feature as-of data, sample size and verified historical price baselines**.
