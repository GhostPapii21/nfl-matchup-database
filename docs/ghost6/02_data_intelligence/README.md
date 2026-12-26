# Data intelligence

[Command center](../../GHOST6_COMMAND_CENTER.md)

Four kinds of data stay apart:

| Kind | Meaning | Where |
|---|---|---|
| Raw | Bytes as received, never edited | `data/gamebooks/`, `data/historical/nflverse/`, `pregame/direct_lines/raw/` |
| Normalized | Same facts, one format | `data/historical/ledgers/`, `pregame/line_history/` |
| Derived | Computed by us | `data/historical/derived_tables/`, `dashboard/data/` |
| Validated | Reconciled against a second source | files with a reconciliation report beside them |

A corrected source is added as a new dated file. Game book revisions follow [the revision guard](../../gamebook-source-revision-guards.md). Freshness rules: [DATA_FRESHNESS.md](../../DATA_FRESHNESS.md). Current gaps: [DATA_GAPS.md](../../../DATA_GAPS.md).

**Limits.** `pregame/direct_lines/raw/` keeps only the newest captures per source (`pregame/sportsbooks.py`); older ones exist only in git history. PFF captures stop at week 8. The files the simulations read are listed in `engines/current_inputs.json`.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Official results and play data

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `gamebooks` | ACTIVE | [tools/pull_gamebooks.py](../../../tools/pull_gamebooks.py) | Official NFL game book PDFs, finished games only | nfl.com | data/gamebooks/ | none found |
| `play_by_play` | ACTIVE | [postgame_review/pbp_log.py](../../../postgame_review/pbp_log.py) | Play-by-play log after each game | ESPN, nflverse | data/historical/pbp_log/ | [postgame_review/tests/test_pbp_log.py](../../../postgame_review/tests/test_pbp_log.py), [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `box_scores_player_team_stats` | ACTIVE | [data/gamebooks](../../../data/gamebooks) | Box scores, player and team statistics parsed from game books | game books | CSV | none found |
| `ftn_charting` | RESEARCH_ONLY | [pipeline/ftn_charting.py](../../../pipeline/ftn_charting.py) | Charted blitz, play action and personnel | FTN through nflverse |  | [sunday/tests/test_acceptance_join.py](../../../sunday/tests/test_acceptance_join.py) |
| `pff_coverage` | RESEARCH_ONLY | [data/pff_captures_w1_8](../../../data/pff_captures_w1_8) | Coverage and pressure charting captures, weeks 1-8 only | PFF | JSON and CSV | none found |
| `ngs_tables` | RESEARCH_ONLY | [pipeline/ngs_matchup.py](../../../pipeline/ngs_matchup.py) | Next Gen Stats separation, cushion, time to throw | NGS |  | [pipeline/tests/test_newest_release.py](../../../pipeline/tests/test_newest_release.py) |

### Availability

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `rosters_injuries` | RESEARCH_ONLY | [personnel/ledger.py](../../../personnel/ledger.py) | Point-in-time roster, injury and starter ledger | nflverse rosters, reports | snapshot JSON | [personnel/tests/test_ledger.py](../../../personnel/tests/test_ledger.py) |
| `roster_binding` | ACTIVE | [engines/sim_v7/roster_input.py](../../../engines/sim_v7/roster_input.py) | Binds a simulation to the exact roster bytes its board used | roster parquet | hash | [engines/sim_v7/tests/test_personnel_receipts.py](../../../engines/sim_v7/tests/test_personnel_receipts.py), [engines/sim_v7/tests/test_roster_input.py](../../../engines/sim_v7/tests/test_roster_input.py) |
| `inactives` | ACTIVE | [phase15/official_inactives.py](../../../phase15/official_inactives.py) | Official inactives about 90 minutes before kickoff | NFL | phase15/ | [phase15/tests/test_inactives_fallback.py](../../../phase15/tests/test_inactives_fallback.py), [phase15/tests/test_official_inactives.py](../../../phase15/tests/test_official_inactives.py), [pipeline/tests/test_newest_release.py](../../../pipeline/tests/test_newest_release.py) and 2 more |
| `depth_and_snaps` | ACTIVE | [engines/coverage_map/roles.py](../../../engines/coverage_map/roles.py) | Depth chart corrected by recent snap counts | nflverse snap counts | roles | [engines/coverage_map/tests/test_layers.py](../../../engines/coverage_map/tests/test_layers.py) |

### Weather and markets

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `weather` | ACTIVE | [pregame/weather.py](../../../pregame/weather.py) | NWS kickoff forecast | api.weather.gov | packet weather block | [pregame/tests/test_pregame.py](../../../pregame/tests/test_pregame.py), [pregame/tests/test_wind_and_best_price.py](../../../pregame/tests/test_wind_and_best_price.py), [tools/tests/test_weekly_pipeline.py](../../../tools/tests/test_weekly_pipeline.py) |
| `sportsbook_quotes` | ACTIVE | [pregame/sportsbooks.py](../../../pregame/sportsbooks.py) | Direct quotes from several books, timestamped | book endpoints | pregame/direct_lines/ | none found |
| `line_history` | ACTIVE | [pregame/line_history](../../../pregame/line_history) | Line movement per game, open to close | direct quotes | CSV | none found |
| `odds_math` | ACTIVE | [betmath](../../../betmath) | Implied probability, de-vig, EV, Kelly, CLV, key numbers | odds | functions | none found |
| `market_scanner` | RESEARCH_ONLY | [market_scanner](../../../market_scanner) | Flags soft prices against the de-vigged sharp book | quotes | candidates | none found |

### Provenance, freshness and failures

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `data_freshness` | ACTIVE | [pipeline/freshness.py](../../../pipeline/freshness.py) | Refuses stale inputs | input timestamps | status | [pipeline/tests/conftest.py](../../../pipeline/tests/conftest.py), [pipeline/tests/test_kickoffs.py](../../../pipeline/tests/test_kickoffs.py), [pipeline/tests/test_newest_release.py](../../../pipeline/tests/test_newest_release.py) and 3 more |
| `source_gaps` | ACTIVE | [source_gap_ledger.py](../../../source_gap_ledger.py) | Ledger of missing sources |  | ledger | [test_source_gap_ledger.py](../../../test_source_gap_ledger.py) |
| `missing_feeds` | RESEARCH_ONLY | [tools/audit_missing_feeds.py](../../../tools/audit_missing_feeds.py) | Which feeds a run lacked | game outputs | JSON | [engines/sim_v7/tests/test_missing_feeds_audit.py](../../../engines/sim_v7/tests/test_missing_feeds_audit.py) |
| `point_in_time_reads` | ACTIVE | [ghost6/pit.py](../../../ghost6/pit.py) | Reads a file as it stood at a past time | git history | bytes | [ghost6/tests/test_recall.py](../../../ghost6/tests/test_recall.py) |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/02_data_intelligence/` | ACTIVE | Navigation and records for this category |
| `SOURCES.md` | ACTIVE | Published source database and its description |
| `DATA_GAPS.md` | ACTIVE | Published source database and its description |
| `manifest.json` | ACTIVE | Published source database and its description |
| `schema.sql` | ACTIVE | Published source database and its description |
| `nfl_matchups.sqlite.gz` | ACTIVE | Published source database and its description |
| `*.py` | by use | Source database commands named in README.md |
| `data/` | ACTIVE | Source data |
| `data/historical/` | ACTIVE | Dated source pulls and derived tables |
| `data_ingest/` | by use | Odds history and snapshot ingestion |
| `data_packages/` | RESEARCH_ONLY | Delivered source package |
| `source_adapters/` | by use | Source adapters and parsers |
| `source_gap_ledger.py` | by use | Source gap ledger |
| `inventory/` | RESEARCH_ONLY | November source and security inventory |
| `betmath/` | by use | Odds, de-vig, EV, Kelly, CLV and key numbers |
| `market_scanner/` | by use | Market scanner and CLV tracker |
| `pregame/price_freezes/` | ACTIVE | Frozen prices |
| `pregame/direct_lines/` | ACTIVE | Direct book quotes |
<!-- /generated -->
