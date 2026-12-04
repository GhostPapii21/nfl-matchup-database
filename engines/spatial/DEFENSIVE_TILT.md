# Defensive Tilt — Built-in Spatial Layer

**Location:** `engines/spatial/defensive_tilt.py`  
**Status:** Thin wrapper over existing Equation B and Equation D logic.  
**Purpose:** Make opportunity (zone-share) tilt and defensive completion tilt a first-class, documented path for defensive analysis.

## What It Exposes

### Opportunity tilt (Equation B — zone shares)
- Adjusts a QB’s pregame 13-zone directional profile toward zones a defense has historically allowed more (or less) than expected.
- Uses the opponent-adjusted log residual already computed by `defense_profiles()`.
- Softmax form preserves a valid probability distribution.
- Default \(\beta = 0.7\) (fitted; gain not statistically significant on walk-forward).

### Completion tilt (Equation D)
- Adds the defense × depth-band random effect to the hierarchical completion logit.
- This was the stronger defensive signal in the 266-game walk-forward (V3).

## Usage

```python
from engines.spatial.defensive_tilt import (
    apply_opportunity_tilt,
    neutral_vs_matchup_zone_shares,
    completion_tilt_from_model,
)

# Opportunity tilt
tilted = apply_opportunity_tilt(qb_P, defense_X, beta=0.7)
comparison = neutral_vs_matchup_zone_shares(qb_P, defense_X)

# Completion tilt (after fitting a CompletionModel)
logit_matchup = completion_tilt_from_model(model, qb_id, rec_id, defteam, use_def=True)
logit_neutral = completion_tilt_from_model(model, qb_id, rec_id, defteam, use_def=False)
```

## Notes
- Opportunity tilt and completion tilt remain separate so a defense is not double-counted.
- Neutral vs matchup comparison is CRN-friendly when used inside the spatial simulator.
- No new fitting logic was added; this is a clean interface over the existing spatial engine.

**Related files:**  
`engines/spatial/fit.py` (Equations B and D)  
`engines/spatial/RESULTS.md` (walk-forward variants V0–V3)  
`engines/spatial/params_spatial.json` (fitted defaults)
