# Ghost6 opportunity × explosive-play intelligence — 2026-12-16

Research only. `projection_ready=false`, `production_weight=0.0`. Does not replace any simulation, baseline forecasts, existing frozen champion configuration, decision layer, or learning ledger.

**Integration.** `engines/matchup12/opportunity_explosive.py` consumes the existing `volume_efficiency` forecast (expected targets/carries) without a second volume/yard adjustment. It offers:
- A native path from existing grid target events, weekly roster, QB-charted dropbacks and drives, designed rushing plays. Uses weeks strictly before the prediction week. It calculates receiving 20+/30+ rates per target (not per completion), expected counts, position/zone YPT, target destination distributions, QB-player target share, measured blitz-conditioned release share, targetable-dropback rate and sack rate mixed using the opposing defense's charted blitz rate, drive plays, and position-specific rushing YPC and explosive runs. 30+ is nested in 20+. QB/receiver samples, opponent samples and fallback profile source are exposed. Missing/undersampled QB/blitz inputs are null. No route/alignment claims or true pressure rate from blitz-only data.
- A distinct cached proxy path from previous player-game counts (including 12 target-destination buckets). This estimates overall 20+ per target and positional YPT/rush YPC; zone overlap measures target concentration, not yards allowed by zone; QB EPA × blitz propensity is an interaction, not measured pressure response. No 30+ claim. Cache starts in week 3, so early history is missing. Missing features remain null in exports. Only in the research model matrix are they imputed by earlier training medians with missing indicators. No postgame values from the prediction week enter these new features.
- The existing scouting report entry point has an opt-in `--opportunity-explosive-out NEW.csv` argument. It exports native research columns only; default behavior and production outputs unchanged. It is not a new workflow or automatic learning trigger. Existing report command behavior (including its own pregame freeze) is unchanged. Export refuses overwrite.
- The standalone replay CLI uses the existing model matrix, logistic fit and ridge mean; it compares feature sets on a common candidate set. It has an opt-in native champion-family reconstruction (requires full source dependencies; exact frozen ranking parity must be verified).

## Reproduce
```bash
python -m unittest discover -s engines/matchup12/tests -p 'test_opportunity_explosive.py' -v
python -m engines.matchup12.opportunity_explosive_replay \
  --cache-dir runs/matchup12 --out /tmp/ox-cached-new \
  --live-card runs/matchup12/pregame_2026_wk15/players.csv
# On a complete repo data checkout:
python -m engines.matchup12.opportunity_explosive_replay \
  --cache-dir runs/matchup12 --native --out /tmp/ox-native-new
# Optional native companion card:
python -m engines.matchup12.report --season 2026 --week 15 \
  --opportunity-explosive-out /tmp/ox-native-card-new.csv
```

## Executed evidence
Cached artifacts from PR #316/#334 stack and independently deduplicated PR #329 rankings, pinned via SHA256 in results.json. Replayed 4,855 player-game rows (2025) and 3,563 (2026). Fit using only previous weeks' rows; top 10 per week, original breakout flag. Historical data has same-game eligibility, QB identity, absence/weather/market assumptions; these are *retrospective diagnostics*, not clean point-in-time results. Frozen champion reference has all 1,826 unique identities in the same cached 2026 Weeks 9–14 evaluation universe. Cache model baseline lacks exact champion injury components, hence 29 rather than 31.

| Configuration | 2025 W9–18 | 2026 W9–14 |
|---|---:|---:|
| Existing usage + volume/efficiency | 29/100 | 29/60 |
| + expected 20+ receptions | 28/100 | 29/60 |
| + position YPT and 12-zone target concentration | 27/100 | 30/60 |
| + QB quality × blitz propensity and rush context | 27/100 | 30/60 |
| Frozen champion reference | not replayed | 31/60 |

Full proxy 2026 WR 12/24 vs baseline 13/29; RB 18/36 vs baseline 16/31. Shifted selections toward RBs, did not add WR hits and did not select TEs in either configuration. One net additional hit vs 29 baseline; **not** better than the 31 champion. 2025 regressed by two hits. No promotion. 37/60 and 40/60 remain targets, not measured outcomes. Previous oracle using actual opportunities is not a legitimate forecast.

11 new unit tests passed (synthetic native event fixtures + cache chronology). Draft Week 15 card of 344 candidates was processed by the proxy using earlier rows, not a live price/active roster lock, not an official prediction. Full native real-data replay, full repository suite, Render, and autonomous postgame/recall were not executed in this isolated environment. The raw PBP connector retrieval failed (transport / 404); only committed cache artifacts were available. Unit tests exercise the native formulas, not provider integration. No claim of an applied lesson.

## Required next acceptance
1. Run native replay on complete data, verify exact 31/60 champion parity on identical identities, and report coverage of 20/30+, QB targetable/blitz samples, pressure and position/zone data. Acquire point-in-time verified active/start status, actual pregame forecasts, measured route/archetype/alignment and direct pressure/coverage charting. No treating target destination as route.
2. Lock new challenger inputs and spec before kickoff, keep existing frozen scoreboard unchanged, evaluate prospectively on untouched games once final with no retuning on the evaluation. Report selection precision and calibration by position, mean RMSE and failure attribution; require clear out-of-sample improvement before promotion.
3. For postgame learning, register forecast identity, input timestamps, version, evidence coverage, missed opportunities versus explosive conversion, and outcome in existing learning orchestration. A hypothesis with incomplete source evidence is advisory; an active lesson requires chronological holdout improvement and durable memory readback. This PR does not write the memory store, claim an autonomous trigger, or certify production.
