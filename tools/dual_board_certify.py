"""Two-stage data-completeness certificate for the dual boards.

PROVISIONAL  before the official inactives: causal maps, this week's injury report, a depth
             chart and a corroborated starting quarterback for both teams.
FINAL        PROVISIONAL plus verified official inactives, inside the last two hours.
BLOCKED      anything else, with the reasons.

This certifies data, not predictions or bets. The strict dual-board gate is a separate,
unchanged test and nothing here can satisfy it.

    python -m tools.dual_board_certify --season 2026 --week 16 --cutoff 2026-12-23T22:30:00Z \\
        --inputs research/dual_boards/evidence/2026_week16/inputs --out research/dual_boards/evidence/2026_week16
"""
from __future__ import annotations

import argparse
import gzip
import json
from datetime import timedelta
from pathlib import Path

from tools import dual_board_evidence as E
from tools import dual_board_evidence_verify as V

SCHEMA = "ghost6-free-evidence-certificate/1"
SCOPE = "Data completeness only. This does not certify a prediction, a price or a bet."
REPO = Path(__file__).resolve().parents[1]
QB_OK = {"expected_corroborated", "officially_announced"}


def decide(bundle, check):
    """(stage, blockers, reasons it is not final, warnings)"""
    block, warn = ["VERIFIER:" + f for f in check["failures"]], []
    if bundle["depth_chart"]["status"] != "PRESENT":
        block.append("DEPTH_CHART_MISSING_OR_STALE")
    if bundle["official_totals"]["status"] != "RECONCILED":
        block.append("OFFICIAL_TOTALS_NOT_RECONCILED")
    for team, t in sorted(bundle["teams"].items()):
        qb, inj = t["quarterback"], t["injury_report"]
        if qb["status"] not in QB_OK:
            block.append(f"QB_CONFLICT:{team}")
        else:
            sample = t["maps"]["qb_pass"][qb["player_id"]]["sample"]
            if sample < 50:
                warn.append(f"QB_SMALL_SAMPLE:{team}:{sample}")
            if qb["conditional_announcement"]:
                warn.append("QB_ANNOUNCEMENT_CONDITIONAL:" + team)
            if str(qb["health"].get("game_status")).lower() == "questionable" or str(qb["health"].get("espn")).lower() == "questionable":
                warn.append("QB_QUESTIONABLE:" + team)
        if inj["status"] != "OFFICIAL_WEEK_REPORT_PRESENT":
            block.append("INJURY_REPORT_NOT_YET_PUBLISHED:" + team)
        elif not inj["game_statuses_published"]:
            warn.append("PRACTICE_REPORT_ONLY:" + team)
        if inj["source_disagreements"]:
            warn.append(f"INJURY_SOURCES_DISAGREE:{team}:{len(inj['source_disagreements'])}")
    if not bundle["sources"]["roster"]["matches_board"]:
        warn.append("ROSTER_SNAPSHOT_DIFFERS_FROM_BOARD")
    if block:
        return "BLOCKED", block, [], warn
    if check["inactives_failures"] is None:
        return "PROVISIONAL", [], ["OFFICIAL_INACTIVES_NOT_AVAILABLE_YET"], warn
    if check["inactives_failures"]:
        return "PROVISIONAL", [], check["inactives_failures"], warn
    return "FINAL", [], [], warn


def newest_inactives(folder, gid, cutoff):
    """Latest file retrieved by the cutoff. Later files are ignored, not peeked at."""
    best = None
    for f in sorted(Path(folder, gid).glob("inactives_*.json")) if folder else []:
        try:
            if E.utc(json.loads(f.read_bytes())["retrieved_utc"]) <= cutoff:
                best = f
        except (KeyError, ValueError, OSError):
            continue
    return best


def certify_game(repo, board_path, cutoff, inputs, inactives_dir=None):
    at = E.utc(cutoff)
    gid = json.loads(Path(board_path).read_bytes())["game"]["game_id"]
    cert = {"schema": SCHEMA, "game_id": gid, "cutoff_utc": at.isoformat(), "scope": SCOPE, "projection_ready": False,
            "strict_gate_unchanged": True}
    try:
        bundle = E.build_bundle(repo, board_path, cutoff, inputs)
    except (KeyError, TypeError, ValueError, OSError) as e:
        return None, cert | {"stage": "BLOCKED", "blockers": [f"EVIDENCE_BUILD:{e}"], "not_final_because": [], "warnings": []}
    listed = newest_inactives(inactives_dir, gid, at)
    check = V.verify(repo, board_path, bundle, cutoff, inputs, inactives_file=listed)
    stage, block, not_final, warn = decide(bundle, check)
    return bundle, cert | {
        "stage": stage, "blockers": block, "not_final_because": not_final, "warnings": warn, "verifier": check,
        "bundle_sha256": bundle["content_sha256"], "board_sha256": bundle["board_sha256"], "kickoff_utc": bundle["kickoff_utc"],
        "expires_utc": min(at + timedelta(hours=24), E.utc(bundle["kickoff_utc"])).isoformat(),
        "inactives_file": None if listed is None else {"name": listed.name, "sha256": E.digest(listed.read_bytes())},
        "unavailable": sorted(bundle["free_data_gaps"])}


def load_certificate(folder, *, game_id, board_sha256, at):
    """Used by the board builder. Raises unless the certificate matches this board and is current."""
    root = Path(folder, game_id)
    cert = json.loads((root / "certificate.json").read_bytes())
    bundle = json.loads(gzip.decompress((root / "bundle.json.gz").read_bytes()))
    body = {k: v for k, v in bundle.items() if k != "content_sha256"}
    if not (cert["schema"] == SCHEMA and cert["stage"] in ("PROVISIONAL", "FINAL") and cert["verifier"]["ok"]
            and cert["game_id"] == bundle["game_id"] == game_id and cert["board_sha256"] == bundle["board_sha256"] == board_sha256
            and cert["bundle_sha256"] == bundle["content_sha256"] == E.digest(E.canonical(body))
            and E.utc(cert["cutoff_utc"]) <= at < E.utc(cert["expires_utc"])):
        raise ValueError("FREE_EVIDENCE_CERTIFICATE_INVALID_OR_EXPIRED")
    return {k: cert[k] for k in ("stage", "bundle_sha256", "cutoff_utc", "expires_utc", "warnings", "not_final_because", "scope", "unavailable")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--cutoff", required=True, help="UTC time; nothing seen later is used")
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--inactives-dir", default=str(REPO / "phase15/inactives"))
    a = ap.parse_args(argv)
    out, games = Path(a.out), []
    for board in sorted((REPO / "dashboard/data").glob(f"{a.season}_{a.week:02d}_*.json")):
        bundle, cert = certify_game(REPO, board, a.cutoff, a.inputs, a.inactives_dir)
        d = out / "games" / cert["game_id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "certificate.json").write_text(json.dumps(cert, indent=1, sort_keys=True) + "\n")
        (d / "bundle.json.gz").unlink(missing_ok=True)
        if bundle:
            (d / "bundle.json.gz").write_bytes(gzip.compress(E.canonical(bundle), mtime=0))
        games.append({k: cert[k] for k in ("game_id", "stage", "blockers", "not_final_because", "warnings")})
        print(cert["game_id"], cert["stage"], "; ".join(cert["blockers"] or cert["not_final_because"]))
    strict = REPO / f"research/dual_boards/interactive/{a.season}_week{a.week:02d}/manifest.json"
    old = json.loads(strict.read_bytes())["games"] if strict.is_file() else []
    count = lambda s: sum(g["stage"] == s for g in games)
    summary = {"schema": "ghost6-free-evidence-summary/1", "season": a.season, "week": a.week, "cutoff_utc": E.utc(a.cutoff).isoformat(), "scope": SCOPE,
               "strict_gate": {"complete": sum(bool(g["data_complete"]) for g in old), "games": len(old), "changed_by_this_tool": False},
               "certificates": {"provisional": count("PROVISIONAL"), "final": count("FINAL"), "blocked": count("BLOCKED"), "games": len(games)},
               "games": games, "projection_ready": False}
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary["certificates"]))
    return 0 if games and not count("BLOCKED") else 4


if __name__ == "__main__":
    raise SystemExit(main())
