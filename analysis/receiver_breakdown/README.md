# Receiver / TE breakdown (research only, never a pick)

Per-game WR/TE tables that ride along with every game simulation (Rico t1231u). Strictly walk-forward: only
regular-season games with `week < game week` **and** `gameday < cutoff` are used. `projection_ready` stays false.
The call column (`call_research_only`) is research only: it must not feed slips, projection numbers, gates or
the Suave Bets app.

> Backtest caveat (Weeks 6-12, 817 FanDuel yards lines, box scripts `run_tiered_backtest.py` /
> `run_defense_range_backtest.py`): FanDuel's line beat these projections (MAE 21.62 vs ~23.4); the 60% ranges
> held ~46% of actuals (1.5x widened ~62%); higher-alt line+10 calls hit ~38-39% vs a 35.1% base rate with a CI
> that includes the base rate. Not proven.

## How to run

```sh
# one game -> pregame/packets/<game_id>/receiver_breakdown.{csv,json,md}  (or --out-dir)
python -m analysis.receiver_breakdown --game-id 2026_13_SF_NYG --cutoff 2026-12-06 [--out-dir DIR] [--data-dir DIR] [--fetch]
# every game on the slate (fail-soft, loads data once)
python -m analysis.receiver_breakdown.hook --slate pregame/packets/latest.json [--out-root DIR] [--fetch]
```

```python
# sim_v7 hook (contract used by the draft callsite in engines/sim_v7/cli.py write() and pipeline/sim100k.py)
from engines.sim_v7.receiver_breakdown import emit
res = emit(doc, out_dir)   # -> {status, files, rows, markdown}; never raises; always writes <gid>.receiver_breakdown.status.json
# files: <out_dir>/<gid>.receiver_breakdown.{csv,json,md}; the caller appends res["markdown"] to <gid>.matchup.md
```

Data: nflverse public files (games, pbp, stats_player_week, snap_counts, ftn_charting, pfr advstats def,
injuries, ngs_receiving) from `--data-dir`, `$RECEIVER_BREAKDOWN_DATA` or `pregame/.cache`; `--fetch` (and
`emit`, unless `RECEIVER_BREAKDOWN_FETCH=0`) downloads missing ones from the free nflverse releases. Repo files:
`data/coverage/sharp_coverage_2026.csv`, `coverage_snapshots.csv` (dated older Sharp snapshots),
`data_packages/sharp_advanced_2026_w1_10/team_games.jsonl`, `data/gamebooks/2026/wkNN/*/parsed/lineups.csv`,
`data/historical/nflverse/charting/ngs_receiving.parquet`, `pregame/direct_lines/<gid>.json`,
`pregame/packets/<gid>/packet.json` (weather), `history_route_coverage_2023_25.csv` (built by
`build_history.py` from `data/historical/nflverse/charting/participation_{2023,2024,2025}.parquet` + nflverse pbp).

## Frozen math (config.py, copied unchanged from the backtests; changes need Rico's OK)

* Plain median = median of the player's prior 2026 receiving yards (>= 2 games). Range = P20-P80 (blend with
  position dispersion when < 5 games). Widened range = 1.5x about the median.
* Tier: volume index = mean(target share / ref, yds per game / ref, snap share / ref) over the last <= 6 prior
  games, each capped 1.5x; refs WR 0.20 / 60 / 0.85, TE 0.15 / 40 / 0.70; A >= 1.00, B >= 0.60, else C.
* Defense rank: yards allowed per game to the position, shrunk 4 pseudo-games, rank 1 = allows most (not
  opponent-adjusted). Factor = 1 + coef x gap (gap +1 weakest ... -1 strongest), coef up A .20 / B .10 / C .05,
  down A .10 / B .05 / C 0, capped 0.85-1.20.
* Call vs FanDuel yards line: tiered median - line >= +10 higher_alt, <= -10 lower_alt, else agree.

Check: the module reproduces the backtest on all 817 Week 6-12 rows (plain median exact, tier/rank/call match
except the documented name-join cases in the PR).

## Schema (one row per WR/TE; CSV flattens lists/dicts as JSON strings)

| Group | Columns |
|---|---|
| Keys | game_id, cutoff, team, opponent, player, player_id (gsis), position, injury_status |
| Tier | tier, tier_volume_index, tier_target_share, tier_yds_pg, tier_snap_share, tier_n_games, n_prior_games, tier_definition |
| Defense matchup | def_yds_allowed_pg_to_pos, def_yds_allowed_pg_shrunk, def_yds_allowed_rank, def_rank_note, def_rank_basis, def_tier, def_games, def_pressure_rate/rank (PFR), def_pressure_proxy_rate/rank (hit or sack), def_blitz_rate/rank (FTN), def_man_pct, def_zone_pct, def_man_rank, def_one_high_pct (MOFC), def_two_high_pct (MOFO), def_one_high_rank, def_man_rate_wf_game_level, def_man_rate_wf_n_games, pressure_label |
| Defenders | defenders_primary (PFR coverage-target leaders: pos, targets, yds/tgt, cmp%, last-game snap %, injury), defenders_note, opp_defenders_on_field_last_game (gamebook starters) |
| Strengths / weaknesses | split_{vs_weak_yds_def, vs_strong_yds_def, vs_pressure_heavy/light, vs_blitz_heavy/light, vs_one_high_lean_def, vs_two_high_lean_def, vs_man_lean_def, vs_zone_lean_def, in_high_man_games, in_low_man_games}_{ypg,n}, split_all_ypg, strengths_vs_def_types, weaknesses_vs_def_types |
| Scheme | team_play_action_rate, team_shotgun_rate, team_pass_rate, team_scheme_n_plays, player_targets_prior, player_adot, player_deep_target_share, player_behind_los_share, player_play_action_target_share, player_screen_target_share, player_share_of_team_pa_targets |
| Route vs catch zones | zone_player_tgt_share, zone_def_ypa_vs_league, zone_fit_index, zone_n_targets, zone_note (engines/spatial/zones.py taxonomy), ngs_avg_separation, ngs_avg_cushion |
| 2023-25 history | hist_seasons, hist_n_targets, hist_n_routes_charted, hist_route_tree_targeted, hist_ypt_all, hist_{n_tgt,ypt,tgt_share}_vs_{man,zone,one_high,two_high}, hist_man_edge_ypt, hist_one_high_edge_ypt, hist_source, coverage_fit_ypt, coverage_fit_note |
| QB card | qb_starter, qb_starter_id, qb_injury_status, qb_basis, qb_season_dropback_leader_if_different, qb_dropbacks, qb_pressure_rate_proxy, qb_epa_db_clean/pressured/drop, qb_cmp_clean/pressured, qb_ypa_clean/pressured, qb_n_att_pressured, qb_epa_db_blitzed/not_blitzed, qb_n_blitzed, qb_pressure_drop_rank, qb_rank_pool, targets_from_current_qb_share |
| Projection | proj_plain_median, proj_tier_factor, proj_tiered_median, range_lo, range_hi, range_lo_widened, range_hi_widened, range_basis, dist_p10, dist_p50, dist_p90, dist_source, p_over_line, p_over_line_plus10/20/30 |
| Line + call | fd_line, fd_over_price, fd_under_price, fd_pulled, fd_line_source, gap_vs_line, call_research_only, call_label, fd_alt_rung_line, fd_alt_rung_price, team_spread_fav_by |
| Honest nulls | route_tree_2026 (+reason), alignment_slot_rate (+reason), coverage_play_level_2026 (+reason) |
| Meta | data_flags (injury, qb_injury, sample_qb_mismatch, underdog, weather, stale, no_fd_yards_line, range_blended_small_n, snap_share_unmatched, team_changed, no_2023_25_route_coverage_history, ...), sources, pulled_at_et, caveat |

Missing data is null with a reason, never zero.
