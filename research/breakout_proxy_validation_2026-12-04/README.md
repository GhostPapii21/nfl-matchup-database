# Retrospective receiving-tail proxy validation

**Research only.** This is a temporal test, not untouched prospective validation, promotion, or a production count. 2026 Weeks 13–16 were not read as outcomes or used in calibration. No frozen artifact, readiness flag, dashboard, or existing forecast has been changed.

## Reproduce

Run from repository root, using NumPy/Pandas/PyArrow and the experimental native target-budget engine:

```sh
PYTHONPATH=. python research/breakout_proxy_validation_2026-12-04/validate.py --draws 1000 > /path/to/new/heldout.json
NATIVE_SAMPLE_SUBDIR=local_repeat PYTHONPATH=. python research/breakout_proxy_validation_2026-12-04/native_sample.py
```

The sample native exporter refuses to replace existing NPZ archives. It writes separate neutral and stress archives derived from pregame-only DAL–PHI replay configs. CLI exports bind the config hash, draw seed, fitted profile and source paths; row order is native within a cell and shared by teams within that arm. Do not assume the candidate and baseline share native row identities: their seeds agree, but allocation can shift later RNG draws and change acceptance weights. Scoring is paired by game/player/threshold.

## Evidence and scoring

- Candidate sample: 2026 Weeks 7–8 raw archived DraftKings full-game main receiving-yards lines, both sides, unique half-point at latest eligible capture. The input JSON's SHA, exact event/teams/price/line/capture fields and update clocks are checked. Capture must predate both listed kickoff and official NFL gamebook start and be within six hours of listed kickoff. An archive with provider timestamps is historical market evidence, not proof of an independently immutable forecast as of kickoff. Plus-20 and plus-30 are thresholds anchored on real main lines, not alternate prices or betting recommendations.
- Outcomes: final NFL official-gamebook receiving rows, reconciled against PBP on game final and receiving yards. Source gamebook PDF hash is matched to established repository provenance; published receiving table is local parse. Gamebook participation/receiving presence is used as settlement eligibility only, not to build a prediction. Stable IDs are derived from same-game past-usage player context with unique provider-name and gamebook shorthand joins. No actual game starters loaded. Unsupported/unverified identities and quotes are excluded; this is a market-quoted subset of the historical player pool.
- Feature policy: strict pre-game calendar-date cuts, excluding the entire game date. Native non-target parameters use only earlier PBP flags and prior opponent QB-hit proxy, not measured pressure. Neutral arm does not alter named weights; stress arm suppresses the distinct highest historical target WR and TE by a declared 20% if at least five targets over the prior three team games, with conservation of probability across other eligible named receivers. That stress is a hypothetical same-trial sensitivity, **not** a fit to a measured two-high or bracket effect, and no alignment proxy is passed into this simulation. This retrospective uses current archived files filtered by historical date rather than a truly sealed historical source-publication replica; position metadata are fixture metadata. The stress cutoff denotes the reconstructed predictor's date boundary, not evidence of an archived live calculation.
- Both candidate arms check named targets plus other equals the designated budget, and designated budget plus the four non-target events equals pass attempts row-for-row. The sample NPZ archives are read back independently; full-cohort receipts retain per-team/cell hashes, not every binary. Brier and reporting-bin reliability are computed at 60/80/100 and real main line plus 20/30; bootstrap intervals resample whole games jointly across arms. The cohort is convenience-selected and relatively small; neither a positive nor negative point difference clears any production gate.


The retained DAL–PHI example uses 1,500 draws per cell; the whole holdout uses 1,000. `verify_native_sample.py` independently checks persisted input and archive hashes and both ledger equalities for all 16 accepted team/scenario cells in the two example archives. `verify_temporal.py` changed 12,675 same-day/future play descriptions, QB hit flags, completion flags and receiver IDs; the native candidate fit and fixed-role multipliers were unchanged on DAL–PHI.

## Final exact-code result

Full receipt: `heldout_final_strict_1000.json.gz` (SHA refers to decompressed content), SHA-256 `eb587f335abf3169170ad7f398706522d66c516b2709d63c9d2a17648c74501e`. Executable source bytes match `5be526e3`. The paired sheet contains 290 player-games across 25 games (1,450 threshold rows). One otherwise eligible player was excluded for NFL gamebook/PBP receiving-yard disagreement. Every retained candidate team/cell passed the exact ledger checks.

| Receiving yards event | Hits / 290 | Legacy Brier | Native neutral | Native role stress | Neutral mean forecast / actual |
|---|---:|---:|---:|---:|---:|
| 60+ | 55 | 0.12043 | 0.12107 | 0.12748 | 14.6% / 19.0% |
| 80+ | 28 | 0.07242 | 0.07281 | 0.07502 | 8.0% / 9.7% |
| 100+ | 15 | 0.03911 | 0.03936 | 0.04141 | 4.4% / 5.2% |
| line+20 | 61 | 0.16438 | 0.16496 | 0.17039 | 17.7% / 21.0% |
| line+30 | 37 | 0.10828 | 0.10861 | 0.11130 | 11.8% / 12.8% |

Lower Brier is better. Neutral did not beat legacy at any of the five thresholds in this run, and the changes were small. The fixed role stress was worse at all five, with the paired game-bootstrap intervals above zero at 60+, line+20 and line+30. Do not promote either candidate. The full receipt has reliability bins with support and paired intervals for every arm and threshold.

Compact reliability bins and game-clustered confidence intervals: [HELDOUT_SUMMARY.json](HELDOUT_SUMMARY.json). Thursday execution and conservation only: [THURSDAY_NATIVE_EXPORT.json](THURSDAY_NATIVE_EXPORT.json). Neither of these retrospective runs is eligible to count toward the original prospective production gates.
