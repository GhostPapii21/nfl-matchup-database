# learning/ — shadow lesson store, loader and learning prompt (refs NFL-98, NFL-105)
Shadow only. projection_ready stays false. No weights, formulas, calibration or protocol files are touched.

| Path | What |
|---|---|
| LEARNING_PROMPT_v1.md / learning_prompt_v1.json | Versioned learning prompt for the intelligence model + doc build; monthly re-run recipe |
| build_lessons_store.py | Builds the store from all lesson sources; caps status at shadow_eligible; retains prior lessons |
| lessons_loader.py | Walk-forward read path + shadow overlay |
| lessons_store/lessons_shadow.json | Repo copy of the store (history/ has dated snapshots) |
| sources/ | Snapshots of off-main sources (box registry v3.1, candidates, SGP pairs/rules @c15f8c2e, slip auditor @74c01bab, Dec 6 diagnosis) |
| QUARANTINE_DIAGNOSIS.md, quarantine/repro.sh | Blockage causes with reproductions |
| PROPOSED_GATE_CHANGE.md | Gate/infra changes for Rico (not applied) |

## Store paths (stable)
- Box (durable): `/workspace/nfl-learning/lessons_store/lessons_shadow.json`
- Repo: `learning/lessons_store/lessons_shadow.json`
- Override: `$NFL_LESSONS_STORE`. Resolution order: arg > env > box > repo.

## Per-lesson schema
`id, lane (projection|slip_construction), topic, scope, condition, effect {direction, magnitude, unit}, evidence {n, ci, weeks, as_of_week, as_of_date}, status (quarantined|shadow_eligible|approved), source, created_at` (+ source_kind, gate, projection_ready=false; slip lessons carry touches_projection_weights=false).

## API (stable; used by the Sunday breakdown worker)
```python
from learning.lessons_loader import load_lessons, shadow_overlay, slip_pair
load_lessons(as_of_date, lane, *, statuses=None, store_path=None) -> list[dict]
    # only lessons with evidence.as_of_date strictly before as_of_date; undated lessons excluded
shadow_overlay(baseline, as_of_date, *, features=None, store_path=None) -> dict
    # {baseline (unchanged), shadow (p shifted, cap ±0.03), fired [{id, why, delta_p}], flags [...], projection_ready: False}
    # only shadow_eligible/approved projection lessons move numbers; weather/film = flag; quarantined = watch flag
slip_pair(leg_a, leg_b, as_of_date, *, store_path=None) -> dict | None
    # conservative SGP pair (lower CI credit / exclusion); None = unknown pair → independent + flag
```

## Rebuild / test
```
python3 -m learning.build_lessons_store --as-of YYYY-MM-DD   # writes repo + box store
python3 -m pytest -q tests/test_lessons_loader.py
```
