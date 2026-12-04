# Sharp Money Tracking — Friday 2026-12-04 AM Baseline

**As-of:** 2026-12-04 ~07:30 ET  
**Module:** `market_calibration/sharp_money_scorer.py`  
**Purpose:** Phase 5 post-MC filter that identifies when the public is heavy on a side but money and/or the line disagree, and names the sharp side.

## Friday Snapshot Results

| Game     | Public Side | Tickets | Money on Public | RLM | Key# | Sharp Side   | Score | Recommendation            |
|----------|-------------|---------|-----------------|-----|------|--------------|-------|---------------------------|
| DET@ATL  | DET −5.5    | 90%     | 87%             | No  | No   | DET −5.5     | 35    | public_aligned_raise_edge |
| MIA@DEN  | MIA +16.5   | 66%     | 35%             | Yes | No   | DEN −16.5    | 75    | confirm_sharp             |
| CAR@MIN  | MIN −7      | 63%     | 92%             | No  | Yes  | MIN −7       | 75    | confirm_sharp             |
| WAS@TEN  | WAS −3.5    | 78%     | 36%             | Yes | Yes  | TEN +3.5     | 85    | confirm_sharp             |

## Decision Layer Impact

**DET@ATL**: Public and money aligned. Raise required model edge to fade Detroit or play the Under. Total elevation to 54.5 supports the prior high-scoring script.

**Sharp sides (public heavy, money/line disagree)**:
- MIA@DEN → confirm Broncos / Under
- CAR@MIN → confirm Vikings -7
- WAS@TEN → confirm Titans +3.5

Use only as a post-MC filter. Do not override opportunity budgets or 100k trials.

Re-snapshot Sunday morning after the Friday injury report.
