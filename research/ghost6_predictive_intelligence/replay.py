"""Replay committed grading rows and snapshot locks. Writes a report. Does not score fixtures."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from adapters import load_grading, load_snapshots, registered_challengers, summarize_points, week14_review
from decision import score_forecasts

ROOT = Path(__file__).resolve().parents[2]


def _round(value):
    if value is None:
        return None
    return round(float(value), 4)


def _pack(summary: dict) -> dict:
    packed = {}
    for market, row in summary["by_market"].items():
        packed[market] = {key: _round(row[key]) if key in {"mae", "rmse", "signed_bias", "baseline_p50_mae"} else row[key] for key in row}
    return {
        "by_market": packed,
        "brier_n": summary["brier_n"],
        "brier": _round(summary["brier"]),
        "log_loss": summary["log_loss"],
        "calibration": summary["calibration"],
        "note": summary["note"],
    }


def build_report(root: Path = ROOT) -> dict:
    grading = load_grading(root / "grading" / "results")
    forecasts = []
    for row in grading["accepted"]:
        forecasts.append({
            "id": row["id"],
            "engine_id": row["engine_id"],
            "market": row["market"],
            "forecast_at": row["forecast_at"],
            "kickoff_at": row["kickoff_at"],
            "point": row["point"],
            "samples": None,
            "interval": None,
            "probability": row["probability"],
            "actual": row["actual"],
            "hit": row["hit"],
            "baseline_point": None,
        })
    contract = score_forecasts(forecasts)
    rejection_reasons = Counter()
    for row in grading["rejected"]:
        for reason in row["reasons"]:
            rejection_reasons[reason] += 1
    engines = Counter(row["engine_id"] for row in grading["accepted"])
    snapshots = load_snapshots(root / "snapshots")
    return {
        "schema": "ghost6-historical-replay/1",
        "mode": "historical_replay",
        "authenticated_current_research": False,
        "fixture_rows_scored": 0,
        "grading_files": grading["files"],
        "rows_rejected": len(grading["rejected"]),
        "rejection_reasons": dict(rejection_reasons),
        "duplicate_forecasts_withheld": len(grading["duplicate_ids"]),
        "rows_scored": len(grading["accepted"]),
        "engines": dict(engines),
        "decision_contract_score": {
            "kept": len(contract["kept_ids"]),
            "rejected_post_kickoff": contract["rejected_post_kickoff_ids"],
            "by_market": {
                market: {key: _round(row[key]) if isinstance(row[key], float) else row[key] for key, row_value in row.items()}
                for market, row in contract["by_market"].items()
            },
        },
        "player_points": _pack(summarize_points(grading["accepted"])),
        "snapshot_locks": _pack(summarize_points(snapshots)),
        "snapshot_rows": len(snapshots),
        "snapshot_note": "Accepted trial count does not certify predictive validity. projection_ready on these locks is false.",
        "week14": week14_review(root / "grading" / "results"),
        "strong_read_validation": {
            "ran": False,
            "reason": "Grading rows do not carry mechanism, opportunity, memory-recall, or simulation-family gates. classify() was not run, and no class was assigned.",
        },
        "challengers": registered_challengers(),
        "learning": {
            "submitted": 0,
            "lesson_ids": [],
            "reason": "append_lesson was not called. No native acknowledgment exists.",
        },
        "production_ready": False,
    }


def main():
    report = build_report()
    out = Path(__file__).resolve().parent / "reports" / "historical_replay.json"
    out.parent.mkdir(exist_ok=True)
    # The contract score embeds every market including empty ones. Floats are already rounded.
    out.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({
        "rows_scored": report["rows_scored"],
        "rows_rejected": report["rows_rejected"],
        "duplicates": report["duplicate_forecasts_withheld"],
        "engines": report["engines"],
        "player_markets": {key: value["n"] for key, value in report["player_points"]["by_market"].items()},
        "snapshot_rows": report["snapshot_rows"],
        "week14_files": report["week14"][-1],
    }, indent=1))


if __name__ == "__main__":
    main()
