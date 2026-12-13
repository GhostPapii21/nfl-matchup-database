---
name: slip-auditor
description: Use when Rico says "audit my slips", after a slate settles, or before building new NFL slips. Runs the repo's slip auditor (python -m slip_construction.audit) on settled slips, sorts every lost slip by why it lost (over-reach vs projection, projection miss, game-script conflict, leg bloat, redundant exposure), reports hit rates by leg count and cushion, and refreshes the quarantined slip_construction lessons (walk-forward only) for the learning loop. Shadow only; never touches projection weights; never sets a lesson to approved.
---

# Slip Auditor (shadow, refs NFL-105)

Explains why settled slips lost, so slip *construction* improves without touching player projections.
Code: `slip_construction/` (audit.py, lessons.py, common.py). Learning-loop wiring: `learning/build_lessons_store.py`,
`learning/lessons_loader.py` (`load_lessons`, `latest_slip_lessons`). Status: research branch, not merged; nothing adopted.

## Hard rules
- Shadow / report only. `projection_ready` stays false. No bet, no app or production slip path (outputs are guarded to
  `slip_construction/reports|lessons`).
- Slip lessons live only in the `slip_construction` lane. They never feed `shadow_overlay`, any engine, sim input or
  projection weight. `cycle_step` hashes 70+ protected files and raises `SLIP_CONSTRUCTION_WEIGHT_MUTATION` on any change.
- Walk-forward: a lesson used for slate D is built only from slips settled strictly before D.
- Every lesson enters `quarantined`. Never write `approved` (the store builder caps it). Promotion needs a pre-registered
  claim, 30+ walk-forward test slips over 4+ dates, and Rico's explicit OK.
- No invented numbers: missing projection = `unknown` / `insufficient_projection_data`, never zero. Report sources with
  path, row count, last commit (ET) and sha256 (the report does this).

## Inputs
- Default (no args): `rico_slips/out/legs_graded.csv`, `rico_slips/out/history_legs_all.csv`, `rico_slips/data/history_*tickets.csv`,
  `grading/results/*.research.jsonl` report_slip rows, and `slip_construction/data/settled_*.json`.
- New settled slips: add a file `slip_construction/data/settled_<date>_<desc>.json` in the normalized schema:

```json
{"slips": [{"slip_id": "...", "date": "YYYY-MM-DD", "timing": "pregame|live", "status": "won|lost", "legs_declared": 6,
  "odds": "+450", "stake": 5, "boost": null, "rule_flags": [],
  "legs": [{"player": "...", "team": "...", "game": "AWAY@HOME", "market": "rec_yds", "side": "over", "threshold": 49.5,
            "result": "hit|miss|push|void", "actual": 61, "median": 55.0, "p25": null, "p75": null, "p_hit": 0.58,
            "total": 44.5, "spread": -3.5}]}]}
```

## Run
```bash
python -m slip_construction.audit                         # all default sources -> slip_construction/reports/slip_audit.{md,json}
python -m slip_construction.audit --slips slip_construction/data/settled_X.json --stem slip_audit_X
python -m slip_construction.lessons --as-of YYYY-MM-DD    # lessons + walk_forward.json + slip_construction_lessons_series.json
cp slip_construction/lessons/slip_construction_lessons_series.json learning/sources/
python -m learning.build_lessons_store --as-of YYYY-MM-DD --out /workspace/nfl-learning/lessons_store/lessons_shadow_<tag>.json
python -m pytest -q slip_construction/tests tests/test_slip_lane_isolation.py
```
`--out` writes a NEW store file only; it refuses the live repo/box store paths. Replacing the live store needs Rico's OK.

## How the audit decides (matches slip_construction/audit.py)
Side-adjusted ratio r = rung / median (over) or median / rung (under):

```python
def side_ratio(leg):
    m, t = leg.get("median"), leg.get("threshold")
    if m is None or t is None or m <= 0 or t <= 0 or leg.get("market") in TD_MARKETS:
        return None
    return t / m if leg.get("side") != "under" else m / t

def leg_bucket(leg):            # for a missed leg
    r = side_ratio(leg)
    if r is not None:
        return "over_reach_vs_projection" if r > THRESHOLDS["over_reach_ratio"] else "projection_miss"
    p = leg.get("p_hit")
    if p is not None:
        return "over_reach_vs_projection" if p < THRESHOLDS["over_reach_p"] else "projection_miss"
    return UNKNOWN
```

Thresholds (`audit.THRESHOLDS`): over_reach_ratio 1.00, over_reach_p 0.50, cushion floor <= 0.85, ceiling > 1.10,
leg_bloat = 5+ legs lost by 1-2 legs with every miss p < 0.60, redundant = same missed leg on 2+ slips or same
player+market missed on 3+ lost slips, script conflict = game under + 2+ player overs (unless the under rung is 7+ above
the total), rushing overs on both teams, or an underdog RB rush over at spread >= 7.
Primary bucket = most attributed misses; ties go structural first. A lost slip gets a primary only when every missed
leg has a projection; otherwise `insufficient_projection_data`.

## Learning-loop wiring (walk-forward)
```python
# slip_construction/lessons.py
def build_series(slips, final_as_of=None):
    dates = sorted({s["date"] for s in slips if s.get("date") and s["date"] != UNKNOWN})
    cuts = dates[1:] + ([final_as_of] if final_as_of and (not dates or final_as_of > dates[-1]) else [])
    for d in cuts:
        for l in build_lessons(slips, d):          # uses only slips with date < d
            assert l["evidence_as_of"] < d and l["status"] == "quarantined"
```
The store builder ingests the series (`SOURCES["slip_auditor_series"]`) into lane `slip_construction` with
`touches_projection_weights=False`. Consumers read it with
`learning.lessons_loader.latest_slip_lessons(game_date, source_kind="slip_auditor")` (newest version per key whose
evidence is before the game date). The slip generator (`research/slip_generator`) shows these as context only; they are
not blended into hit-rate numbers while quarantined.

## Report to Rico (short)
Slips audited (won/lost), structural vs projection share of classified losses, top loss bucket with counts, leg-count
win rates with Wilson ranges, cushion hit rates, sources with pull/commit times. Say "unknown" for anything missing.
