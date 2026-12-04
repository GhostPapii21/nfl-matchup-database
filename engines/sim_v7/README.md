# sim_v7 — three-method × three-script NFL simulation (research only)

**This is a new engine, not the original sim_v6.** The original is recovered verbatim in
`engines/sim_v6_recovered/` (blob `ab2144f03f6ca3b57950a1f2528e305193e723cd` verified, from
`research/matchup-database-local-2026-11-12@dc36f7f2`). It runs (100K, 1.1 s for one leg), but its `bias` mode
is the MC sampler with a per-market multiplier (same median and M as `mc` in the re-run), and it has no game-script
axis, so it cannot satisfy the 3×3 contract. Status of all outputs: `RESEARCH_ONLY_NOT_PROJECTION_READY`.

## Methods (genuinely different samplers)
| method | how it samples | correlation mechanism |
|---|---|---|
| `mc` | Team TD/FG ~ Poisson around market-implied points; per-team efficiency shock; shared pace; scores allocated to quarters; pass/rush volume from simulated margin (league-fitted log-linear slopes); Beta/multinomial target & carry shares; Beta catch rate; Gamma yards; TDs allocated from team TDs by red-zone share | player TDs ⊂ team TDs ⊂ points; QB yards = Σ receiver yards; volume follows margin; yards share the efficiency shock with points |
| `bias` | `mc` draws mapped through a per-market PIT recalibration map fitted on chronological walk-forward residuals (shrunk to identity by n/(n+K), K chosen on validation) | monotone per-draw transform → joint structure with team score preserved |
| `gr` | Possession engine: alternating drives on a 60-min clock (half-time possession switch); each drive resampled from the team's real last-8-game drives in the same state bucket (trail 8+/within 7/lead 8+) × half; each drive carries its real duration, points and every player's real production | everything comes from the same real drives, so script, score, quarter score and player lines are jointly empirical |

Scenarios (favorite perspective, disjoint, by rejection sampling until 100,000 accepted per cell):
`favorite_controls` H>0 and F≥10 · `competitive` |H|≤6 and |F|≤7 · `underdog_chases` H≥7 and F<10
(H = first-half margin, F = final regulation margin). `scenario_acceptance_rate` = that method's unconditional
probability of the script. **Line probabilities are conditional on the scenario.**

## Run
```bash
pip install pyarrow pandas numpy pytest
python3 -m pytest -q engines/sim_v7/tests                      # 7 tests
python3 -m engines.sim_v7.cli smoke                            # determinism check (2,000 trials)
python3 -m engines.sim_v7.cli run --slate 2026-11-29 --n 100000 --out runs/sim_v7_2026-11-28/out
python3 -m engines.sim_v7.cli run --game 2026_12_NO_CIN --n 100000 --out <dir>
# re-fit calibration
python3 -m engines.sim_v7.calibration backtest --season 2025 --weeks 5-18 --out bt25.csv
python3 -m engines.sim_v7.calibration backtest --season 2026 --weeks 3-11 --out bt26.csv
python3 -m engines.sim_v7.calibration fit --rows bt25.csv bt26.csv --out engines/sim_v7/calibration_v7.json
```
Python: `from engines.sim_v7.cli import simulate_game; doc = simulate_game("2026_12_NO_CIN", n=100_000)`.

## JSON contract (`records[]`)
`game_id, player_id, player_name, team, position, market, method, scenario, trial_count, seed, distribution
{p5,p10,p15,p20,p25,median,mean,sd,p75,p90,p95}, line_probabilities[{book,line,p_over,p_under,p_push}],
calibration_status, input_hash, source_cutoff, execution_status, scenario_acceptance_rate, raw_trials_generated`.
Player markets: QB `pass_att, pass_cmp, pass_yds, pass_td, rush_att, rush_yds, rush_td`; RB/WR/TE `targets,
receptions, rec_yds, rec_td, rush_att, rush_yds, rush_td, rush_rec_yds, anytime_td`. Game markets: team points,
total, home margin (with book spread cover), Q1–Q4 points, 1H points, `q1..q4_winner`, `1h_winner`,
`game_winner_regulation` (home/away/tie). `meta` carries players modeled, history game ids, excluded (Out/IR)
players, calibration artifact as_of, file sha256 provenance, runtime.

Inputs: nflverse pbp 2024, 2025, 2026 wk1-11 (`source_cutoff` 2026-11-24, exclusive), `dashboard/data/<game>.json`
(consensus spread/total, book prop lines retrieved 2026-11-27T04:26Z, injury lists). Nothing is written to a
database; nothing is promoted.

## Historical validation (actually executed, `calibration_v7.json`)
Train 2025 wk5–18 (17,173 rows) · validation 2026 wk3–7 (5,898) · walk-forward test 2026 wk8–11 (3,359 rows,
42 games). 16 games named in `*LOCK*.json` files excluded from every phase. Structural zeros (MC P90 = 0) dropped
using pre-game info only. Model inputs for week W use only plays before week W's first kickoff. K=200 selected.
`bias` column below = median − actual. Brier is at a **proxy line** (player's trailing median + 0.5), not a
sportsbook line — historical book prop lines were not available for this run.

| market | status | n | MAE mc / cal / gr | bias mc / cal / gr | CRPS mc / cal / gr | Brier mc / cal / gr | 80% cov mc / cal / gr |
|---|---|---|---|---|---|---|---|
| pass_att | VALIDATED | 70 | 7.22 / 7.30 / 8.31 | 2.45 / 1.73 / 0.16 | 5.50 / 5.39 / 6.06 | .244 / .243 / .268 | .76 / .79 / .70 |
| pass_cmp | VALIDATED | 70 | 5.56 / 5.15 / 5.73 | 2.64 / 1.32 / 0.19 | 4.20 / 3.94 / 4.24 | .273 / .250 / .271 | .71 / .79 / .73 |
| pass_yds | VALIDATED | 70 | 71.0 / 70.7 / 69.3 | 8.8 / 4.9 / −10.3 | 51.3 / 50.9 / 51.1 | .281 / .278 / .264 | .79 / .70 / .67 |
| pass_td | EXPERIMENTAL_UNVALIDATED | 70 | 1.03 / 1.02 / 1.06 | −.23 / −.23 / −.20 | .742 / .736 / .705 | .260 / .261 / .247 | .94 / .94 / .89 |
| targets | EXPERIMENTAL_UNVALIDATED | 569 | 1.77 / 1.76 / 1.93 | −.63 / −.25 / −.58 | 1.33 / 1.32 / 1.43 | .237 / .237 / .245 | .89 / .88 / .81 |
| receptions | EXPERIMENTAL_UNVALIDATED | 569 | 1.39 / 1.37 / 1.48 | −.41 / −.15 / −.42 | 1.04 / 1.03 / 1.11 | .227 / .227 / .247 | .92 / .90 / .81 |
| rec_yds | VALIDATED | 569 | 19.1 / 18.9 / 19.9 | −8.9 / −5.3 / −7.7 | 14.25 / 14.15 / 14.88 | .244 / .243 / .259 | .85 / .86 / .77 |
| rec_td | EXPERIMENTAL_UNVALIDATED | 320 | .263 / .266 / .281 | −.26 / −.26 / −.19 | .211 / .212 / .227 | .160 / .160 / .171 | .98 / .98 / .93 |
| rush_att | VALIDATED | 406 | 2.40 / 2.43 / 2.52 | −1.11 / −1.26 / −1.07 | 1.82 / 1.82 / 1.95 | .266 / .261 / .235 | .87 / .89 / .81 |
| rush_yds | EXPERIMENTAL_UNVALIDATED | 406 | 12.2 / 12.3 / 12.9 | −6.4 / −7.2 / −5.0 | 9.48 / 9.48 / 10.03 | .225 / .223 / .226 | .84 / .85 / .77 |
| rush_td | EXPERIMENTAL_UNVALIDATED | 156 | .353 / .357 / .372 | −.25 / −.25 / −.19 | .256 / .258 / .277 | .177 / .175 / .190 | .99 / .99 / .94 |
| team_points | EXPERIMENTAL_UNVALIDATED | 84 | 8.32 / 8.20 / 8.21 | −1.27 / −.18 / .45 | 6.12 / 6.09 / 5.94 | .251 / .253 / .248 | .87 / .81 / .75 |

Favorite-win Brier: validation (75 games) MC .236 / GR .259; test (42 games) MC .213 / GR .189. 2026 wk7+
schedule rows have no spread/total in `games.csv`, so MC used derived (non-market) implied points there — this
understates MC in the test phase (mean p .55 vs observed .81).

Read honestly: calibration gains are small; GR is under-dispersed (80% coverage ~.77); MC TD and yardage
markets are over-dispersed (coverage > .80). QB markets rest on only 70 test QB-games; this is research
execution, not certification.

## Defensive integration (sim_v7.1.0)
- QB coverage/pressure/blitz factors from board splits (commits ba5d34a / 70d5198 / 08bc8c1).
- Player-specific coverage target allocation from Sharp man/zone/MOFO/MOFC, board opportunity shares,
  NGS cushion/separation/air yards, and aggregate defender allowed rates. Play-level coverage assignment
  remains `MISSING` (not invented).
- Pressure-induced QB scrambling separated from designed QB runs (nflverse `qb_scramble` / `sack`).
- Game Randomness opponent-defense reweighting of historical drives + points/yards factors.
- TD allocation uses RZ/goal-line proxy usage and defensive allowances; `pass_td` ≥ Σ modeled `rec_td`.
- Exhaustive `residual` scenario collected beside the three primary scripts; unconditional market
  probabilities mix scenarios by actual acceptance frequencies.
- Calibration labels after defense: `EXPERIMENTAL_UNVALIDATED_DEFENSE_CHANGED` (prior VALIDATED not inherited).
- Sunday pipeline (`sunday/stack.py`) executes sim_v7 automatically and writes `sim_v7_receipt.json` +
  `sim_v7_completion_receipt.json`. Set `SUNDAY_SIM_V7_N` to override trial count.

Adjusted Sunday slate outputs: `runs/sim_v7_defensive_adjusted/out/` (verification JSON beside it).

## Known limitations / blockers
- Special-teams/defensive TDs beyond drive-level "Opp touchdown"/safety are not modeled; roles that changed
  inside the 8-game window are under-weighted.
- No overtime in either sampler; full-game winner is regulation (tie reported).
- Historical sportsbook prop lines not wired into validation (proxy line used).
- Monday CAR@TB not run (Sunday slate only); Thursday/Friday wk12 games excluded (already played).
- Play-level FTN/PFF coverage assignments are unavailable on free 2026 participation data.


## Opportunity-first probability chain (SIM V7.2 research only)

The independent team play/pace/game-script sampler determines offensive dropbacks and
rush attempts. Measured pregame board opportunity shares (GSIS IDs, source cutoff)
then blend with historical player Beta target/carry shares, preserving an explicit
unallocated other-player bucket. Coverage adjusts target allocation *before*
completions, yards and red-zone TDs. Pressure modifies QB throws/sacks/scrambles
*before* targets. Defensive positional response adjusts catch and yard efficiency.
Outputs remain per-method and per-scenario; they are not promoted to production.

Pipeline: kickoff + injury/active status -> team plays and pass/rush tendencies ->
QB pressure/scramble -> player target and carry opportunities ->
coverage receiver assignment priors -> receptions/yards ->
red-zone/goal-line TD allocation -> game-script filtering ->
unconditional probability mixtures -> line joins -> calibration gate.

Volume and efficiency must never be conflated: more targets cannot by itself raise
YPR or catch probability. Coverage and opportunity both contribute once to
allocation; board baseline target shares are not applied twice. If route
participation, snap counts, personnel grouping, or defender route assignments
are unavailable, they remain missing, not fabricated. The current simulated
opportunity priors affect parametric MC and bias draws; historical drive-resampling
GR still requires an explicitly validated role-transition adjustment and is **not**
certified as opportunity-integrated. This revision changes distributions,
invalidates prior holdout validation, and requires a fresh test/acceptance run
before any production promotion.


## V7.3: one-shot game trigger and five-game opportunity (experimental)

`simulate_game(game_id)` loads the pregame board and nflverse historical context
once, then exposes `meta.orchestrator_trigger` with per-team evidence status
for 26 requested checks: weather; home/road and rest; last-five targets,
receptions and catch rate; routes and personnel; man/zone/shells and pressure/
blitz; secondary aggregate allowances; CB route assignments; WR, TE and RB
defense allowed; rush lanes; team scoring, third-down conversions and red-zone
rates and player touches; QB vs-blitz and pass zones; injuries and inactives;
player target and carry shares; and sportsbook line presence.

**Actual MC/Bias engine changes:** The five most recent *team games* are
included even if a player has zero targets. Targets/team pass attempts and
carries/team rush attempts form a partial-weight historical share prior
(before the target/carry multinomial draw). Recent catch rates with at least
10 targets add a 20% shrinkage component to reception probability, after
targets are allocated and before receiving yards. This does not create
extra offensive plays or double-count game script. Empirical drive replay
(`gr`) does not independently reweight player-role shares; it remains
experimental.

The matchup report includes each receiving player's last-five sample,
target share, catch rate and YPR, model-generated target median, and the
*illustrative* catches and targets required for 50/80/100 yards. These
arithmetic requirements are **not hit probabilities**. True prop
probabilities need new scenario simulations, real book lines, and holdout
calibration after the V7.3 change.

**Important limitation:** `ONE_SHOT_LOCAL_GAME_CONTEXT` is one pipeline
invocation reading already-staged local files. It is **not** a real-time
download of injuries, weather, personnel or odds. In particular,
`receiver_routes_participation`, `offense_personnel_packages`,
`secondary_route_assignments` and `verified_official_inactives`
remain MISSING for NO–CIN. Do not claim actual shadow coverage or DB
field side; do not turn stale source inputs into current observations.

The fail-closed slate verifier requires a version-correct simulation,
12 method/scenario cells, matchup report, per-team five-game sample
and orchestrator evidence receipt. It records missing feeds separately.
Previous V7.2 100K runs are *historical evidence*, not proof that V7.3's
new probability distributions are calibrated.

### Sunday weather refresh (added November 28)
The scheduled worker now calls `python tools/refresh_game_weather.py
--slate 2026-11-29 --out <audit>` before the smoke test and simulation.
It fetches public NWS hourly forecasts for the exact kickoff hour, writes
UTC retrieval timestamps to each local staged game board, and records
individual success/UNAVAILABLE/REFUSED results in the audit file. A separate
`weather_forecast_fresh_12h` trigger check prevents stale forecasts from
being mislabeled fresh. Invalid/failed responses do not replace existing
board data. First online test: eight of ten games refreshed; ATL_MIN and
NE_LAC lack compatible NWS hourly endpoint fields in their staged boards.
This **does not** re-fit or introduce weather-adjusted V7 efficiency
coefficients; earlier rain scenarios must not be labeled re-executed.


## Advanced game scouting: Sharp, NGS and PFF (2026-11-28)

Every `sim_v7.3.0-opportunity-last5` output now contains
`meta.advanced_scouting[team]` and a matching matchup-report section:

- **Available, measured**: NFL NGS passing `avg_time_to_throw`,
  `avg_intended_air_yards`, `avg_completed_air_yards`, completion above
  expectation; NGS receiving `avg_intended_air_yards` (targeted aDOT),
  separation, cushion and target air-yards share; opponent coverage and
  pressure rates from the existing Sharp/board feed.
- **Available, historical only**: 2025 offensive 11/12/21 personnel usage,
  target share by position in each grouping and opponent base/nickel/dime
  response from `data/historical/derived_tables/nfl-personnel-2025-2026.csv`.
  This file currently contains *2025 participation*, **not verified 2026
  personnel**. It cannot establish tomorrow's alignment or formation usage.
- **Schema defined, source not connected**: licensed PFF protection,
  blocking efficiency, QB first-read and receiver routes/depth. PFF exports
  are *not* present. The model reports `MISSING_LICENSED_EXPORT` instead
  of zero or an estimated metric.

When you have permitted PFF exports, place normalized, licensed CSVs in:

```
data/licensed/pff_qb_passing_2026.csv
  season,week,player_gsis_id,source,captured_utc,first_read_target_rate,avg_time_to_throw
data/licensed/pff_receiving_routes_2026.csv
  season,week,player_gsis_id,source,captured_utc,routes_run,route_depth
data/licensed/pff_pass_blocking_2026.csv
  season,week,team,source,captured_utc,pass_blocking_efficiency
```

These are **normalized import contracts**, not a claim that PFF exports
necessarily use these exact headings. Convert any legally obtained PFF
export explicitly with the true source/collection time and GSIS or team
crosswalk. The adapter checks season/week, source provenance and IDs,
rejects future weeks, and does not scrape or bypass paywalls. Export data
remain a separate evidence tier; numerical SIM coefficients are unchanged
until new interaction weights are calibrated on chronological holdouts.
Missing inputs or old data cannot produce a passing protection or
first-read edge.

Per-game output and acceptance include the advanced evidence status
for *both* offenses. NGS 2026 passing/receiving files in the repository
currently lag the planned Week 12 kickoff, with Burrow available through
Week 8 and Shough through Week 7 in the NO–CIN audit. Label as historical,
not current-week coverage, depth or protection.


## V7.3.1 research price evaluation: actual FanDuel + DraftKings

The SIM output now includes `meta.sportsbook_price_comparison` and a matching
`<game_id>.fanduel_draftkings_prices.json` beside each simulation result.
Quote inputs come from `dashboard/data/<game_id>.json.books.markets` with the
**specific book's** price, quoted line, Over/Under odds, source, and capture time.
The runner attempts a bounded, no-credential refresh from the repository's
existing `pregame.sportsbooks` direct-public workflow; a refused/timeout
provider is recorded and older quotes stay stale. The import merges only
valid, two-sided, same-line pairs returned by `pregame.direct_books.books_block`.

For each **matching player/market/book/line** and each MC/Bias/GR
unconditional probability distribution, the audit computes:
- Bookmaker's *raw* break-even implied probability from American odds;
- No-vig fair market Over and Under percentages and the hold/overround;
- Model conditional no-push probability for comparison at the exact line;
- Push-aware research expected profit per dollar:
  `P(win) * net_profit_at_price - P(loss)`, with pushes returning the stake;
- Original timestamp, quote age, source provenance, and missing/stale flags.

**No unvalidated edge is ever actionable.** This is not probability
calibration. No-vig market prices provide a baseline for comparison, not
ground truth: training/calibration require the *same exact version* of
pregame simulated distributions, matched historical FanDuel/DraftKings
timestamped prices, correctly settled outcomes, strictly chronological
training/validation, and untouched final holdouts. Existing V7.0 PIT maps
cannot validate V7.3. Nor may historically frozen evaluation games be used
for fitting. Raw, positive-looking EV from an experimental distribution
must not be described as proven profit.

The Sunday runner's `V72_PRICE_FETCH_TIMEOUT` default is 210 seconds.
The bounded refresh remains research-only and never bypasses geolocation
or provider access refusals; if no fresh quote arrives, the quote and
source gates stay `MISSING` or `STALE`.


## Market intelligence, tickets/handle, and closing-line value (2026-11-28)

Reusable market identifiers in `market_clv.SPORTS` cover NFL, NBA, NCAAF,
NCAAB, WNBA, and MLB. NFL is currently integrated; other sports require their
respective outcome, game-ID, timestamp, and bookmaker adapters.

**CLV must not be fabricated from a single quote.**
`market_clv.evaluate` requires an earlier same-book entry and a same-book
last pre-kickoff closing quote captured within 30 minutes of scheduled kickoff.
An observed early quote at least four hours before kickoff is not necessarily
the sportsbook's TRUE opening price. A board-provided pseudo-book called
`open` is excluded entirely; source capture timestamps are not sportsbook
last-update timestamps. Moneyline CLV uses the two-sided, no-vig closing
probability and entry odds to compute closing-market expected value.
Spread/total point movement uses directionally correct signed handicaps and
is never called price-adjusted EV if both the juice and point line change.
Pushes and book-specific settlement matter for realized returns.

**Existing 16-game snapshot limitation:** 28 locked snapshots contain actual
pregame sportsbook prices for 16 games, but the historical audit checks
262 book/market/side series and finds **zero verified same-book closing
observations** within the close window. No numerical CLV hit rate is
reported; missing close is NOT a loss. Historic win, spread and total Brier
scores remain valid descriptive results but don't establish CLV.
See `python -m engines.sim_v7.market_clv_archive --out /tmp/clv.json`.

**Current Sunday:** The runner now invokes
`python -m tools.capture_market_books --slate 2026-11-29
--out "$OUT/market_snapshot.json"` after the sportsbook refresh.
The direct observed quotes in the ten game boards are captured with
per-board SHA-256, source timestamp, bookmaker and market, even when weather
is missing (kickoff is derived from game.date + America/New_York kickoff_et).
That JSON is LOCAL WORKER EVIDENCE ONLY unless separately uploaded to an
immutable, durable market data store. It is not a verified close. A continuous
capture worker/storage pipeline around opening, T-24h, T-4h, T-1h,
and T-30/T-15 minutes before kickoff, plus postgame grading, must be
operational before CLV can be measured reliably for all games.

**Public tickets/handle splits:** `market_clv.tickets_handle` requires
actual ticket and money-share percentages, named bookmaker/provider, UTC
retrieval timestamp, and source. No licensed authenticated splits feed has
been connected; this is `MISSING_VERIFIED_PUBLIC_SPLITS`. Anonymous
unattributed percentage widgets, unverified scraped percentages, or plain
price movement cannot be called sharp money.

**Historical context:** `historical_market_priors` computes 2016–2025
regular-season *completed* games using archived nflverse games.csv and excludes
the current forecast year to avoid lookahead. It excludes neutral-site
designated-home games from home-field splits. A positive `spread_line`
means the home side was favored by that many points (home ATS
= home_score − away_score − spread_line). Rates include winning,
covering, pushes excluded, double-digit/10.5+ favorites, and conservative
small-sample warnings. The nflverse game spread is a published
closing-consensus proxy with no verified book/timestamp, so cannot
independently certify CLV. Home/favorite tendency, betting popularity,
and line movement are not evidence of games being scripted.
Do not inject these empirical rates into V7.3 probabilities until
pre-registered, chronological, exact-engine calibration improves a
strictly untouched holdout over an appropriately selected baseline.


### Optional append-only sportsbook quote database

The Sunday runner now calls `tools.persist_market_quotes` after the market
snapshot capture. An existing sportsbook odds-history Render Postgres instance
is available, but **the NFL runner has not been configured with its DSN**.
The writer reports `NOT_CONFIGURED` and `durable: false` instead of claiming
stored history when `MARKET_HISTORY_DATABASE_URL` is absent. The schema
`market_quote_history` uses a SHA-256 fingerprint primary key to preserve
every separately timed book/market/side quote, prevent duplicates, and never
overwrite an earlier price. It carries source board hashes, bookmaker update
times, market observation times, and the full raw normalized quote JSON.
No credentials are committed or printed.

To enable: set `MARKET_HISTORY_DATABASE_URL` as a secret in the Render
cron service's environment to a writable database connection and install
`psycopg[binary]` in the Render build. This is **not yet completed**.
A second separate scheduled near-kickoff quote collector is also needed:
the existing 8 AM ET run produces **early quotes, not closing quotes**.
The research-only runner must never block all forecasts just because the
optional database write is unavailable. The `market_storage.json` receipt
records the exact status.

For any future sport, use the same append-only schema but a distinct `sport`
key and game-ID mapping. Each subsequent actual line movement can be compared
against immutable prior captures for true CLV after a closing quote appears.

### Per-trial target budgets

Fresh CLI runs and the Sunday stack save a separate, immutable
`<game>.<engine>.trial_targets.npz`. Use a new output directory; the exporter
will not replace a prior artifact. The original forecast records are unchanged.
A manifest in the archive identifies the game, engine, method, scenario, team,
receiver column order, input provenance, and personnel fingerprint when applied.
The run receipt supplies SHA-256. Read `manifest.json` with `zipfile`; read its
named NPY arrays with `np.load(path, allow_pickle=False)`. Rows are kept in
native draw order within each cell; both teams share the index. Use
`--no-trial-target-budgets` to omit the sidecar in a CLI run.

- **MC:** keeps original named targets and residual completions. Splits only
  the legacy OTHER incompletions using pre-cutoff counts in the historical drive
  window, with an independent seed. This is a **modeled split**, not observed
  or newly fitted receiver/coverage behavior. Legacy summary statistics and
  calibration are unchanged. Bias is derived from MC and has no independent
  budget.
- **GR:** the same sampled drives supply integer attempts, receiver-ID targets,
  and non-target buckets. Canonical workload can redistribute tagged targets but
  not non-target attempts. Noncanonical overrides that use all pass attempts as
  the target pool cannot support a valid split and are marked unavailable.
- **Spatial:** retains receiver-level targets and the other-receivers pool.
  Its volume model lacks non-target attempts, so no pass-attempt or throwaway
  counts are exported.
- **DOOE:** retains the native targeted, spike, and untargeted counts. The
  engine does not distinguish throwaways from other untargeted passes; it
  omits that subtype instead of recording zero.

When an attempts column is present, per row:
`named targets + other receiver targets + non_targets + unclassified_attempts = pass_attempts`.
GR uses explicit spike flags or description evidence for throwaways and
intentional grounding. A missing receiver ID alone remains unclassified. This
does not infer a target from a lateral or add sacks, scrambles, or conversions
to the attempts budget. No play-level bracket, progression, or alignment
assignments are required or inferred.

The manifest reports a same-trial low-primary-target comparison and a comparison
matched on exact team target budget. It describes where the model's volume went,
not why a defense covered a player a certain way. It is not a roster census:
unmodeled receivers remain in OTHER. Historical forecast locks and production
readiness gates are unchanged.

### Experimental pre-allocation target budgets (MC only)

Run `engines.sim_v7.cli run --research-target-budget` in a fresh output
directory to review the alternate MC model. It samples non-target attempts
before joint receiver allocation, using subtype rates from pre-cutoff PBP,
shrunk to the league and adjusted for opponent QB-hit frequency. The QB-hit
rate is a partial pressure proxy, not measured pressure. Missing PBP labels
are not counted as observed throwaways or batted passes. The archive contains
the native `receiver_target_budget` and `non_target_attempts`; their sum
must equal pass attempts, and named and OTHER receivers exactly use the budget.

An optional dated `--breakout-proxy-plans` file can supply deterministic
personnel/aDOT outlet labels and WR1/TE1 suppression sensitivities. See
`engines/breakout_proxies.py` for input and evidence requirements. These are
research proxies, not measured alignment or bracket assignments. If an
eligible shell input is missing, no shell-weighted suppression is applied.
The experiment does not inherit production calibration or run legacy bias
adjustment. Replaying completed games for second-look research never creates
a prospective lock or changes `projection_ready`.
