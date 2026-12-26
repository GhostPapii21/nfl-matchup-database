# Football intelligence

[Command center](../../GHOST6_COMMAND_CENTER.md)

Each row is the one engine to use for that subject. Blocked rows have no engine: say so in a breakdown instead of improvising one.

Blocker-level line grades and coordinator tendencies are not available from any source in this repository.

<!-- generated: python -m tools.ghost6_inventory docs -->
### Positions and situations

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `quarterback` | RESEARCH_ONLY | [engines/spatial/qdre.py](../../../engines/spatial/qdre.py) | Quarterback response to coverage and pressure | pbp (nflverse), charting | per-dropback rates | [engines/sim_v7/tests/test_morning_gaps.py](../../../engines/sim_v7/tests/test_morning_gaps.py), [engines/spatial/tests/test_ext.py](../../../engines/spatial/tests/test_ext.py) |
| `quarterback_lessons` | RESEARCH_ONLY | [engines/qb_learning.py](../../../engines/qb_learning.py) | Walk-forward QB lessons, annotation only | game books | ledger rows | [tests/test_qb_learning.py](../../../tests/test_qb_learning.py) |
| `quarterback_status` | ACTIVE | [engines/sim_v7/qb_resolver.py](../../../engines/sim_v7/qb_resolver.py) | Who starts, and refuses when unproven | roster, dated evidence | resolution receipt | [engines/sim_v7/tests/test_personnel_receipts.py](../../../engines/sim_v7/tests/test_personnel_receipts.py), [engines/sim_v7/tests/test_qb_resolver.py](../../../engines/sim_v7/tests/test_qb_resolver.py), [engines/sim_v7/tests/test_starter_evidence.py](../../../engines/sim_v7/tests/test_starter_evidence.py) |
| `running_back` | RESEARCH_ONLY | [engines/usage_reliance.py](../../../engines/usage_reliance.py) | Who an offense relies on by score, quarter, red zone | pbp (nflverse) | research/usage_reliance/ | [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `wide_receiver` | ACTIVE | [engines/sim_v7/receiver_breakdown.py](../../../engines/sim_v7/receiver_breakdown.py) | Receiver and tight end breakdown beside each simulation | pbp (nflverse), NGS | sim output block | [engines/sim_v7/tests/test_receiver_breakdown_emit.py](../../../engines/sim_v7/tests/test_receiver_breakdown_emit.py) |
| `tight_end` | ACTIVE | [engines/coverage_map/mismatch.py](../../../engines/coverage_map/mismatch.py) | Which receiver, tight end or back draws the weak defender | roles, coverage | map pointer | [engines/coverage_map/tests/test_layers.py](../../../engines/coverage_map/tests/test_layers.py) |
| `offensive_line` | RESEARCH_ONLY | [tools/five_game_pass_protection_audit.py](../../../tools/five_game_pass_protection_audit.py) | Sacks and protection from play data. No blocker-level grades exist | pbp (nflverse) | CSV | [tools/tests/test_defensive_backtest.py](../../../tools/tests/test_defensive_backtest.py) |
| `defensive_line` | RESEARCH_ONLY | [engines/sim_v7/qb_disruption_targets.py](../../../engines/sim_v7/qb_disruption_targets.py) | Team pressure and where the ball goes under it | pbp (nflverse) | rates | [engines/sim_v7/tests/test_qb_disruption_targets.py](../../../engines/sim_v7/tests/test_qb_disruption_targets.py) |
| `linebacker_and_secondary` | ACTIVE | [engines/coverage_map/defenders.py](../../../engines/coverage_map/defenders.py) | What each corner, linebacker and safety gave up in coverage | charting | defender rows | [engines/coverage_map/tests/test_layers.py](../../../engines/coverage_map/tests/test_layers.py) |
| `coverage` | ACTIVE | [engines/coverage_map/build.py](../../../engines/coverage_map/build.py) | Required zone coverage map for both defenses | pbp (nflverse), charting, roles | coverage map page and brief | [engines/coverage_map/tests/test_layers.py](../../../engines/coverage_map/tests/test_layers.py), [engines/coverage_map/tests/test_model.py](../../../engines/coverage_map/tests/test_model.py), [engines/coverage_map/tests/test_postgame.py](../../../engines/coverage_map/tests/test_postgame.py) |
| `coaching` | BLOCKED | none exists | No coaching engine exists. Coordinator tendencies appear only in packet text |  |  |  |
| `personnel_packages` | RESEARCH_ONLY | [engines/spatial/census.py](../../../engines/spatial/census.py) | Offensive personnel census and emerging-role alerts | participation | census | none found |
| `situational` | RESEARCH_ONLY | [engines/team_style_memory.py](../../../engines/team_style_memory.py) | Team style by down, score and quarter | pbp (nflverse) | JSON | [engines/tests/test_team_style_memory.py](../../../engines/tests/test_team_style_memory.py) |
| `red_zone` | RESEARCH_ONLY | [engines/usage_reliance.py](../../../engines/usage_reliance.py) | Red zone and goal line usage (same engine as running_back) | pbp (nflverse) | research/usage_reliance/ | [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `touchdown` | RESEARCH_ONLY | [engines/sim_v7/engine.py](../../../engines/sim_v7/engine.py) | Touchdown chances from the simulations. Not calibrated for this version | sim inputs | anytime TD probability | [engines/sim_v7/tests/test_acceptance_receipt.py](../../../engines/sim_v7/tests/test_acceptance_receipt.py), [engines/sim_v7/tests/test_bias_repair.py](../../../engines/sim_v7/tests/test_bias_repair.py), [engines/sim_v7/tests/test_calibration_compat.py](../../../engines/sim_v7/tests/test_calibration_compat.py) and 12 more |
| `player_archetypes` | RESEARCH_ONLY | [engines/player_tier_study.py](../../../engines/player_tier_study.py) | Players grouped by what they had already done | game books | ledger study | [tests/test_player_tier_study.py](../../../tests/test_player_tier_study.py) |
| `defense_rankings` | RESEARCH_ONLY | [engines/defense_rankings.py](../../../engines/defense_rankings.py) | 32 defenses by what they allow | game books | ledger study | [tests/test_defense_rankings.py](../../../tests/test_defense_rankings.py) |

### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `intelligence_stages` | ACTIVE | [engines/intelligence/stages.py](../../../engines/intelligence/stages.py) | The fourteen stages before a projection | pinned play data, frozen board | stage files | [engines/intelligence/tests/test_pipeline.py](../../../engines/intelligence/tests/test_pipeline.py) |
| `leak_finder` | RESEARCH_ONLY | [one_model/air_leak.py](../../../one_model/air_leak.py) | Leak Finder: quarterback target zones and rushing lanes against what the defense gives up, and the defenders there. Not shown to improve projections | play-by-play, coverage map | evidence for edges | [one_model/tests/test_leaks.py](../../../one_model/tests/test_leaks.py) |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/03_football_intelligence/` | ACTIVE | Navigation and records for this category |
| `engines/` | by use | Football study engines and the lesson ledger code |
| `engines/coverage_map/` | by use | Defensive zone coverage map |
| `analytics/` | by use | Point-in-time learning blueprint |
| `reasoning/` | RESEARCH_ONLY | Reasoning layer over point-in-time data |
| `personnel/` | by use | Point-in-time roster and injury ledger |
| `analysis/` | RESEARCH_ONLY | Dated one-off analyses |
| `slips/` | RESEARCH_ONLY | Slip probability from joint draws |
| `rico_slips/` | RESEARCH_ONLY | Slip style learning and grading |
| `sweetspot/` | RESEARCH_ONLY | Slip price range research |
<!-- /generated -->
