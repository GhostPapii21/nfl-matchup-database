"""Extract auditable research receipts from protected native simulation outputs."""
import argparse
import hashlib
import json
from pathlib import Path

PLAYERS = {"Mike Evans", "Deebo Samuel Sr.", "Keenan Allen", "George Kittle", "Christian McCaffrey"}
MARKETS = {"targets", "receptions", "rec_yds", "rec_td", "rush_yds", "rush_rec_yds"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(path, label, code_sha, scenario_path=None):
    d = json.loads(path.read_text())
    meta = d["meta"]
    cells = {}
    for row in d["records"] + d["residual_records"]:
        key = row["method"] + "/" + row["scenario"]
        info = {k: row.get(k) for k in ("trial_count", "seed", "input_hash", "source_cutoff",
                                         "execution_status", "raw_trials_generated", "scenario_acceptance_rate")}
        if key in cells and cells[key] != info:
            raise ValueError("inconsistent cell receipt " + key)
        cells[key] = info
    selected = []
    for row in d["records"] + d["residual_records"] + d.get("unconditional_records", []):
        if (row.get("player_name") in PLAYERS and row.get("market") in MARKETS
                and row.get("scenario") in ("competitive", "unconditional")):
            selected.append({k: row.get(k) for k in ("player_id", "player_name", "method", "scenario",
                                                     "market", "trial_count", "distribution")})
    receipt = meta["ghost6_recall"]
    return {
        "label": label, "native_code_sha": code_sha, "output_sha256": sha(path),
        "personnel_input_sha256": sha(scenario_path) if scenario_path else None,
        "personnel_input": json.loads(scenario_path.read_text()) if scenario_path else None,
        "engine": meta["engine"], "forecast_at": receipt["as_of"],
        "kickoff": receipt["kickoff"], "recall_id": receipt["receipt_id"],
        "recall_state": receipt["state"], "native_lessons": len(receipt["native_lessons"]),
        "external_research_lessons": len(receipt["external_lessons"]),
        "execution_class": meta["execution_class"], "projection_ready": meta["projection_ready"],
        "bias_mode": meta["bias_reweighting_mode"],
        "bias_refusal_reasons": meta["probability_calibration_gate"]["reasons"],
        "shared_intelligence_adjusted": meta["shared_intelligence"]["adjusted"],
        "lesson_draw": meta["lesson_draw"], "cells": cells,
        "selected_player_distributions": selected,
        "rejection_note": "Raw minus retained draws includes nonmatching and surplus draws. Invalid-draw counts are not separately reported.",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--scenarios", type=Path, required=True)
    p.add_argument("--scenario-inputs", type=Path, required=True)
    p.add_argument("--code-sha", required=True)
    p.add_argument("--schedule", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    filename = "2026_15_SF_LAC.sim_v7.json"
    runs = [summarize(a.baseline / filename, "board_baseline", a.code_sha)]
    for label in ("evans_limited", "evans_inactive", "samuel_limited", "samuel_inactive",
                  "both_limited", "both_inactive"):
        runs.append(summarize(a.scenarios / label / filename, label, a.code_sha, a.scenario_inputs / (label + ".json")))
    out = {"schema": "ghost6-sf-lac-native-run-audit/1", "schedule_capture_sha256": sha(a.schedule),
           "base_seed": 20261129, "required_trials_per_primary_cell": 100000,
           "scope": "Research only. Limited means hypothetical 0.5 workload multiplier, not medical evidence.",
           "runs": runs}
    a.out.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n")
