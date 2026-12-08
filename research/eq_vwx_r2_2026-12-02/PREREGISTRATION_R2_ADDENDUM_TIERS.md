# Addendum A2 to PREREGISTRATION_R2.md: A/B/C tiers for RBs and receivers (Rico t562u), refs NFL-75

Committed before any tier or named-list number is computed (the A1 script was interrupted before producing output, and no
results file exists). A1 (`PREREGISTRATION_R2_ADDENDUM_ELITE.md`) still stands. A2 adds receivers and the tiering.
Ceiling follows Rico's definition: P(> line) and P(> line+10/+20/+30), not 120+ yard games.
Every 2024 number is labelled **second-look holdout (block previously viewed)**. Named lists are labelled **hindsight-selected**.

## Named (hindsight) lists
* RBs: the A1 list plus **Jacory Croskey-Merritt** 00-0040242 (Rico's "Jacoby Merritt as a running back"; a 2025 rookie, so no 2024 rows).
  "Malangai" stays flagged: the best match is Kyle Monangai (phonetic only, a 2025 rookie, so no 2024 rows).
* Receivers (all matched by exact name in fixtures/players.parquet): Matthew Golden 00-0040667, Christian Watson 00-0038124,
  Puka Nacua 00-0039075, Davante Adams 00-0031381, Jaxon Smith-Njigba 00-0038543, Amon-Ra St. Brown 00-0036963,
  Drake London 00-0037238, Trey McBride 00-0037744, Michael Wilson 00-0038559, Emeka Egbuka 00-0040129,
  Tetairoa McMillan 00-0040124, Jalen Coker 00-0039491, Brock Bowers 00-0039338, Tre Tucker 00-0038563 ("Trey Tucker"),
  DeVonta Smith 00-0036912, Stefon Diggs 00-0031588, Malik Nabers 00-0039337, Isaiah Likely 00-0037838.
  Golden, Egbuka and McMillan are 2025 rookies, so they have no 2024 rows.

## Rule-based tiers (pre-game only; fixed here)
At each cutoff (season s, week w), use only season-s plays from weeks < w. 2023 play-by-play is not in the repo, so a prior-season
rule is UNAVAILABLE for 2024. Yards per route is UNAVAILABLE (there is no 2024 participation file).
* **RB** (rushing rows). Eligible: >= 4 games with a carry and >= 30 carries. Percentile ranks among eligible backs at that cutoff of
  (a) rush yds per game with a carry, (b) carry share = carries / team designed runs in those games, and (c) shrunk explosive-run rate
  (n_{>12} + 80*league)/(n + 80). Composite = mean of the three ranks.
* **Receivers** (receiving rows: WR/TE/RB). Eligible: >= 4 games with a target and >= 20 targets. Ranks among eligible pass catchers of
  (a) rec yds per game with a target, (b) target share = targets / team targets in those games, and (c) shrunk explosive-catch rate
  (catches >= 20 yds + 60*league)/(catches + 60). Composite = mean of the three ranks.
* Tier A = composite >= its 90th percentile among eligible players at the cutoff; B = 65th to < 90th percentile; C = everyone else, including ineligible players.

## Models per tier (round-2 fit F1 reused; no refit per tier)
RB rows: mc, X_script, P2a, P2b. Receiver rows: mc, W_vol, P3a, P3b (only as P4's parent), P4.
Comparisons: X_script vs mc; P2a vs X_script; P2b vs P2a; W_vol vs mc; P3a vs W_vol; P4 vs P3b; plus each candidate vs mc.

## Tier-as-covariate test (vs the pooled version; no tuned parameters)
The ratio below is computed point-in-time at the cutoff from the current-season pre-game window: tier pool / all-player pool.
* **X_script_tier:** the back's shrunk YPC target becomes league YPC x (tier YPC / all-back YPC) (k = 60 unchanged). It uses the same
  carries as X_script. Compared with X_script.
* **P2a_tier:** the p_exp shrink target becomes league p_exp x (tier explosive rate / all-back rate) (k = 80 unchanged). Same carries as P2a.
  Compared with P2a.
* **P3a_tier:** the receiver's per-catch shrink target becomes position mean x (tier per-catch mean / all pass-catcher mean), with variance
  x ratio^2 (k = 30 unchanged). Same targets/catches as P3a. Compared with P3a.

## Metrics, gate and warnings
Per tier, per named list, and overall: n rows, n games, LL at line+0/+10/+20/+30, LLc and CRPS deltas; line+20 calibration slope; and
the empirical vs mean predicted line+20 hit rate. All CIs are 90% paired game bootstrap (B = 2000, seed 7). The slope also gets a game-bootstrap CI,
and the hit rates get a game-bootstrap CI of (empirical - predicted).
Gate as PREREGISTRATION_R2 (targeted = line+20): LLc or LL20 hi90 < 0, LL0 hi90 < +0.002, CRPS hi90 < +0.05. Report-only.
**LOW-N** flag: < 60 rows or < 30 games. Nothing goes on in production; projection_ready = false.
