# Example receipts, Houston at Philadelphia

From run `20261224T052027Z-pregame-4c64433b`. Rebuild or check it with `python -m engines.intelligence.pipeline audit --run game_artifacts/2026/week_16/2026_16_HOU_PHI/runs/20261224T052027Z-pregame-4c64433b --deep`.

All receipts: [`receipts.json`](../../game_artifacts/2026/week_16/2026_16_HOU_PHI/runs/20261224T052027Z-pregame-4c64433b/intelligence/receipts.json). Each stage: [`stages/`](../../game_artifacts/2026/week_16/2026_16_HOU_PHI/runs/20261224T052027Z-pregame-4c64433b/intelligence/stages). The board: [`decision_board.html`](../../game_artifacts/2026/week_16/2026_16_HOU_PHI/runs/20261224T052027Z-pregame-4c64433b/intelligence/decision_board.html).

## A blocked pick

Tanner McKee over 19.5 rushing yards, +410 at fanduel. He needs 5.0 carries and is projected for 0.98. Status: **BLOCKED**.

```json
{
 "american": 410.0,
 "assumptions": [
  "defense: 2026_16_HOU_PHI:HOU weak at middle",
  "defense: 2026_16_HOU_PHI:HOU weak at right end",
  "efficiency: 2026_16_HOU_PHI:PHI:rushing efficiency above usual",
  "volume: 2026_16_HOU_PHI:PHI:rushing volume",
  "workload: 2026_16_HOU_PHI:00-0038400:carries"
 ],
 "book": "fanduel",
 "break_even": 0.1961,
 "certification": "RESEARCH_ONLY",
 "estimate_minus_break_even": 0.2349,
 "estimated_chance": 0.431,
 "evidence": {
  "coaching": {
   "conflict": false,
   "pass_rate_vs_league": -0.004,
   "status": "OK"
  },
  "history": {
   "challenges": [
    "similar players cleared this line in only 21% of 102 games",
    "needs clearly better efficiency than usual at his projected volume",
    "workload changes a lot with the score"
   ],
   "comparable_hit_rate_over": 0.206,
   "contradicts": false,
   "status": "OK"
  },
  "opportunity": {
   "chance_of_needed_volume": 0.027,
   "needed": 5.0,
   "projected": 0.98,
   "status": "OK",
   "sufficient": false,
   "volatility": 1.35
  },
  "requirement": {
   "efficiency_needed": 19.86,
   "efficiency_vs_usual": 5.08,
   "realistic": false,
   "status": "OK"
  },
  "script": {
   "chance": null,
   "needs": null
  }
 },
 "failed_gates": [
  "PROJECTION_NOT_CERTIFIED",
  "UNVALIDATED_PROBABILITY",
  "MISSING_SIMULATION",
  "INSUFFICIENT_OPPORTUNITY",
  "UNREALISTIC_PRODUCTION_REQUIREMENT",
  "UNSUPPORTED_EFFICIENCY",
  "FRAGILE_GAME_SCRIPT"
 ],
 "game_id": "2026_16_HOU_PHI",
 "is_main": false,
 "line": 19.5,
 "market": "rush_yds",
 "missing_inputs": [],
 "passed_gates": [
  "COACHING_CONFLICT",
  "CONFLICTING_GAME_SCRIPT",
  "CONFLICTING_OPPORTUNITY",
  "CORRELATED_FAILURE_RISK",
  "ENGINE_DISAGREEMENT",
  "EXPOSURE_NOT_ASSESSED",
  "HISTORICAL_CONTRADICTION",
  "MISSING_EVIDENCE",
  "PLAYER_UNAVAILABLE",
  "PRICE_WORSE_THAN_ESTIMATE",
  "REPEATED_PLAYER_EXPOSURE",
  "SHARED_OPPORTUNITY_EXPOSURE",
  "STALE_PRICE",
  "UNSUPPORTED_JOINT_PROBABILITY"
 ],
 "pick_id": "2026_16_HOU_PHI:00-0038400:rush_yds:over:19.5",
 "player": "Tanner McKee",
 "player_id": "00-0038400",
 "position": "QB",
 "reason_codes": [
  "PROJECTION_NOT_CERTIFIED",
  "UNVALIDATED_PROBABILITY",
  "MISSING_SIMULATION",
  "INSUFFICIENT_OPPORTUNITY",
  "UNREALISTIC_PRODUCTION_REQUIREMENT",
  "UNSUPPORTED_EFFICIENCY",
  "FRAGILE_GAME_SCRIPT"
 ],
 "score": 0.457,
 "score_considered": false,
 "side": "over",
 "status": "BLOCKED",
 "team": "PHI"
}
```

## A replacement that cannot bypass the gate

```json
{
 "alternative": "2026_16_HOU_PHI:00-0034383:rec_yds:under:23.5",
 "alternative_failed_gates": [
  "PROJECTION_NOT_CERTIFIED",
  "UNVALIDATED_PROBABILITY",
  "ENGINE_DISAGREEMENT"
 ],
 "alternative_player": "Dalton Schultz",
 "alternative_ran_every_stage": true,
 "alternative_status": "BLOCKED",
 "contradictory_evidence": [
  "similar players cleared this line in only 21% of 102 games",
  "needs clearly better efficiency than usual at his projected volume",
  "workload changes a lot with the score"
 ],
 "decision": "ABSTAIN",
 "difference": {
  "chance_of_needed_volume": [
   0.027,
   0.441
  ],
  "failed_checks": [
   3,
   2
  ],
  "range_across_methods": [
   0.395,
   0.109
  ],
  "scripts_held": [
   "0 of 3",
   "3 of 3"
  ]
 },
 "failed_gates": [
  "PROJECTION_NOT_CERTIFIED",
  "UNVALIDATED_PROBABILITY",
  "MISSING_SIMULATION",
  "INSUFFICIENT_OPPORTUNITY",
  "UNREALISTIC_PRODUCTION_REQUIREMENT",
  "UNSUPPORTED_EFFICIENCY",
  "FRAGILE_GAME_SCRIPT"
 ],
 "original": "2026_16_HOU_PHI:00-0038400:rush_yds:over:19.5",
 "original_status": "BLOCKED",
 "projected_opportunity": 0.98,
 "removes_shared_failure": true,
 "required_opportunity": 5.0,
 "still_shared": [],
 "why": "the alternative is BLOCKED"
}
```

## Two players, one shared failure

Tanner McKee over 177.5 passing yards and Makai Lemon over 39.5 receiving yards need the same quarterback and the same passing volume. Both fail in 62.3% of stress draws, against 57.4% if they were unrelated. These draws are not calibrated.

```json
{
 "joint_failure": {
  "basis": "stress draws with the game script switched on; uncalibrated",
  "both_fail": 0.6226,
  "draws": 20000,
  "excess": 0.0485,
  "if_independent": 0.5741
 },
 "picks": [
  "2026_16_HOU_PHI:00-0038400:pass_yds:over:177.5",
  "2026_16_HOU_PHI:00-0040867:rec_yds:over:39.5"
 ],
 "shared_assumptions": [
  "quarterback: 2026_16_HOU_PHI:PHI:Tanner McKee",
  "volume: 2026_16_HOU_PHI:PHI:passing volume"
 ]
}
```
