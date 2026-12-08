# Addendum A1 to PREREGISTRATION_R2.md: X rushing-tail tests on elite backs (Rico t561u), refs NFL-75

Committed before any elite-subset number is computed. The models are unchanged: X_script (round-1 reference), P1b
carries, P2a short/explosive mixture, P2b (+eta_game, beta_vol), and mc as the baseline. The rows are the same
round-2 2024 weeks 10-18 rows (built 2026-12-02, `runs/eq_vwx_r2/`), restricted to the subsets below.
**Label for every 2024 number: second-look holdout (block previously viewed).** For subset A, also: **hindsight-selected.**

## Subset A: Rico's named list (hindsight-selected)
Derrick Henry 00-0032764, Tony Pollard 00-0035261, Bijan Robinson 00-0038542, Kyren Williams 00-0037840,
D'Andre Swift 00-0036275, Jonathan Taylor 00-0036223, Jahmyr Gibbs 00-0039139, Chuba Hubbard 00-0036555,
Alvin Kamara 00-0033906, Omarion Hampton 00-0040666 (2025+ only; a 2025 rookie, so he has no 2024 rows).
"Malangai": the closest name in `fixtures/players.parquet` is **Kyle Monangai** (00-0040236, CHI, 2025 rookie). That is a phonetic
match, not a confirmed one. He is included only in the 2025 fit rows, he has no 2024 rows (so the 2024 score is unaffected), and the report
flags this for Rico. David Montgomery is NOT added (no evidence he was meant).

## Subset B: rule-based, pre-game only (fixed here)
For a row in season s, week w, use only season-s plays from weeks < w. The prior-season version of the rule is UNAVAILABLE
for 2024 rows, because 2023 play-by-play is not in the repo; using the current-season pre-game window keeps 2024 and 2025 symmetric.
Carries = designed runs (rush_attempt, excluding scrambles and kneels). A back is elite at (s, w) if
  (games with >= 1 carry >= 4 AND rush yds per such game >= 65 AND carry share >= 0.50), where carry share = his carries /
   his team's designed runs in those games, OR
  (carries >= 50 AND shrunk explosive rate p = (n_{>12} + 80*league)/(n + 80) >= the 75th percentile of p among all backs
   with >= 50 carries at the same cutoff).

## Fits (both reported)
* F1, reuse: `fit_r2.json` unchanged (all-back 2025 weeks 10-18 fit).
* F2, elite refit: re-choose only the P2b grid (sigma_eta in {0, 0.2, 0.4, 0.6, 0.8} x beta_vol in {-0.2, -0.1, 0, 0.1, 0.2}) by
  the lowest mean LLc on 2025 weeks 10-18 rows of the same subset (A or B, with the same rule applied in 2025). P2a has no tuned parameter
  (k = 80 is fixed), so it is identical under F1 and F2. Run models, roles and gamma/delta stay as in fit_r2.json.

## Metrics (per subset, 2024 weeks 10-18)
n rows and n games; for mc, X_script, P2a, P2b(F1) and P2b(F2): LL at line+0/+10/+20/+30, LLc, CRPS, line+20 calibration slope,
and the empirical line+20 hit rate vs the mean predicted P(> line+20). Deltas: P2a vs X_script, P2a vs mc, P2b vs P2a, P2b vs mc,
and X_script vs mc, each with a 90% paired game bootstrap (B = 2000, seed 7) and a 90% game-bootstrap CI on the slope.
Gate (from PREREGISTRATION_R2, targeted = line+20): LLc or LL20 hi90 < 0, LL0 hi90 < +0.002, CRPS hi90 < +0.05. Report-only:
no subset result changes a default, and nothing goes to production.
**Small-n warning:** any subset with < 60 rows or < 30 games is flagged LOW-N; its CIs are wide and the gate is not decisive.

## Explosive-rate stability
For the backs in A, and for the backs in B (any back-season flagged at least once), plus all backs with >= 100 carries as context:
per back-season (2024 and 2025, regular season), the explosive rate (> 12 yds, and >= 20 yds as a supplement) in odd-week vs even-week
carries. Report the Pearson correlation across back-seasons, the Spearman-Brown full-season reliability 2r/(1+r), and n back-seasons.
