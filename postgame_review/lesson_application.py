"""Does a stored lesson change a number? Traced per game and lesson: ledger -> recall -> engine input -> factor.

Read-only. It uses the same recall and draw functions as engines/sim_v7, under the rules a protected forecast uses.
`if_activation_were_proven` repeats the trace without the activation-timeline rule. It is a diagnostic, never a forecast.

    python -m postgame_review.lesson_application --season 2026 --week 16 [--ledger PATH] [--out PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The one signal engines/sim_v7/engine.py turns into a factor (lesson_draw.draw_for). It scales the opposing offense.
SIM_CONSUMER = {"inside_receiving_back_strength_persists": ["lesson_points_factor", "lesson_rb_rush_factor"]}
# Topics the learning loop is asked to cover -> what identifies a ledger lesson on that topic. () = nothing exists.
TOPICS = {
    "game_script_prediction": (), "coaching_behavior": (), "quarterback_decisions": (), "opportunity_redistribution": (),
    "running_back_workload": ("rush_ypc", "back_clears", "runner_", "rush_yards_", "rush_left", "rush_middle", "rush_right"),
    "receiver_target_allocation": ("receiver_", "rec_ypt", "receptions_per_target"),
    "tight_end_usage": ("tight_end", "_te_"),
    "defensive_vulnerabilities": ("_leak_persists",),
    "coverage_mechanisms": ("pass_left", "pass_middle", "pass_right", "tackler"),
    "pressure_response": ("sack",),
    "personnel_changes": (), "red_zone_usage": ("prior_td_rate",), "breakout_conditions": (),
    "successful_projections": (), "failed_projections": ("_comes_back",),
    "simulation_calibration": (), "slip_construction_errors": (),
}
FIELDS = {"evidence": ("evidence_hash",), "applicability": ("situation",), "confidence": ("holdout_n",), "counterevidence": ("oppose_n",),
          "affected_engine": ("engine",), "stable_identifier": ("lesson_id",)}


def topics(lessons) -> dict:
    out = {}
    for name, keys in TOPICS.items():
        rows = [x for x in lessons if any(k in x["signal_id"] for k in keys)]
        out[name] = {"lessons": len(rows), "active": sum(x["status"] == "active" for x in rows), "status": "COVERED" if rows else "NO_LESSONS"}
    return out


def _effects(draw: dict) -> dict:
    return {team: {"scales_the_offense_facing": team, "inside_rb_shift": round(v["inside_rb_shift"], 5),
                   "lesson_rb_rush_factor": round(1.0 - max(0.0, v["inside_rb_shift"]), 5), "applied": v["applied"],
                   "applied_but_read_by_no_simulation_input": sorted(set(v["memory_applied"]) - set(SIM_CONSUMER))} for team, v in draw.items()}


def trace(game_id: str, forecast_at: str, kickoff: str, ledger) -> dict:
    from engines.sim_v7.lesson_draw import draw_for, recall_defenses
    _, receipts, feats = recall_defenses(game_id, forecast_at, kickoff, str(ledger), require_validated_activation=True)
    _, open_receipts, open_feats = recall_defenses(game_id, forecast_at, kickoff, str(ledger))
    used = _effects(draw_for(receipts, feats))
    why = Counter(r["disposition"] + ":" + str(r["reason"]) for q in receipts.values() for r in q.get("lessons") or [])
    return {"game_id": game_id, "forecast_at": forecast_at, "teams_without_a_team_card": sorted(set(game_id.split("_")[2:]) - set(receipts)),
            "recall_dispositions": dict(why), "simulation_input": used,
            "changes_the_simulation": any(v["inside_rb_shift"] > 0 for v in used.values()),
            "if_activation_were_proven": _effects(draw_for(open_receipts, open_feats))}


def report(season: int, week: int, ledger, at: str | None = None) -> dict:
    from ghost6.core import parse_ts
    from ghost6.schedule import catalog
    at = at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    lessons = (doc := json.loads(Path(ledger).read_text()))["lessons"]
    games = {gid: g.kickoff_utc for gid, g in catalog().items() if gid.startswith(f"{season}_{week:02d}_") and g.kickoff_utc and parse_ts(g.kickoff_utc) > parse_ts(at)}
    rows = {gid: trace(gid, at, k, ledger) for gid, k in sorted(games.items())}
    missing = {name: sum(any(x.get(k) in (None, "") for k in keys) for x in lessons) for name, keys in FIELDS.items()}
    return {"schema": "ghost6-lesson-application/1", "season": season, "week": week, "generated_at": at,
            "ledger_sha256": hashlib.sha256(Path(ledger).read_bytes()).hexdigest(), "projection_ready": False,
            "lessons": {"total": len(lessons), "by_status": dict(Counter(x["status"] for x in lessons)),
                        "with_activation_timeline": sum(bool(x.get("approved_at") and x.get("activated_at")) for x in lessons),
                        "missing_required_field": missing, "read_by_the_simulation": sorted(SIM_CONSUMER)},
            "topic_coverage": topics(lessons), "graded_in_ledger": len(doc.get("grades") or []),
            "games_changed_by_a_lesson": sum(r["changes_the_simulation"] for r in rows.values()), "games": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--ledger", type=Path, default=ROOT / "research/learning_memory/ledger.json")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    doc = report(a.season, a.week, a.ledger)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print("LESSON_APPLICATION " + json.dumps({"games": len(doc["games"]), "games_changed_by_a_lesson": doc["games_changed_by_a_lesson"],
          "topics_without_lessons": [k for k, v in doc["topic_coverage"].items() if not v["lessons"]], **doc["lessons"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
