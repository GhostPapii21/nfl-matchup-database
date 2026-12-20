# Week 15 intel: what the team / quarter trends are worth (held-out, 2026-12-20)

Code: `analytics/week_intel/`. Week 15 output: `runs/week_intel_2026_wk15/` (`SLATE.md` to read).
Validation: `validation.json` (`python -m analytics.week_intel.validate`). Fit on 2018-2023, scored
on 2024-2026 (through Saturday of week 15). A team needs 4+ prior games that season. Lines are
nflverse reported closes.

| ID | Idea | Held-out result | Verdict |
|---|---|---|---|
| H1 | Last-5 ATS 4-1+ keeps covering / 1-4 keeps failing | hot 48.9% (n=186), cold 44.9% (n=196) vs 50%; cold flipped sign from dev (54.4%) | null: noise |
| H2 | Season over-rate 60%+ keeps going over | hot teams went over LESS: dev 42.5% vs 47.3% base (z -2.1), held 50.6% vs 55.0% (z -1.65) | hypothesis only (same direction twice, held-out not significant) |
| H3 | Season Q2 margin predicts next Q2 margin beyond the spread | MAE gain 0.0007 pts, CI [-0.0003, 0.0017] | null |
| H4 | "2nd-half adjustment" persists | MAE gain -0.0035, CI [-0.009, 0.002] | null |
| H5 | Last-5 opponent-adjusted scoring predicts points vs implied team total | gain 0.004, CI [-0.004, 0.012] | null |
| H6 | Beating implied team total last 5 carries | gain 0.001, CI [-0.003, 0.006] | null |
| H7 | Season Q1 points predicts next Q1 beyond implied total | gain 0.000 | null |
| F1 | Half of full-game close is a fair 1H total | 1,765 games: under 876, over 846, push 43 (50.9% under, z 0.72), median diff 0 | confirmed: unbiased reference (not a price) |

Plain reading: the market already prices every team and quarter trend this package displays. The
tables are useful to see *what happened*; none of them is an edge by itself. The one directional
lead (H2: hot-over teams regress against the total) is quarantined as a hypothesis.

All eight are stored as Ghost6 research intake
(`research/learning_memory/research_intake/week15_team_quarter_intel_20261220.json`, ingested by
`ghost6.intake.ingest_reconciled_intakes`): unique `lesson_id`, observation time, applicable
situations, confidence, evidence class (`confirmed_null_finding` / `research_hypothesis` /
`confirmed_structural_fact`), supporting and contradictory evidence, source evidence, numeric
weight 0, activation `quarantined`. They are recalled pregame for every team; no production weight changed.

## Missing sources / incomplete markets

See `missing_sources` in any game file. Short list: no sharp closing lines for most past games
(nflverse reported close used, book/time unverified); no 1H / 2H / quarter odds for any season; no
alt game-line ladders; week 15 injury file stale (roster status used, inactives post ~90 min before
kickoff); no 2026 route participation, measured pressure, coverage or alignment (paid sources);
no coordinator data; nflverse player weekly stats stop at week 5 (rebuilt from play-by-play instead).
