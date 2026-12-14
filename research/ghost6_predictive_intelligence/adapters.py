"""Map committed repository artifacts onto the decision-layer inputs.

Nothing in this module invents a price, a probability, a simulation family,
or a Week 14 grade. A row that fails an identity or timestamp check is counted
and then left out of the score.
"""
from __future__ import annotations

import json
from pathlib import Path

from decision import is_pregame, mae, brier

PLAYER_MARKETS = {
    "passing_yards": "passing_yards",
    "rushing_yards": "rushing_yards",
    "receiving_yards": "receiving_yards",
    "receptions": "receptions",
    "rushing_plus_receiving": "rushing_plus_receiving",
}

# Exact player-field strings only. Ambiguous initials are not aliases.
WEEK14 = {
    "Carnell Tate": ("Carnell Tate", "C.Tate"),
    "Amon-Ra St. Brown": ("Amon-Ra St. Brown", "A.St. Brown"),
    "Jameson Williams": ("Jameson Williams",),
    "Zay Flowers": ("Zay Flowers", "Z.Flowers"),
    "Nico Collins": ("Nico Collins", "N.Collins"),
    "Chuba Hubbard": ("Chuba Hubbard", "C.Hubbard"),
    "James Cook": ("James Cook",),
    "Matthew Golden": ("Matthew Golden", "M.Golden"),
    "Jaxon Smith-Njigba": ("Jaxon Smith-Njigba", "J.Smith-Njigba"),
    "Cade Otton": ("Cade Otton", "C.Otton"),
    "DeVonta Smith": ("DeVonta Smith",),
    "Josh Downs": ("Josh Downs", "J.Downs"),
    "Emeka Egbuka": ("Emeka Egbuka", "E.Egbuka"),
    "Bijan Robinson": ("Bijan Robinson", "B.Robinson"),
    "Derrick Henry": ("Derrick Henry", "D.Henry"),
    "Khalil Shakir": ("Khalil Shakir", "K.Shakir"),
    "Mark Andrews": ("Mark Andrews", "M.Andrews"),
}

CHALLENGE_HYPOTHESES = (
    "qb_dependent_receiver_allocation",
    "dynamic_player_role",
    "opponent_adjusted_efficiency",
    "extreme_game_script",
    "explosive_tail",
    "joint_receiving_allocation",
    "conditional_rb_receiving_retention",
    "injury_return_workload",
    "situational_trust",
    "market_specific_calibration",
)


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _engine(projection: dict, kind: str) -> str:
    label = projection.get("kind")
    if isinstance(label, str) and label.strip():
        return label.strip()
    return f"{kind or 'unknown'}_packet_baseline"


def _ambiguous(row: dict) -> bool:
    match = row.get("player_match")
    if not isinstance(match, str):
        return False
    # "2 roster matches" is not a verified player. "1 roster match" is kept.
    lowered = match.lower()
    if "match" not in lowered:
        return False
    leading = lowered.split(" ", 1)[0]
    return leading.isdigit() and int(leading) != 1


def adapt_grading_row(row: dict, source_file: str, line_no: int) -> dict:
    """Return a decision-layer forecast, or a rejection with the original identity."""
    identity = f"{source_file}:{line_no}:{row.get('game_id')}:{row.get('market_key') or row.get('market_type')}"
    projection = row.get("projection") if isinstance(row.get("projection"), dict) else {}
    actual = row.get("actual") if isinstance(row.get("actual"), dict) else {}
    point = _num(projection.get("value"))
    observed = _num(actual.get("value"))
    forecast_at = projection.get("pulled_utc")
    kickoff = row.get("kickoff_utc")
    market_raw = row.get("market_type")
    market = PLAYER_MARKETS.get(market_raw)
    reasons = []
    if not isinstance(forecast_at, str) or not forecast_at or forecast_at == "unknown":
        reasons.append("forecast_timestamp_missing")
    elif not isinstance(kickoff, str) or not kickoff:
        reasons.append("kickoff_missing")
    elif not is_pregame(forecast_at, kickoff):
        reasons.append("post_kickoff")
    if point is None:
        reasons.append("point_missing")
    if observed is None:
        reasons.append("actual_missing")
    if market is None:
        reasons.append("market_not_in_decision_contract")
    if _ambiguous(row):
        reasons.append("ambiguous_player")
    model = row.get("model_prob") if isinstance(row.get("model_prob"), dict) else {}
    probability = _num(model.get("value"))
    result = row.get("result")
    hit = None
    if probability is not None and result in ("win", "loss"):
        hit = result == "win"
    provenance = {
        "mode": "historical_replay",
        "source_file": source_file,
        "source": projection.get("source"),
        "packet": (row.get("packet") or {}).get("source"),
        "forecast_at": forecast_at,
        "kickoff_at": kickoff,
        "actual_source": actual.get("source"),
        "player_match": row.get("player_match"),
        "label": row.get("label"),
    }
    if reasons:
        return {"accepted": False, "id": identity, "reasons": reasons, "market_raw": market_raw, "provenance": provenance}
    return {
        "accepted": True,
        "forecast": {
            "id": identity,
            "engine_id": _engine(projection, row.get("kind")),
            "market": market,
            "forecast_at": forecast_at,
            "kickoff_at": kickoff,
            "point": point,
            "samples": None,
            "interval": None,
            "probability": probability,
            "actual": observed,
            "hit": hit,
            "baseline_point": _num(projection.get("p50")),
            "player": row.get("player"),
            "game_id": row.get("game_id"),
            "provenance": provenance,
        },
    }


def load_grading(results_dir: Path) -> dict:
    accepted = []
    rejected = []
    files = 0
    for path in sorted(results_dir.glob("*.jsonl")):
        if path.name.endswith(".research.jsonl"):
            continue
        files += 1
        for line_no, line in enumerate(path.read_text().splitlines(), start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            adapted = adapt_grading_row(row, f"grading/results/{path.name}", line_no)
            if adapted["accepted"]:
                accepted.append(adapted["forecast"])
            else:
                rejected.append(adapted)
    deduped = []
    seen = set()
    duplicate_ids = []
    for row in accepted:
        key = (
            row["game_id"], row["player"], row["market"], row["engine_id"],
            row["forecast_at"], row["point"],
        )
        if key in seen:
            duplicate_ids.append(row["id"])
            continue
        seen.add(key)
        deduped.append(row)
    return {
        "files": files,
        "accepted": deduped,
        "rejected": rejected,
        "duplicate_ids": duplicate_ids,
    }


def adapt_snapshot(lock: dict, score: dict, path: str) -> list:
    locked = lock.get("locked_utc")
    kickoff = lock.get("kickoff_utc")
    final = score.get("final") or {}
    home = _num(final.get("home_score"))
    away = _num(final.get("away_score"))
    model = score.get("model") or {}
    base = {
        "engine_id": "snapshot_lock_possession",
        "forecast_at": locked,
        "kickoff_at": kickoff,
        "samples": None,
        "interval": None,
        "game_id": lock.get("game_id"),
        "provenance": {
            "mode": "historical_replay",
            "source": path,
            "code_commit": lock.get("code_commit"),
            "projection_ready": lock.get("projection_ready"),
            "research_only": lock.get("research_only"),
            "accepted_trials": (lock.get("sim") or {}).get("n"),
            "predictive_valid": None,
            "final_source": final.get("source"),
        },
    }
    rows = []
    if not isinstance(locked, str) or not isinstance(kickoff, str) or not is_pregame(locked, kickoff):
        return []
    if home is None or away is None:
        return []
    total = _num(model.get("mean_total"))
    margin = _num(model.get("mean_margin"))
    win = _num(model.get("p_home_win_ex_tie"))
    if total is not None:
        rows.append({**base, "id": f"{path}:total", "market": "team_total", "point": total, "actual": home + away, "probability": None, "hit": None})
    if margin is not None:
        rows.append({**base, "id": f"{path}:margin", "market": "team_margin", "point": margin, "actual": home - away, "probability": None, "hit": None})
    if win is not None and home != away:
        rows.append({**base, "id": f"{path}:home_win", "market": "home_win", "point": None, "actual": None, "probability": win, "hit": home > away})
    return rows


def load_snapshots(snapshot_root: Path) -> list:
    rows = []
    if not snapshot_root.exists():
        return rows
    for score_path in sorted(snapshot_root.glob("*/*/SCORE.json")):
        lock_path = score_path.parent / "LOCK.json"
        if not lock_path.exists():
            continue
        rows.extend(adapt_snapshot(json.loads(lock_path.read_text()), json.loads(score_path.read_text()), str(score_path.relative_to(snapshot_root.parent))))
    return rows


def summarize_points(rows: list) -> dict:
    by = {}
    markets = sorted({row["market"] for row in rows})
    for market in markets:
        group = [row for row in rows if row["market"] == market and row["point"] is not None and row["actual"] is not None]
        if not group:
            continue
        errors = [row["point"] - row["actual"] for row in group]
        baselines = [row for row in group if row.get("baseline_point") is not None]
        base_errors = [row["baseline_point"] - row["actual"] for row in baselines]
        engines = sorted({row["engine_id"] for row in group})
        by[market] = {
            "n": len(group),
            "engines": engines,
            "mae": mae(errors),
            "rmse": None if not errors else (sum(error * error for error in errors) / len(errors)) ** 0.5,
            "signed_bias": None if not errors else sum(errors) / len(errors),
            "crps": None,
            "interval_coverage": None,
            "baseline_p50_n": len(baselines),
            "baseline_p50_mae": mae(base_errors),
            "samples": "absent",
            "market_relative": None,
        }
    binary = [row for row in rows if row.get("probability") is not None and row.get("hit") is not None]
    return {
        "by_market": by,
        "brier_n": len(binary),
        "brier": None if not binary else sum(brier(row["probability"], row["hit"]) for row in binary) / len(binary),
        "log_loss": None,
        "calibration": None if len(binary) < 30 else "not_fit",
        "note": "CRPS is null because paired trial samples are not in the grading ledger. Log loss is null because player probabilities are the string unknown. No price was invented.",
    }


def week14_review(results_dir: Path) -> list:
    appearances = {name: [] for name in WEEK14}
    week14_files = sorted(path.name for path in results_dir.glob("2026_14*.jsonl") if not path.name.endswith(".research.jsonl"))
    for path in sorted(results_dir.glob("*.jsonl")):
        if path.name.endswith(".research.jsonl"):
            continue
        week = path.name.startswith("2026_14")
        seen = set()
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            player = row.get("player")
            for name, aliases in WEEK14.items():
                if player in aliases and (name, path.name) not in seen:
                    seen.add((name, path.name))
                    appearances[name].append({"file": path.name, "week14": week, "player_field": player, "player_match": row.get("player_match")})
    report = []
    for name, hits in appearances.items():
        this_week = [hit for hit in hits if hit["week14"]]
        report.append({
            "player": name,
            "graded": False,
            "week14_rows": len(this_week),
            "other_weeks": [hit for hit in hits if not hit["week14"]],
            "reason": "No 2026_14 grading file contains an authenticated forecast and result for this player." if not this_week else "Rows exist but were not converted into a mechanism grade.",
        })
    report.append({"week14_grading_files": week14_files, "mechanism_grades": 0})
    return report


def project_quarterback(inp: dict) -> dict:
    required = ("dropbacks", "attempts", "completion_rate", "sack_rate", "scramble_rate", "designed_rush_rate")
    missing = [key for key in required if inp.get(key) is None]
    if missing:
        return {"status": "incomplete", "mean": None, "missing": missing, "note": "A required quarterback input is missing. No season average was substituted."}
    return {
        "status": "projected",
        "mean": None,
        "attempts": inp["attempts"],
        "note": "The supplied attempt count is kept. Passing yards stay empty until an air-yards input is supplied.",
    }


def project_back(inp: dict) -> dict:
    required = ("team_rush_opportunities", "carry_share", "yards_per_carry", "route_participation", "targets_per_route", "yards_per_target")
    missing = [key for key in required if inp.get(key) is None]
    if missing:
        return {"status": "incomplete", "mean": None, "missing": missing, "note": "A required back input is missing. No season average was substituted."}
    carries = inp["team_rush_opportunities"] * inp["carry_share"]
    rush = carries * inp["yards_per_carry"]
    if inp.get("dropbacks") is None:
        return {"status": "incomplete", "mean": None, "rush_mean": rush, "missing": ["dropbacks"], "note": "Rushing mean can be formed. Receiving mean stays empty without dropbacks."}
    targets = inp["dropbacks"] * inp["route_participation"] * inp["targets_per_route"]
    return {"status": "projected", "mean": rush + targets * inp["yards_per_target"], "rush_mean": rush, "targets": targets, "note": "Combined mean uses supplied dropbacks. It is not a paired simulation distribution."}


def reliability_profile(series: dict) -> dict:
    needed = (
        "snaps", "routes", "target_shares", "carry_shares", "forecast_errors",
    )
    missing = [key for key in needed if not series.get(key)]
    if missing:
        return {"status": "incomplete", "missing": missing, "blacklist": False, "note": "Variability is not estimated from one game or from a missing series."}
    return {"status": "not_fit", "blacklist": False, "note": "Series were supplied, but partial pooling is not activated from this module."}


def learning_handoff(grade: dict) -> dict:
    required = ("game_id", "forecast_id", "classification", "actual", "provenance")
    missing = [key for key in required if grade.get(key) in (None, "")]
    return {
        "submitted": False,
        "lesson_id": None,
        "acknowledgment": None,
        "missing": missing,
        "payload": {key: grade.get(key) for key in (
            "game_id", "forecast_id", "classification", "mechanism", "actual",
            "settlement", "opportunity_error", "efficiency_error", "mechanism_grade",
            "diagnosis", "counterexample", "lesson", "provenance", "applies_when",
        )},
        "reason": "Not written to learning memory. append_lesson was not called. No lesson id was returned.",
    }


def registered_challengers() -> list:
    return [
        {
            "id": hypothesis,
            "evaluated": False,
            "recommendation": None,
            "rejection_reason": "not_executed",
            "reason": "The grading ledger has point baselines and team locks. It does not have the pregame feature series this hypothesis needs, so the holdout was not scored and cannot be reused later as if it had been.",
        }
        for hypothesis in CHALLENGE_HYPOTHESES
    ]
