# User Slip Failure Lessons — Game-Script & Opportunity Mismatch (as of 2026-12-21)

**Source**: Full set of settled FanDuel SGP/SGP+ tickets (multiple batches of screenshots). Research-only. projection_ready=false. Slip_construction lane only.

## Purpose
Force the model to learn from the dominant failure mode in the user's history: structurally good 7–8 leg slips that died on a single leg chosen because the player is a “favorite” instead of because that player matched the actual game script, opportunity, QB delivery, and defensive matchup.

## Core Failure Pattern
Many tickets had solid moderate-volume pairs and complementary roles. They still lost because one leg was a name the user likes (example: Nico Collins for ~60 yards) without checking:
- Opportunity (snap share, target share, recent usage, role vs teammates out)
- QB ability to deliver the ball under the expected pressure/script
- Individual defensive matchup (coverage type, CB/S/LB tendencies, zone vs man, single-high vs two-high)
- Whether the team was more likely to win on the ground than through the air that day
- Game script alignment (leading/trailing, pace, total, weather)

When that one leg was suppressed, the entire multi-leg ticket died even though the other legs were correctly correlated to each other.

## Lessons the Model Must Internalize
1. **Every leg must pass a game-script + opportunity filter before it is eligible.**
   - Do not include a player solely because they are a familiar high-usage name.
   - Require evidence that the player is likely to see the volume needed for the chosen line given the expected script.

2. **Check the full chain for each receiving/rushing leg:**
   - QB dropbacks / pass attempts expected (pressure rate, blitz rate, script)
   - Player target share and recent target rate in similar scripts
   - Defensive coverage tendencies the player will face (and historical success against that coverage)
   - Run vs pass lean of the offense that day (team total, spread, weather, injuries)
   - Role stability (teammate out, snap jump, or reduced snaps)

3. **Prefer the strongest read for the actual script over the “usually good” player.**
   - If the script points to more ground volume, do not force a high receiving line on a name you like.
   - If the QB is under heavy pressure or the defense limits that route type, drop or downgrade the leg.

4. **One mismatched leg kills the ticket.**
   - In 7–8 leg constructions this was the dominant loss mechanism.
   - The model should surface the weakest script-aligned leg and either replace it or flag the whole slip as fragile.

5. **Correlation only holds inside the same script.**
   - Moderate pairs cash when both legs live in the same volume environment.
   - A moderate pair next to a script-mismatched “favorite” leg still loses.

## Generation Rules (add to slip_construction)
- Before ranking a 2-leg pod, run every candidate leg through the opportunity + script filter above.
- Flag any leg that is a “familiar name” without supporting opportunity or matchup evidence.
- Prefer replacing a mismatched leg with the strongest available moderate read that matches the script (even if it is a less familiar name).
- In longer constructions (6–8 legs), explicitly list the single weakest script-aligned leg and recommend a replacement or a shorter pod.
- Continue to prioritize the green-zone pairs from the correlation heatmap and strengths file, but only after they clear the script/opportunity gate.

## Status
shadow_eligible for slip_construction lane. Do not touch projection weights. Next build_lessons_store run should load this as a high-priority failure-avoidance source.

Refs: user settled slips (all batches), user_strengths_build_priority_20261221.md, sgp_correlation_heatmap_20261221.md, Ghost6 learning memory.
