# Week 13 independent validation handoff · December 2

## Revisions and limits

- Original research source PR #201: `746814feb8821248bccecf0f9bd83797f6d0ad70`.
- Roster/QB repair PR #202: `38ff93a5d6ad89d8c586eceee41167dd66bac448`.
- Integrated roster patch kept #201's equivalent deterministic test; production flags/defaults and prospective forecast artifacts were not modified.
- Thursday raw cases were run with the reconciled CLI and pinned roster, not with the later opt-in canonical-ledger change. A case-spec SHA and a verified downstream frozen-input byte hash are not official-ledger fingerprints. Bias is derived from MC and not independent.
- Reference input time for Thursday research was Dec 2 21:52 UTC; model play-history cutoff was Dec 3. Official game-day inactives were not available for this research run.

## W/X exact evaluation

2025 W10–18 source training archive has 1,401 receiving and 496 rushing rows; 2024 W10–18 historical second look has 1,372 receiving and 499 rushing rows. Archived Round 2 comparator rows join one-to-one. Exact fitted outputs were not present at #201. A bounded fixed-coefficient corruption smoke compared exact W/X draws under future-only changes at 2024 W11/W15 and 2025 W12/W17; all four comparisons were unchanged, while altering past data changed features. This is not final fitted-experiment proof.

Before the complete run:
1. Match fixed negative-binomial fit to W simulation, including missing feature policy. Synthetic Poisson-vs-NB score norms at the fitted parameters differ (Poisson approximately 1e-13, NB 3.2724).
2. Fit the exact candidate's play-volume coefficient only on 2025 W10–18. The inherited coefficient +0.0068208645 reproduces on all 2025 weeks; the same method on W10–18 is −0.0035969566. Do not alter the frozen comparator. Refit measured-only aDOT alpha parameters using identical features.
3. Make W baseline and hierarchical shrinkage center the same pooled fit; align X role constraints and explosive mixture between fitting and simulation.
4. Require exact one-to-one evaluation rows and include tier-vs-pooled in the formal acceptance verdict. Freeze SHA before full fit/build/score and rerun the 2,000 paired game-cluster bootstrap and corruption checks on fitted candidates.

No exact full fit/evaluation was certified, no parameters promoted, and 2026 Weeks 13–16 remain untouched.

## Personnel and archives

The later opt-in ledger patch separates tagged target opportunities from QB attempts for canonical GR, verifies ledger bindings and preserves scope through the frozen simulation input. MC retains its own modeled target-count approximation. The synthetic QA scenario is not an official ledger or player availability claim; no market or workload probabilities were assigned. No already-frozen Thursday artifact was overwritten.

The source-preserving SQLite archive accepts raw Spatial files and adds explicit P15/P20 when available, including additive backfill from original source rows. It does not invent P01/P99 or raw draws. The Eq-L Parquet view remains a separate derived interface, not an interchangeable lossless source archive or evidence of accepted stacking.

## Sunday and release acceptance

[Official Week 13 schedule](https://www.nfl.com/schedules/2026/by-week/week-13) lists 12 Sunday games. Current main has nine research feeds and those feeds have roster/candidate discrepancies under the Week 13 audit. BUF–NE and four SF/PHI conditional manifests were re-locked to verified bytes in #202; a separate execution must regenerate current output receipts. [Official NFL injury update](https://www.nfl.com/news/nfl-news-roundup-latest-league-updates-from-wednesday-dec-2) lists Purdy and Jones limited and Beck DNP as of Wednesday; neither conditional QB case is an official inactive or starter guarantee.

The report-only evaluator verified 19 of the required 30 pristine scored games, with no protocol error and no qualifying production calibration. Current freshness, independent calibration, and prospective evidence gates remain closed. Keep `projection_ready=false`; no retrospective substitutes.
