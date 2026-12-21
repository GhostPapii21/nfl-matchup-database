# 2-Legs-Per-Game Correlated Slip Architecture Rules

> **Status**: Research only. Not validated. Not betting advice. `projection_ready = false`.
> **Scope**: Applies to `slips/pod_pricer.py`, `slips/slip_assembler.py`, and `slips/example_2leg_pods.py` alongside `slips/joint.py`.

## 1. Hard Structural Constraint (2-Legs-Per-Game Pods)

All multi-leg NFL slips MUST be constructed from validated intra-game 2-leg pods:

| Slip Size | Structure | Rule |
|---|---|---|
| **5-leg** | `2 + 2 + 1` | Two validated 2-leg pods from 2 distinct games + 1 standalone leg from a 3rd distinct game. |
| **6-leg** | `2 + 2 + 2` | Three validated 2-leg pods across 3 distinct games. |
| **7-leg** | `2 + 2 + 2 + 1` | Three validated 2-leg pods across 3 distinct games + 1 extra leg that may **ONLY** be game `spread`, `moneyline`, or `total`. Never a 3rd player prop in any game. |
| **8-leg** | `2 + 2 + 2 + 2` (game lines) | Three validated 2-leg pods across 3 distinct games + 2 extra legs that may **ONLY** be game `spread`, `moneyline`, or `total`. Never a 3rd player prop in any game. |

- Overlapping pod games are forbidden (each 2-leg pod comes from a distinct `game_id`).
- No game may ever contain more than 2 player props.
- If an extra game-line leg in a 7- or 8-leg slip shares a `game_id` with a pod, it must still pass all intra-game conflict checks against both legs of that pod and is explicitly flagged in `cross_game_independence_note`.

## 2. Two-Layer Math Engine (All Math Stays in Python)

1. **Layer 1 — Intra-Game 2-Leg Pod Simulator (`slips/pod_pricer.py`)**
   - Reuses `slips/joint.py` (`Leg`, `leg_hits`, `joint_from_hits`, `wilson`) and `betmath/` (`american_to_decimal`, `implied_prob`, `ev_per_dollar`). Does **not** rebuild simulation engines.
   - Computes true joint probability P(A ∩ B) directly from paired simulation trials (`price_pod_from_sim`) or via a deterministic bivariate Gaussian-copula simulation (`price_pod_bivariate`).
   - Always reports `p_joint` alongside `p_independent = P(A) * P(B)` (explicitly labeled as comparison only, never the pod probability), `correlation_boost = P(A ∩ B) - P(A)P(B)`, `lift = P(A ∩ B) / (P(A)P(B))`, `correlation_tax_ratio = sgp_decimal / (dec_A * dec_B)`, and `ev_per_dollar_joint`.
   - Flags a caution whenever `correlation_tax_ratio < 0.70` (steep SGP correlation tax).

2. **Layer 2 — Cross-Game Portfolio Optimizer (`slips/slip_assembler.py`)**
   - Treats each validated 2-leg pod from a distinct game as an independent super-leg across games.
   - Multiplies cross-game pod joint probabilities `P_slip_joint = prod(P(A_i ∩ B_i)) * prod(P(E_j))` and ranks highest-EV valid combinations without overlapping pod games.
   - Always reports the independent cross-game product alongside it for transparent comparison.

## 3. High-Signal Positive Pairings & Rejected Conflicts

### Prioritized Positive-Correlation Archetypes
Derived from recent performance, offensive/defensive team stats, game script tendencies, Ghost6 matchup intelligence, and empirical study evidence (`CORRELATED_LEG_RULES.md`):

- **NFL Zone-Beater Duo (`zone_beater_duo`)**: QB Pass Completions Over + Slot WR Receptions Over (high short-area volume vs. soft zone coverage; correlation boosted when opponent zone rate is elevated).
- **QB + WR1 Stack (`qb_wr1_stack`)**: QB passing volume Over + same-team primary receiver Over (reference study lift ~1.315; note QB passing-yards legs carry a standing-rule caution).
- **QB Pass TDs + WR/TE Anytime TD (`qb_td_wr_td`)**: QB Pass TDs Over + same-team primary receiver Anytime TD (reference study lift ~1.501).
- **Favorite Script + RB1 Rush (`favorite_rb_script`)**: Team Favorite Spread/Moneyline + same-team RB1 Rush Yards Over (reference study lift ~1.117).
- **Shootout Pass Stack (`shootout_pass_stack`)**: Game Total Over + passing/receiving Over (reference study lift ~1.235).

### Hard Rejected Conflicts / Unaligned Pairs
- **Game Total Under + Same-Game Player Over** (standing rule + empirical lift 0.876).
- **Team Total Under + Same-Team Player Over**.
- **Opposing RB1s Both Over** (empirical lift 0.909).
- **RB1 Rush Over + Own Team Pass Volume / QB Pass Over** (empirical lift 0.793–0.912).
- **Same-Player Redundant Stacks** (e.g., WR1 receiving yards + WR1 receptions — one outcome priced twice).
- **Mutually Exclusive / Opposing Sides** or **Negative Correlation** (rho < 0).

## 4. Oversight & Isolation Guardrails

- **Approved books only**: `FanDuel`, `DraftKings`, `Pinnacle`, `BetMGM`. Prediction markets (e.g. Kalshi) and unapproved books are rejected.
- **Zero paid Odds API calls**: this module performs no network requests.
- **Research-only / shadow-only**: `research_only = True`, `projection_ready = False`, no production weights or formulas touched.
- **Learning-loop isolation**: any future walk-forward logging must stay shadow-only, never write `data/learning-state`, never mark lessons `approved`, and never mutate raw player-projection weights.

## 5. Future Orchestration & Model Routing Notes

For future automated orchestration (not wired into live execution):
- **Opus 5.5**: Heavy matchup modeling, scheme/coverage synthesis, and nuanced correlation-driver judgment.
- **Sonnet 5.5**: Slip assembly orchestration, candidate pod triage, and report synthesis.
- **Haiku 5.5**: High-volume parsing (schedules, box scores, quote normalization, inactive lists).
- **Math boundary**: All probability, copula simulation, de-vig, correlation tax, and EV math **stays strictly in Python** (`slips/pod_pricer.py`, `slips/slip_assembler.py`, `slips/joint.py`, `betmath/`). LLMs are used only for judgment, narrative context, and edge-case review.
