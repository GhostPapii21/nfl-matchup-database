"""Read-only Ghost6 evidence display. Missing evidence never promotes a game."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

METHODS = ("sim_v7", "spatial", "dooe")
BOOKS = ("fanduel", "draftkings", "betmgm", "pinnacle")
MARKETS = (
    "passing_yards", "receiving_yards", "receptions", "rushing_yards",
    "rush_rec_yards", "q2_moneyline", "q2_spread",
    "h1_moneyline", "spread", "total", "alt_spread", "alt_total",
)
GAME = re.compile(r"\d{4}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}")
SHA = re.compile(r"[0-9a-f]{64}")


def _object(value):
    return value if isinstance(value, dict) else {}


def _stamp(value):
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.utcoffset() is not None else None
    except ValueError:
        return None


def _json(path):
    try:
        return _object(json.loads(path.read_bytes()))
    except (OSError, ValueError, UnicodeError):
        return {}


def _verified_file(root, stage):
    rel = stage.get("path")
    sha = stage.get("sha256")
    if not isinstance(rel, str) or not isinstance(sha, str) or not SHA.fullmatch(sha):
        return None
    try:
        target = (root / rel).resolve()
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            return None
        with target.open("rb") as stream:
            return target if hashlib.file_digest(stream, "sha256").hexdigest() == sha else None
    except (OSError, ValueError, RuntimeError):
        return None


def _status(ok, partial=False):
    return "VERIFIED" if ok else ("PARTIAL" if partial else "MISSING")


def load(game_id, evidence_root=None):
    configured = os.environ.get("GHOST6_OPERATIONAL_EVIDENCE_DIR")
    root = Path(evidence_root or configured or "dashboard/operational_evidence")
    if not isinstance(game_id, str) or not GAME.fullmatch(game_id):
        raise ValueError("noncanonical game_id")
    game_root = root / game_id
    native = _json(game_root / "native_receipt.json")
    market = _json(game_root / "market_audit.json")
    intel = _json(game_root / "intelligence_receipt.json")
    if native.get("game_id") != game_id or native.get("schema") != "nfl-week15-native-orchestration/1":
        native = {}
    if market.get("game_id") != game_id or market.get("schema") != "nfl-market-coverage-audit/1":
        market = {}
    if intel.get("game_id") != game_id:
        intel = {}
    return summarize(game_id, game_root, native, market, intel)


def summarize(game_id, game_root, native, market, intel):
    kickoff = _stamp(native.get("kickoff_utc"))
    forecast = _stamp(native.get("forecast_at"))
    finished = _stamp(native.get("run_completed_utc"))
    pregame = bool(forecast and finished and kickoff and forecast <= finished < kickoff
                   and native.get("completed_before_kickoff") is True)
    board_hash = native.get("board_sha256")
    if not isinstance(board_hash, str) or not SHA.fullmatch(board_hash):
        pregame = False
    stages = _object(native.get("stages"))
    methods = {}
    for name in METHODS:
        stage = _object(stages.get(name))
        claimed = stage.get("status")
        path = stage.get("path")
        scope = isinstance(path, str) and Path(path).parts[:1] == (game_id,)
        candidate = _verified_file(game_root.parent, stage) if scope else None
        if candidate and not candidate.is_relative_to(game_root.resolve()):
            candidate = None
        methods[name] = {
            "status": _status(bool(pregame and claimed in ("OK", "EXECUTED") and candidate), bool(stage)),
            "reported_status": claimed if isinstance(claimed, str) else None,
        }
    executed = all(x["status"] == "VERIFIED" for x in methods.values())
    # The native validator certifies scenario counts and conservation. A smoke
    # receipt can verify execution, but cannot satisfy the acceptance field.
    recall_ids = [_object(stages.get(m)).get("recall_id") for m in METHODS]
    independent = _object(native.get("ghost6_recall"))
    recall_path = independent.get("path")
    scoped = isinstance(recall_path, str) and Path(recall_path).parts[:1] == (game_id,)
    actual_recall = _verified_file(game_root.parent, independent) if scoped else None
    standalone = bool(pregame and actual_recall and actual_recall.is_relative_to(game_root.resolve())
                      and independent.get("status") == "VERIFIED" and independent.get("game_id") == game_id)
    any_recall = bool(independent) or any(isinstance(i, str) and i for i in recall_ids)
    recall_verified = bool((standalone and not independent.get("blockers") and not independent.get("degraded"))
                           or (executed and all(isinstance(i, str) and i for i in recall_ids)
                               and len(set(recall_ids)) == 1
                               and all(_object(stages.get(m)).get("recall_verified") is True for m in METHODS)))
    receipt = _object(native.get("sim_v7_acceptance"))
    cells = receipt.get("primary_cells")
    expected = {(m, s) for m in ("mc", "gr", "bias")
                for s in ("favorite_controls", "competitive", "underdog_chases")}
    counts_ok = (isinstance(cells, list) and len(cells) == len(expected)
                 and all(isinstance(c, dict) and isinstance(c.get("method"), str)
                         and isinstance(c.get("scenario"), str)
                         and type(c.get("trial_count")) is int and c["trial_count"] == 100_000
                         and c.get("status") == "OK" for c in cells)
                 and {(c["method"], c["scenario"]) for c in cells} == expected)
    accepted = (executed and recall_verified and counts_ok
                and type(native.get("trials_requested")) is int and native["trials_requested"] == 100_000
                and native.get("accepted") is True)
    status_by_market = {}
    raw_books = _object(market.get("books"))
    observed = _stamp(market.get("retrieved_utc"))
    evaluated = _stamp(market.get("as_of_utc"))
    authenticated = bool(observed and evaluated and observed <= evaluated
                         and market.get("matched_event_kickoff") is True
                         and market.get("source_bytes_independently_verified") is True)
    for m in MARKETS:
        status_by_market[m] = {}
        for b in BOOKS:
            evidence = _object(_object(raw_books.get(b)).get(m))
            if m in ("alt_spread", "alt_total") and not evidence:
                base = _object(_object(raw_books.get(b)).get(m.removeprefix("alt_")))
                evidence = {
                    "labeled_rows": base.get("explicit_alternate_paired_rungs"),
                    "strict_rows": base.get("explicit_alternate_strict_paired_rungs"),
                    "strict_paired_rungs": base.get("explicit_alternate_strict_paired_rungs"),
                }
            strict, paired, labeled = (evidence.get(k) for k in ("strict_rows", "strict_paired_rungs", "labeled_rows"))
            status_by_market[m][b] = {
                "collected": type(labeled) is int and labeled > 0,
                "freshness_verified": authenticated and type(strict) is int and strict > 0,
                "exact_pair_verified": authenticated and type(paired) is int and paired > 0,
            }
    labels = [b for bm in status_by_market.values() for b in bm.values()]
    any_quote = any(b["collected"] for b in labels)
    any_strict = any(b["freshness_verified"] for b in labels)
    freshness = all(b["freshness_verified"] for b in labels)
    # Exact row/line evidence is necessary, not sufficient: audited coverage
    # must also certify requested rungs or explicitly report missing ones.
    market_complete = all(b["exact_pair_verified"] for b in labels) and market.get("coverage_completed") is True
    stamp = _stamp(intel.get("as_of_utc"))
    intel_kickoff = _stamp(intel.get("kickoff_utc"))
    intel_artifact = _verified_file(game_root, intel)
    payload = _json(intel_artifact) if intel_artifact else {}
    intelligence = bool(payload.get("game_id") == game_id and stamp and intel_kickoff and stamp < intel_kickoff
                        and (not kickoff or kickoff == intel_kickoff)
                        and intel.get("research_only") is True and intel_artifact)
    status = {
        "data_collected": _status(intelligence and any_quote, intelligence or any_quote),
        "data_freshness_verified": _status(freshness, any_strict or any_quote),
        "learning_recall_completed": _status(recall_verified, any_recall),
        "three_simulations_executed": _status(executed, any(bool(stages.get(k)) for k in METHODS)),
        "simulation_acceptance_passed": _status(accepted, executed),
        "market_coverage_completed": _status(market_complete, any_quote),
        "intelligence_inputs": _status(intelligence, bool(intel)),
    }
    return {"schema": "ghost6-operational-board/1", "game_id": game_id,
            "statuses": status, "missing_evidence": [k for k, v in status.items() if v != "VERIFIED"],
            "simulation_methods": methods, "markets": status_by_market,
            "recall_evidence": {
                "receipt_verified": standalone,
                "state": independent.get("state") if standalone else None,
                "degraded": independent.get("degraded", []) if standalone else [],
            },
            "research_only": True, "projection_ready": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", required=True)
    parser.add_argument("--evidence-dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(load(args.game, args.evidence_dir), sort_keys=True, allow_nan=False))
