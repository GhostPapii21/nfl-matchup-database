"""Build QB-specific, pre-Week-13 target/response diagnostics for one scenario.

This is descriptive support data, not a projection modifier. nflverse QB hits
are only recorded-contact proxies, and FTN blitzers/read_thrown are not true
pressure or coverage assignments. Only the provenance-verified 2026 PBP/FTN
files are used; the unverified 2025 PBP fixture is intentionally excluded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from engines import input_manifest as IM
from engines.sim_v7 import cli, data as D
from engines.sim_v7 import ftn_blitz_target_profiles as FTN
from engines.sim_v7 import qb_disruption_targets as QD


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _verified_local_ftn(root: Path, year: int) -> tuple[pd.DataFrame, dict]:
    rel = Path(f"data/historical/nflverse/charting/ftn_charting_{year}.parquet")
    prov_path = rel.with_suffix(".provenance.json")
    data_path, provenance_path = root / rel, root / prov_path
    provenance = json.loads(provenance_path.read_text())
    actual_sha = _sha(data_path)
    if actual_sha != provenance.get("sha256"):
        raise ValueError(f"FTN {year} local checksum differs from provenance")
    frame = pd.read_parquet(data_path)
    required = {"nflverse_game_id", "nflverse_play_id", "n_blitzers", "read_thrown",
                "date_pulled", "season", "week"}
    if not required.issubset(frame.columns) or set(frame.season.dropna().astype(int)) != {year}:
        raise ValueError(f"FTN {year} schema or season validation failed")
    receipt = {"url": provenance.get("source_url"), "sha256": actual_sha,
               "rows": len(frame), "max_week_file": int(frame.week.max()),
               "latest_source_pulled_utc": provenance.get("pulled_utc"),
               "retrieved_utc": provenance.get("pulled_utc"),
               "license": provenance.get("publisher"),
               "local_path": str(rel)}
    return frame, receipt


def build(scenario_file: str, output: str, root: str | None = None) -> dict:
    repo = Path(root or D.REPO).resolve()
    source = Path(scenario_file)
    scenario = json.loads(source.read_text())
    if scenario.get("schema") != "simv7-qb-scenario-run/1":
        raise ValueError("unsupported QB scenario manifest")
    replay = IM.ReplayInputs(f"QB scenario {scenario.get('scenario_id')}", str(scenario["source_cutoff"]),
                             IM.find_roster((scenario.get("roster_snapshot") or {}).get("sha256")))
    cfg, board = cli.game_config(scenario["game_id"], as_of=scenario["as_of"],
                                 qb_scenario_file=str(source), replay=replay)
    board["game"]["listed_qbs"] = cfg["starter_qbs"]
    game = board["game"]
    week = int(game["week"])
    season = int(game["season"])

    pbp_rel = Path(D.PBP_FILES[season])
    pbp_path = repo / pbp_rel
    pbp_columns = set(pd.read_parquet(pbp_path, engine="pyarrow").columns)
    needed_pbp = sorted((set(FTN.COLS) | set(QD.PBP_FIELDS)) - {"season"})
    pbp = pd.read_parquet(pbp_path, columns=[c for c in needed_pbp if c in pbp_columns])
    if "season" not in pbp:
        pbp.insert(0, "season", season)
    required_pbp = set(FTN.COLS) | set(QD.PBP_FIELDS)
    if not required_pbp.issubset(pbp.columns):
        raise ValueError(f"2026 PBP schema missing required fields: {sorted(required_pbp-set(pbp.columns))}")
    pbp_hash = _sha(pbp_path)
    pbp_prov_path = pbp_path.with_suffix(".provenance.json")
    pbp_provenance = json.loads(pbp_prov_path.read_text()) if pbp_prov_path.exists() else {}
    if pbp_provenance.get("sha256") and pbp_provenance["sha256"] != pbp_hash:
        raise ValueError("2026 PBP checksum differs from provenance")
    ftn, ftn_receipt = _verified_local_ftn(repo, season)
    ftn = ftn[ftn.week < week].copy()
    p = pbp[pbp.week < week].copy()

    profiles = {}
    for team, player_id in cfg["starter_qb_ids"].items():
        name = cfg["starter_qb_names"][team]
        token = QD.qb_pbp_name(name)
        response = QD.summarize(p, token, team, season, week) if token else {
            "quality_gate": "NAME_NOT_MAPPED_NO_PROFILE", "dropbacks": 0, "states": {}}
        blitz = FTN.assess(p, ftn, name, team, season, week)
        profiles[team] = {"player_id": player_id, "player_name": name,
                          "resolution": cfg["qb_resolution"][team],
                          "qb_hit_contact_profile": response,
                          "ftn_blitz_checkdown_profile": blitz}

    result = {
        "schema": "simv7-qb-scenario-profiles/1",
        "game_id": scenario["game_id"], "scenario_id": scenario["scenario_id"],
        "as_of": scenario["as_of"], "source_cutoff_first_excluded": scenario["source_cutoff"],
        "input_manifest_sha256": _sha(source), "game_board_sha256": cfg["board_sha256"],
        "qb_resolution_fingerprint": cfg["qb_resolution_fingerprint"],
        "injury_uncertainty": cfg["qb_injury_uncertainty"],
        "season_week_exclusive": week,
        "sources": [{"url": pbp_provenance.get("source_url"), "local_path": str(pbp_rel),
                     "retrieved_utc": pbp_provenance.get("pulled_utc"), "sha256": pbp_hash},
                    ftn_receipt],
        "quarterbacks": profiles,
        "limitations": [
            "qb_hit is recorded-contact evidence, not all pressure; contact can occur after the throw.",
            "FTN n_blitzers is blitz evidence, not pressure origin or blocker-rusher matchup.",
            "FTN read_thrown CHK is a charted checkdown label; no coverage assignment is supplied.",
            "Only 2026 current-season evidence through Week 12 is included; conditional QB branches are not weighted.",
            "No injury or active-status probability is assigned; see injury_uncertainty separately.",
        ],
    }
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario-file", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    result = build(a.scenario_file, a.output, a.root)
    print(json.dumps({"scenario_id": result["scenario_id"], "game_id": result["game_id"],
                      "output": a.output, "qbs": {k: v["player_id"] for k, v in result["quarterbacks"].items()},
                      "source_hashes": [s.get("sha256") for s in result["sources"]]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
