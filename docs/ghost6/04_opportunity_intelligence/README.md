# Opportunity intelligence

[Command center](../../GHOST6_COMMAND_CENTER.md)

Who gets the ball, how often, and how that changes with the score.

**Reserved for the independent Grok research.** Nothing is connected. New opportunity work should plug in here:

| Point | Contract |
|---|---|
| Before simulation | A workload scenario file, as read by `engines/spatial/workload.py` (off by default) |
| After simulation | An index of reviewed opportunity evidence, passed with `GHOST6_OPPORTUNITY_INDEX` and its SHA-256 to `tools/dual_board_attestation.py` |
| Proof needed | A walk-forward test in `wf_backtest/` against the current method, recorded in [HYPOTHESES.md](../../../HYPOTHESES.md) |

A board may show opportunity by game state only when that evidence was reviewed. Until then it says so.

**In use:** the [intelligence chain](../../../engines/intelligence/README.md) builds team volume first and player shares second, and the players always add up to the team. It is the only new part that tested better on unseen games ([numbers](../../../research/intelligence_pipeline/BACKTEST.md)). Portfolio exposure is in [rico_slips/exposure.py](../../../rico_slips/exposure.py).

<!-- generated: python -m tools.ghost6_inventory docs -->
### Components

| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |
|---|---|---|---|---|---|---|
| `game_script` | RESEARCH_ONLY | [engines/sim_v7/engine.py](../../../engines/sim_v7/engine.py) | Three scripts plus residual, by simulated margin | team contexts | records by scenario | [engines/sim_v7/tests/test_acceptance_receipt.py](../../../engines/sim_v7/tests/test_acceptance_receipt.py), [engines/sim_v7/tests/test_bias_repair.py](../../../engines/sim_v7/tests/test_bias_repair.py), [engines/sim_v7/tests/test_calibration_compat.py](../../../engines/sim_v7/tests/test_calibration_compat.py) and 12 more |
| `possessions` | RESEARCH_ONLY | [core/possession_engine_v0](../../../core/possession_engine_v0) | Possession forecast v0 | drives | possession counts | none found |
| `play_volume` | EXPERIMENTAL | [engines/dooe/counts.py](../../../engines/dooe/counts.py) | Team play and dropback volume baselines | pbp (nflverse) | counts | none found |
| `snaps_and_personnel` | ACTIVE | [engines/coverage_map/roles.py](../../../engines/coverage_map/roles.py) | Recent roles from snap counts | snap counts | roles | [engines/coverage_map/tests/test_layers.py](../../../engines/coverage_map/tests/test_layers.py) |
| `routes` | RESEARCH_ONLY | [engines/sim_v7/ngs_route_matchups.py](../../../engines/sim_v7/ngs_route_matchups.py) | Route and depth against defender matchup | NGS | evidence tiers | [engines/sim_v7/tests/test_ngs_route_matchups.py](../../../engines/sim_v7/tests/test_ngs_route_matchups.py) |
| `targets` | RESEARCH_ONLY | [engines/sim_v7/coverage_alloc.py](../../../engines/sim_v7/coverage_alloc.py) | Coverage context for receivers, display only: it never moves a projection | charting | shares | [engines/sim_v7/tests/test_coverage_display_only.py](../../../engines/sim_v7/tests/test_coverage_display_only.py), [engines/sim_v7/tests/test_defensive_integration.py](../../../engines/sim_v7/tests/test_defensive_integration.py), [engines/sim_v7/tests/test_input_manifest.py](../../../engines/sim_v7/tests/test_input_manifest.py) and 1 more |
| `carries` | RESEARCH_ONLY | [engines/sim_v7/gr_workload.py](../../../engines/sim_v7/gr_workload.py) | Carry allocation in the replay method | carries | shares | [engines/sim_v7/tests/test_gr_inactive_reallocation.py](../../../engines/sim_v7/tests/test_gr_inactive_reallocation.py) |
| `backfield_rotation` | RESEARCH_ONLY | [engines/sim_v7/opportunity_window.py](../../../engines/sim_v7/opportunity_window.py) | Last five team games of use | pbp | window | [engines/sim_v7/tests/test_opportunity_window_trigger.py](../../../engines/sim_v7/tests/test_opportunity_window_trigger.py) |
| `redistribution` | EXPERIMENTAL | [engines/spatial/workload.py](../../../engines/spatial/workload.py) | Opt-in workload scenario when a player returns or is out | scenario file | team spec | [engines/sim_v7/tests/test_personnel_workload.py](../../../engines/sim_v7/tests/test_personnel_workload.py) |
| `conditioned_projections` | RESEARCH_ONLY | [tools/spatial_opportunity.py](../../../tools/spatial_opportunity.py) | Opportunity by game state. Needs reviewed evidence to certify | spatial draws | receipt | none found |
| `breakout` | RESEARCH_ONLY | [tools/walkforward_breakout_research.py](../../../tools/walkforward_breakout_research.py) | Walk-forward role-volume breakout signal | pbp (nflverse) | CSV | [tools/tests/test_defensive_backtest.py](../../../tools/tests/test_defensive_backtest.py), [tools/tests/test_offensive_walkforward_window.py](../../../tools/tests/test_offensive_walkforward_window.py) |
| `red_zone_opportunity` | RESEARCH_ONLY | [engines/usage_reliance.py](../../../engines/usage_reliance.py) | Red zone share | pbp (nflverse) | JSON | [tests/test_postgame_learning_loop.py](../../../tests/test_postgame_learning_loop.py) |
| `grok_integration_point` | BLOCKED | none exists | Reserved for the independent opportunity research. Nothing is wired. See the notes above |  |  |  |
| `analyst_projection` | RESEARCH_ONLY | [engines/intelligence/model.py](../../../engines/intelligence/model.py) | Volume-first player forecast, saved before the simulations | pinned play data | stage 15 | [engines/intelligence/tests/test_pipeline.py](../../../engines/intelligence/tests/test_pipeline.py) |
| `decision_stages` | RESEARCH_ONLY | [engines/intelligence/decide.py](../../../engines/intelligence/decide.py) | Reconciliation, resilience, pricing and the weighted decision | stages 1 to 15, simulations | stages 16 to 23 | [engines/intelligence/tests/test_pipeline.py](../../../engines/intelligence/tests/test_pipeline.py) |
| `portfolio_exposure` | RESEARCH_ONLY | [rico_slips/exposure.py](../../../rico_slips/exposure.py) | What picks have in common and what fails together | picks, owner tickets | stage 20 | [engines/intelligence/tests/test_pipeline.py](../../../engines/intelligence/tests/test_pipeline.py), [engines/intelligence/tests/test_slip_gates.py](../../../engines/intelligence/tests/test_slip_gates.py) |
| `one_model_run` | ACTIVE | [one_model/run.py](../../../one_model/run.py) | Fires every part in order for a game, checks they agree, writes one breakdown. Research only | frozen projections, boards, saved prices, lessons | runs/one_model | [one_model/tests/test_run.py](../../../one_model/tests/test_run.py) |

### Where files of this category live

| Path | Default status | Holds |
|---|---|---|
| `docs/ghost6/04_opportunity_intelligence/` | ACTIVE | Navigation and records for this category |
| `engines/intelligence/` | ACTIVE | Mandatory intelligence chain, decision stages and decision board |
| `engines/dooe/` | EXPERIMENTAL | Snap-by-snap opportunity engine |
| `engines/equations/` | EXPERIMENTAL | Opt-in volume and yardage candidates, off by default |
| `core/` | RESEARCH_ONLY | Possession and period engines v0 |
| `one_model/` | ACTIVE | The whole model in one ordered run: lineup, memory, conditions, Leak Finder, opportunity, pressure, randomness, projections, edges, slips, then in-game and postgame learning |
<!-- /generated -->
