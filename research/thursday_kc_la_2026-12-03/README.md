# KC@LA, Thursday 2026-12-03 (8:15 PM ET): personnel scenarios (research only, projection_ready=false)

Six independent personnel scenarios, **not weighted**, each run through sim_v7 (mc, gr; bias = mc recalibration, not a
separate method), spatial (sp) and DOOE at 100,000 trials. Run `runs/thursday_kc_la_20261202T1704Z/` (17:04-17:38 UTC),
data cutoff 2026-12-03. Commands: `run_thursday.sh`; tables: `summarize_scenarios.py` -> `out/`.

| scenario | assumption | evidence |
|---|---|---|
| S0 engine default | board + roster as on main (#199) | dashboard/data/2026_13_KC_LA.json |
| S1 Walker full | Walker at pre-absence share: carry .815, target .150 | FP Mon/Tue, Reid "expected to play" |
| S2 Walker V median | pre-absence share x Equation V FP|RB median (0.71 carries, 0.74 targets) | research/eq_vwx_2026-12-02/v_model_2025.json (cell n=11) |
| S3 Walker V P25 | x P25 (0.44 / 0.46) | same |
| S4 Kyren out | Kyren Williams excluded, KC side as S2 | toe, limited; contingency only |
| S5 Walker out | Walker excluded | contingency only |

Every scenario's evidence citations are in `personnel_scenarios.json`; the same file feeds all engines.

## What it shows

* By default sim_v7 dilutes a player back from a multi-week absence (board/last-five priors count the missed games):
  Walker ~9 carries, rush yds median 41, P(over 61.5) .29. At his full pre-absence share: median 85, P(over) .69;
  V-median: .44; V-P25: .19. Spatial and DOOE move the same way (sp medians 54 / 83 / 57).
* Emmett Johnson absorbs the difference: P(over 20.5 rush) .51 default, .13 at Walker-full, .79 with Walker out.
* Kyren out moves Corum P(over 71.5 rush) from .24 to .54; Kyren in, nothing else on LA moves.
* sim_v7 GR (drive replay) does not take workload shares, so its Walker numbers do not change across S0-S3 (documented limit).

Full per-player, per-engine quantiles (p5..p95, mean) and the exact-line over/under/push per book are in
`out/kc_la_all_players_by_scenario.csv`; side-by-side medians in `out/kc_la_scenarios.md`.

## Venue and weather

SoFi Stadium: fixed translucent roof, open sides. NWS hourly (sources/): 61-66F, wind 5 mph, 38% light rain. No weather
adjustment (backtest: only wind >= 15 mph matters).

## Re-run triggers

Final Wednesday report (~21Z Dec 2) and official inactives (~90 min before kickoff, ~23:45Z Dec 3, Rico's rule):
if Royals is ruled out add him to `exclude_add` in every scenario; if Kyren or Higbee is out use S4 / add Higbee.

## Final Wednesday report check (2026-12-02 21:30 UTC)

* KC: Walker (groin) no game status, returns (S1-S3 cover his workload). Royals (ankle) OUT; he was not among the
  modeled players in any scenario (no recent usage), so excluding him changes nothing. OL Trey Smith and Jaylon Moore
  OUT, Ezeudu questionable: individual linemen are not modeled, no adjustment.
* LA: Kyren Williams and Higbee no designation (S4 is now a contingency only); C Coleman Shelton OUT (not modeled).
* Sources: chiefs.com Week 13 report; arrowheadpride.com final report (12-02 1:30 PM ET); therams.com Week 13 report;
  Schefter on Kyren/Higbee.
* No scenario input changed, so no re-run. Next re-run trigger: official inactives ~90 min before kickoff.

Sunday QBs, same check: Purdy limited Wednesday (ankle); Beck (back) did not practice and LaFleur said Arizona is
preparing as if Slovis starts. Both conditional branches already exist; still not weighted.
