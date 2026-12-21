# User Strengths Priority — Build the Model Around These (as of 2026-12-21)

**Source**: Full set of settled FanDuel SGP/SGP+ tickets analyzed across multiple slates (NFL + college). Research-only. projection_ready=false. Slip_construction lane only.

## Purpose
Force the slip generator and learning models to prioritize the patterns that have actually cashed in the user's history. These are the highest-density edges. Everything else is secondary or filtered.

## Priority Order for Slip Construction (highest first)
1. **Same-player moderate multi-stat** (yards + receptions, both non-stretch)
   - Highest joint hit rate observed (~75-82%)
   - Examples: Rice 40+ + 4 rec, Walker yards + 2+ rec, Justice Hill 4+ rec + modest yards, Mark Andrews 50+ + 5+ rec
   - Rule: Prefer this pair when both numbers stay moderate.

2. **Moderate primary WR yards (40-80) + QB pass yards**
   - Joint hit rate ~68-75%
   - Examples: Jefferson + Cousins/Mahomes, JSN + Darnold, Shakir + Bills script, Emeka Egbuka moderate + Bryce Young volume
   - Rule: Keep the WR number in the moderate band. Do not stretch the same player.

3. **Lead-back moderate rush/rec (50-100) + complementary volume (TE/slot or same-script modest piece)**
   - Joint hit rate ~65-72%
   - Examples: Walker 60+, Bucky Irving moderate, Chuba Hubbard moderate + secondary that stayed modest
   - Rule: Moderate usage on the back + one modest complementary leg.

4. **Primary volume + modest complementary role (same game, same script)**
   - Joint hit rate ~66-74%
   - Examples: Rice + Downs, Jefferson + Hockenson lower, Shakir + Henry, Tre Harris + Mark Andrews moderate
   - Rule: Complementary roles over two stretch alts.

## Hard Filters (do not generate or heavily penalize)
- Stretch alt on a player who has a moderate line available (biggest single-leg killer).
- Multi-TD / ATD stacked with high yardage.
- Secondary or low-usage at stretch numbers.
- Any pair that mixes two stretch alts or stretch + multi-TD in the same pod.
- Cross-game legs beyond a single game line (spread/total/ML) as a third leg.
- Injury-risk voids when the player has limited practice or recent role change.

## Generation Rules for the Model
- Default to 2-leg (or clean 3-leg) same-script pods.
- Rank candidate pods by the priority order above.
- Prefer the moderate version of a player over the stretch version of the same player.
- Same-player moderate multi-stat is the default highest-priority pod when available.
- Third leg only as game line if extending past 6 total legs.
- Flag or exclude any leg that violates the hard filters.
- When multiple moderate options exist, prefer the one with clearer volume share / recent production.

## Status
shadow_eligible for slip_construction lane. Do not touch projection weights or sim inputs. Next build_lessons_store run should pick this up as a high-priority source for slip shaping.

Refs: user settled slips (full history), sgp_correlation_heatmap_20261221.md, Ghost6 learning memory, 2-leg pod architecture.
