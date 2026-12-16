# Breakout accuracy mission (research only)

Base: PR 316 head c222bb442abd6833e51e228ff8419e5338448a2f. Latest compatibility artifact: 22/60 vs 22/60 baseline. Earlier audit is a different run (26/60 vs 23/60); do not mix. Historical audit weeks 4–14 tags 59/117 false negatives volume and 58 efficiency; 50/68 false positives efficiency. Taxonomy is heuristic, not causal proof.

Priority: freeze top-10 definition and candidate universe; audit labels (WR/TE >110 receiving yards OR >22 PPR), actual-snap selection leakage, game-time weather leakage, and missing-value zero fill. Report fixed-k precision and recall, calibration and positional/market-specific outcomes. Do not improve apparent accuracy by lowering thresholds or selecting fewer calls. Targets 45%, 48%, 50%, approximately 62% (37/60 = 61.7%) are aspirational, not validated.

Run matched oracle diagnostics with actual attempts, targets, routes, availability, game script and conversion separately and jointly; diagnostic future inputs must never reach pregame features. Compare actual opportunity ceilings, identify preventable false negatives and false positives, then train chronological opportunity and efficiency stages separately. Test context features absent from F.ALL, direct QB-receiver-zone conditional allocation vs product of marginals, position-specific zone estimates with hierarchical shrinkage, recent role change detection, and no-target games. Use untouched seasons/weeks, game-clustered intervals and matched baselines. Report precision@3/5/10, coverage and market-specific MAE/CRPS/calibration. Preserve mandatory recall and production gates.

## Route sources verified via Firecrawl

- https://sumersports.com/players/wide-receiver/ returned HTTP 200, updated 2026-12-14 14:44 ET. Public season rows include total routes, receptions, yards, share, aDOT, TPRR, YPRR. Examples Evans 220 routes/640 yards/0.29 TPRR; Allen 322/591/0.25; Samuel 197/424/0.22; McConkey 249/533/0.22. These are source-reported rounded season values, not weekly records or verified alignment. Page exposes weekly and situational controls; verify returned filters, scope, team splits and denominator before ingestion.
- https://www.nflsavant.com/leaderboard?tab=routes explicitly defines route share as targeted routes only, not all routes run, starting 2016. Page returned loading state rather than player rows; authorized dynamic retrieval remains required.
- https://nextgenstats.nfl.com/ exposes individual route charts; verify coverage and whether chart depicts only targets/catches before extracting.
- https://www.nfl.com/news/next-gen-stats-intro-to-new-route-recognition-model defines wide/tight/backfield route taxonomy; not a full current dataset.
- https://receptionperception.com/ and https://www.pff.com/news/nfl-best-wide-receiver-on-each-route-in-2025 offer charted profiles; verify authorized access and current season coverage. No paywall bypass.

Build normalized source adapters (stable player/game ID, as-of time, source, route denominator, coverage, alignment, target destination, null reason). Preserve raw snapshots where permitted. Never infer slot from middle lane or route-specific TPRR from target share. No live provider ingestion yet.

## Display
fine_grid.py provides 30 descriptive cells (3 lanes x 10 air-yard bins, including behind LOS, 0–4, 5–9, 10–14, 15–19, 20–24, 25–29, 30+). Expose absolute yards, targets, completions, raw and shrunk YPT, same-zone league comparison and gray insufficient data. Retain coarse model grid; no unvalidated fine-grid weight. Next wire into actual dashboard with metric, period, position, QB/player, route and alignment selectors; no invented cells. Source audit, test execution, dashboard integration, acquisition and oracle evaluation are outstanding. No readiness change.
