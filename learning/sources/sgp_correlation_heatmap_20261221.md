# SGP Correlation Heatmap — User Historical Settled Slips (as of 2026-12-21)

**Source**: FanDuel settled SGP/SGP+ tickets uploaded Dec 2026 (multiple slates including Chiefs-Rams, Vikings-Patriots, Lions, Bills, etc.). Research-only. projection_ready=false. Shadow lane only.

## Purpose
Empirical correlation map from actual settled tickets. Used by slip_construction lane and any AI model reading the learning store. Strong positive pairs should be preferred for 2-leg pods. Weak/negative pairs should be filtered or flagged.

## Correlation Matrix (approximate conditional lift from visible tickets)

| Pair Type | Correlation Strength | Approx. Joint Hit Rate | Notes |
|-----------|----------------------|------------------------|-------|
| Primary WR yards (40-80) × QB pass yards | Strong positive (~0.70-0.78) | High | Jefferson + Cousins/Mahomes, JSN + Darnold, Shakir + Bills script |
| Lead back rush+rec (50-100) × complementary TE/slot | Strong positive (~0.65-0.75) | High | Walker 60+, Bucky 100+, Saquon 100+ + modest receiving |
| Same-player yards + receptions (moderate) | Very strong (~0.80+) | Highest | Rice 40+ + 4 rec, Walker yards + 2+ rec |
| Primary WR + complementary TE/slot volume | Strong positive (~0.68-0.75) | High | Rice + Downs, Jefferson + Hockenson lower, Shakir + Henry |
| Moderate volume pairs (same script) | Positive | Elevated | Clean 2-3 leg pods cash more often |
| Stretch alts (Kelce 50-60+, Rice 5+/60+, high secondary) | Weak / negative (~0.30-0.45) | Low | Moderate version of same player often hits while stretch misses |
| Multi-TD / ATD stacked with high yardage | Weak (~0.40-0.50) | Low | Walker 2+ TDs, various ATDs |
| Secondary or low-usage at stretch numbers | Weak | Low | Common single-leg killers |
| Cross-game legs | Near zero (independent) | Multiplicative | 6-15 leg SGP+ almost never cash fully |
| Injury voids / late role changes | Breaks correlation | N/A | Removes leg after ticket built |

## Key Rules Derived (for slip_construction lane)
1. Prefer 2-leg (or clean 3-leg) pods inside one game script.
2. Moderate volume first (40-80 WR yards, 50-100 rush+rec). Stretch alts on the same player kill the ticket.
3. Complementary roles (primary + TE/slot) over two stretches.
4. Conflict filter: do not pair two stretch alts or stretch + multi-TD in the same pod.
5. Third leg only as game line (spread/total/ML) if extending beyond 6 legs.
6. Same-player multi-stat at non-stretch numbers is highly correlated and preferred.

## Strengths Observed in User History
- Primary volume receivers at moderate alts + QB volume.
- Lead-back moderate usage.
- TE/slot as second leg when modest.
- Clean same-script 2-leg pods.

## Failure Modes (beyond pure non-production)
- Stretching the number on a player who has a moderate line available.
- Over-stacking beyond 2-3 correlated legs.
- Mixing script-dependent legs that fight each other.
- Secondary stretch legs.
- Injury voids.

## Visual
Heatmap generated 2026-12-21 showing green (strong positive) on primary volume pairs and red/orange on stretch/multi-TD/cross-game. Image asset available in conversation artifacts; matrix above is the machine-readable version for the learning loop.

**Status**: shadow_eligible for slip_construction lane. Do not touch projection weights. Add to lessons_store on next build_lessons_store run.

Refs: user settled slips Dec 2026, Draft PR slip pod architecture, Ghost6 learning memory.
