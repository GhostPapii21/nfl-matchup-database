# slip_construction — Slip Construction Auditor & Tailored Slip Builder (refs NFL-105)

**SHADOW / REPORT ONLY.** projection_ready stays false. Nothing here places bets, writes to a production slip or
app path (outputs are guarded to `slip_construction/reports|lessons`), changes model weights/formulas, or touches
calibration / protocol files. Requested by Rico, Dec 11 2026. Additive to the film/mechanism learning work.

## Layout
| path | what |
|---|---|
| audit.py | Slip audit & loss-diagnosis engine -> reports/slip_audit.{md,json}, reports/slip_audit_records.json |
| generator.py | Tailored slip generator -> reports/generated/<stem>.{md,json} |
| correlation.py | Pluggable joint-probability + conflicting-leg hook (for research/sgp_correlation) |
| lessons.py | slip_construction lessons (own namespace) + walk-forward -> lessons/ |
| data/settled_*.json | Settled slips in the normalized schema (e.g. Rico's 6 FD SGPs, MIN@NE Dec 10) |
| data/inputs/ | Frozen generator inputs (Wk14 breakout board copy) |
| tests/ | pytest |

## Run
    python -m slip_construction.audit                       # all repo settled-slip sources
    python -m slip_construction.audit --slips file.json     # one normalized file
    python -m slip_construction.generator --input slate.json
    python -m slip_construction.generator --breakout-board slip_construction/data/inputs/wk14_breakout_board_vetted_20261211.json
    python -m slip_construction.generator --input slate.json --joint-fn mod:fn --conflicts-fn mod:fn
    python -m slip_construction.lessons [--as-of YYYY-MM-DD]
    SLIP_CONSTRUCTION_LESSONS=1 python tools/run_learning_cycle.py --ledger ...   # optional loop step
    python -m pytest slip_construction/tests

## Audit sources (default)
rico_slips/out/legs_graded.csv (Dec 6, 5 slips, engine medians/p for some legs), rico_slips/out/history_legs_all.csv +
rico_slips/data/history_*tickets.csv (Sep 25–Nov 30 NFL tickets, no projections), grading/results/*.research.jsonl
report_slip rows, and slip_construction/data/settled_*.json. Each report lists path, rows, last commit (ET) and sha256.

## Buckets and thresholds (audit.THRESHOLDS)
Side-adjusted ratio r = rung/median (over) or median/rung (under).
- over_reach_vs_projection: missed leg with r > 1.00, or (no median) model p < 0.50.
- projection_miss: missed leg with r <= 1.00, or (no median) model p >= 0.50.
- game_script_conflict: same game has a game-total under (unless the rung is 7+ above the market total) plus 2+ player
  overs; rushing overs on both teams; or an underdog RB rush over with spread >= 7.
- leg_bloat: 5+ legs, complete leg list, lost by 1–2 legs, every miss had model p < 0.60. Unknown p -> "candidate" only.
- redundant_exposure: the missed leg (same rung) is on 2+ slips, or the same player+market was missed on 3+ lost slips.
- Primary: bucket with the most attributed missed legs; ties go structural first (order above).
  A lost slip gets a primary only when every missed leg has a projection; otherwise insufficient_projection_data.
- Cushion: floor (r <= 0.85), median (0.85–1.10), ceiling (r > 1.10); p25/p75 used instead when present.
  Live legs are reported separately.

## Generator rules (generator.GEN)
Exclude: passing yards / Pts+Reb; RB rushing legs with carry share < 50% or unknown; vet verdict CUT; flags
questionable/doubtful/out/model-suspect; script alignment -1 (underdog RB over at spread >= 7, yardage over at total <= 41).
Singles: p >= 0.62 and edge >= +4 pts. Pairs: each leg p >= 0.60, edge >= +3. 3-leg SGP: same game, each leg p >= 0.58,
edge >= +2, passes conflict rules. Ceiling SGP: highest alt per leg with p >= 0.25, labeled HIGH VARIANCE, stake capped at
0.25u. Stakes are shadow units. Leg p is given, or interpolated from p10/p25/p50/p75/p90 (unknown past the tail).

## Normalized slip schema
{"slips": [{"slip_id","date","timing","status","legs_declared","odds","stake","boost","rule_flags",
  "legs": [{"player","player_resolved","team","game","market","side","threshold","result":"hit|miss|push|void",
            "actual","median","p10","p25","p75","p90","p_hit","total","spread"}]}]}

## Learning loop
Lessons live only in lessons/ under namespace slip_construction, built from slips settled strictly before as_of,
status quarantined, applies_to slip_builder_rules_only. Walk-forward scores each date on lessons from earlier dates.
Promotion needs a pre-registered claim, 30+ test slips over 4+ dates, and Rico's OK; never automatic.
cycle_step hashes 70+ protected files (engines/**/*.json, calibration, market_calibration, weights, evaluation,
PROTOCOL_FREEZE) before/after and raises SLIP_CONSTRUCTION_WEIGHT_MUTATION on any change.
