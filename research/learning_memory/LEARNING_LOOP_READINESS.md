# Learning Loop Readiness

Generated: `2026-12-11T17:57:47.764336+00:00`

**Intelligence score:** UNAVAILABLE
**projection_ready:** `false`

## Seven gates

| Gate | Status | Evidence / reason |
|---|---|---|
| G1 Deduplicated and durable ingestion | BLOCKED | Current deterministic upsert and cross-provider durable-recovery receipts were not available for verification. |
| G2 Chronology safeguards and paired-draw integrity | BLOCKED | PR #268 remains open and draft; its branch is not current with main and GitHub reports mergeable=false. Paired-draw grading and activation chronology are not on main. |
| G3 Quarantine triage with walk-forward OOS evidence | BLOCKED | Main chronology contains 51 quarantined lessons; PR #269 reports 8 Week 14 lessons still quarantined. No complete lesson-by-lesson walk-forward audit receipt was verified. |
| G4 Universal recall across production entry points | BLOCKED | SIM V7 lesson_draw.py handles only inside_receiving_back_strength_persists, while chronology marks two lessons active. |
| G5 Per-engine and per-market residual and bias diagnostics | BLOCKED | No complete per-engine and per-market residual, subgroup bias, and calibration report was verified. |
| G6 Hosted persistence and state recovery | BLOCKED | No live hosted persistence, restart recovery, and cross-provider memory-hash receipt was verified. |
| G7 projection_ready gate | BLOCKED | gates_1_to_6_not_all_pass |

## Domain scores

| Domain | Weight | Score | Status | Missing evidence |
|---|---:|---:|---|---|
| games_players | 30% | UNAVAILABLE | UNAVAILABLE | activation_ratio, chronological_oos_skill_delta, bias_certification |
| game_script | 25% | UNAVAILABLE | UNAVAILABLE | activation_ratio, chronological_oos_skill_delta, bias_certification |
| environments | 20% | UNAVAILABLE | UNAVAILABLE | activation_ratio, chronological_oos_skill_delta, bias_certification |
| matchup_off_def | 25% | UNAVAILABLE | UNAVAILABLE | activation_ratio, chronological_oos_skill_delta, bias_certification |

## Lesson audit

- Records: 53
- States: `{"active": 2, "quarantined": 51}`
- Recorded disposition reasons: `{"holdout improved and the claim stayed inside the cap": 2, "holdout_loss_did_not_rise": 4, "holdout_loss_rose": 18, "more_misses_than_hits": 26, "no_applicable_train_rows": 1, "quarantined": 2}`
- Schema/chronology defects: 53
- The grader never activates lessons; promotion remains a separately governed decision.

| Lesson | Engine | State | Recorded result/reason | Holdout n | Baseline minus candidate Brier | Schema/chronology |
|---|---|---|---|---:|---:|---|
| inside_receiving_back_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 28 | -0.01497599999999999 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| inside_receiving_back_strength_persists | defense | active | kept / holdout improved and the claim stayed inside the cap | 26 | 0.024485000000000007 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified, activation_chronology_incomplete |
| inside_runner_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 23 | -0.01891900000000002 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| inside_runner_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 32 | 0.012225000000000014 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| number_one_receiver_leak_persists | defense | quarantined | learned_failure / holdout_loss_rose | 24 | -0.013400000000000023 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| number_one_receiver_strength_persists | defense | quarantined | learned_failure / more_misses_than_hits | 34 | -0.011487999999999998 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_receiver_leak_persists | defense | quarantined | learned_failure / holdout_loss_rose | 32 | -0.0009000000000000119 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_receiver_strength_persists | defense | quarantined | learned_failure / more_misses_than_hits | 26 | -0.012438000000000005 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_receiving_back_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 27 | -0.019789 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_receiving_back_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 31 | 0.003938999999999998 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_runner_leak_persists | defense | quarantined | learned_failure / holdout_loss_rose | 27 | 0.00021099999999998897 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_runner_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 27 | 0.00021099999999998897 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| outside_runner_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 31 | 0.0020030000000000048 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| pass_left_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 29 | -0.010209999999999997 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| pass_left_strength_persists | defense | quarantined | learned_failure / more_misses_than_hits | 29 | -0.006072000000000022 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| pass_middle_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 22 | -0.011809000000000014 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| pass_middle_strength_persists | defense | quarantined | learned_failure / more_misses_than_hits | 36 | -0.002566999999999986 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| pass_right_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 31 | -0.011545000000000027 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| pass_right_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 27 | 0.0024329999999999907 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_sack_rate_above_league | passing_yards | quarantined | learned_failure / quarantined | 36 | -0.0012579999999999814 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_td_rate_above_league | touchdowns | quarantined | learned_failure / quarantined | 36 | -0.004172000000000009 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| receiver_yards_leak_persists | defense | quarantined | learned_failure / holdout_loss_rose | 32 | -0.008400000000000019 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| receiver_yards_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 26 | -0.007823000000000024 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| receiving_back_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 29 | -0.02055499999999999 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| receiving_back_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 29 | 0.00013399999999999523 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_left_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 27 | -0.008678000000000019 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_left_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 31 | -0.0018679999999999808 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_middle_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 32 | -0.010274999999999979 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_middle_strength_persists | defense | quarantined | learned_failure / more_misses_than_hits | 26 | -0.014745999999999981 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_right_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 25 | -0.006900000000000017 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_right_strength_persists | defense | quarantined | learned_failure / more_misses_than_hits | 33 | -0.0036269999999999913 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_yards_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 28 | -0.005186000000000024 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| rush_yards_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 30 | -0.008908000000000027 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| tight_end_yards_leak_persists | defense | quarantined | learned_failure / more_misses_than_hits | 27 | -0.01090000000000002 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| tight_end_yards_strength_persists | defense | quarantined | learned_failure / holdout_loss_rose | 31 | 6.80000000000125e-05 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| official_book_adverse_weather | passing_yards | quarantined | learned_failure / holdout_loss_did_not_rise | 16 | 0.0028499999999999914 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_rush_ypc_above_league | rushing_yards | quarantined | learned_failure / more_misses_than_hits | 64 | -0.001786999999999983 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_team_sacks_above_league | defense | quarantined | learned_failure / more_misses_than_hits | 26 | -0.004290999999999989 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| soft_defense_tight_end_clears_average | receiving_yards | quarantined | learned_failure / holdout_loss_rose | 27 | -0.010925999999999991 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| named_tackler_on_pass_20_40 | defense | quarantined | learned_failure / more_misses_than_hits | 209 | -0.011585000000000012 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_rec_ypt_above_league | receiving_yards | quarantined | learned_failure / more_misses_than_hits | 83 | 0.0009069999999999911 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_rec_ypt_above_league | receiving_yards | quarantined | learned_failure / more_misses_than_hits | 54 | -0.0021649999999999725 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_receptions_per_target_above_league | receptions | quarantined | learned_failure / holdout_loss_did_not_rise | 100 | -0.0023099999999999787 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_receptions_per_target_above_league | receptions | quarantined | learned_failure / holdout_loss_rose | 64 | -0.003993000000000024 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_rush_ypc_above_league | rushing_yards | quarantined | learned_failure / holdout_loss_rose | 31 | -0.0011379999999999724 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_te_receptions_per_target_above_league | receptions | quarantined | learned_failure / holdout_loss_did_not_rise | 43 | -0.00012099999999998223 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_te_receptions_per_target_above_league | receptions | quarantined | learned_failure / holdout_loss_did_not_rise | 35 | -0.006728000000000012 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_te_ypt_above_league | receiving_yards | quarantined | learned_failure / more_misses_than_hits | 32 | -0.010274999999999979 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_te_ypt_above_league | receiving_yards | quarantined | learned_failure / more_misses_than_hits | 52 | -0.003906999999999994 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| short_gain_tackler_limits_explosives | defense | active | kept / holdout improved and the claim stayed inside the cap | 206 | 0.010177999999999993 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified, activation_chronology_incomplete |
| soft_defense_back_clears_average | rushing_yards | quarantined | learned_failure / holdout_loss_rose | 25 | -0.009035999999999988 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| soft_defense_receiver_clears_average | receiving_yards | quarantined | learned_failure / holdout_loss_rose | 49 | 0.002831 | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
| prior_highlight_blown_or_missed_tackle | defense | quarantined | learned_failure / no_applicable_train_rows | 3 | unknown | missing:created_at_utc, missing:domain, missing:target_engines, missing:target_markets, missing:rule_type, missing:sample_size, missing:oos_delta, missing:bias_certified |
## Source inventory snapshot

- Revision: `460deb8d56bfed03ee686b7845d7c29a2f4e6797`
- Total lessons: 53
- Status counts: `{"active": 2, "quarantined": 51}`
- Week 14 research lessons: 8
- Source: https://github.com/GhostPapii21/nfl-matchup-database/blob/main/research/learning_memory/chronology.json

