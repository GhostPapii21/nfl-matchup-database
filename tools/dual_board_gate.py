"""Mandatory canonical dual-board generation and validation (research-only).

Artifacts are deterministic and verified against a fresh build from the exact
source board; a byte hash from the artifact's own receipt cannot attest data.
Independent spatial review and authoritative recall remain mandatory before
native execution; this module does not promote projection_ready.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = "ghost6-dual-board-receipt/1"
COMPONENTS = {
    "tactical_v5": ("tactical", "ghost6_tactical_intelligence_v5", "tactical_v5.html"),
    "rushing_v4": ("rushing", "ghost6_rushing_intelligence_v4", "rushing_v4.html"),
}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(doc):
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")

def utc(value):
    t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timestamp must be offset-aware")
    return t.astimezone(timezone.utc)

def _require(ok, reason):
    if not ok:
        raise ValueError(reason)

def _write_immutable(path, raw):
    """Atomic exclusive creation; identical repeat is idempotent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        _require(path.read_bytes() == raw, "IMMUTABLE_ARTIFACT_COLLISION:" + path.name)
        return
    # The enclosing run is not marked available until all bytes are reread.
    with path.open("xb") as f:
        f.write(raw)

def validate_payload(payload, board, raw, cutoff):
    """Identity, chronologies, and disclosed required missingness."""
    canonical(payload)  # no NaN or infinity
    game = board["game"]
    _require(payload["schema"] == "ghost6-dual-board-data/1", "PAYLOAD_SCHEMA")
    for field in ("game_id", "season", "week", "home", "away"):
        _require(payload[field] == game[field], "PAYLOAD_IDENTITY:" + field)
    teams = {game["home"], game["away"]}
    _require(len(teams) == 2 and set(payload["teams"]) == teams, "BOTH_TEAMS_REQUIRED")
    _require(payload["source"]["sha256"] == digest(raw), "BOARD_SOURCE_HASH")
    at = utc(cutoff)
    kickoff = utc(payload["kickoff_utc"])
    _require(at == utc(payload["evidence_cutoff_utc"]), "PAYLOAD_CUTOFF")
    _require(at < kickoff, "POST_KICKOFF_CUTOFF")
    _require(board.get("result") is None and game.get("result") is None, "POSTGAME_BOARD")
    observed = utc(payload["source"]["clock"])
    _require(observed == utc(board["board_built_utc"]), "BOARD_SOURCE_CLOCK")
    _require(observed <= at and utc(board["generated_utc"]) <= at, "FUTURE_BOARD_DATA")
    for name, source in board.get("sources", {}).items():
        if isinstance(source, dict) and source.get("retrieved_utc"):
            _require(utc(source["retrieved_utc"]) <= at, "FUTURE_SOURCE:" + name)
    issues = []
    if at - observed > timedelta(hours=48):
        issues.append("STALE_BOARD_SOURCE")
    _require(isinstance(payload["missing_data"], list), "MISSING_DATA_DISCLOSURE_REQUIRED")
    for missing in payload["missing_data"]:
        _require(isinstance(missing, dict) and isinstance(missing.get("required"), bool)
                 and missing.get("field") and missing.get("reason"), "INVALID_MISSING_DATA_DISCLOSURE")
        if missing["required"]:
            issues.append("REQUIRED_DATA_MISSING:" + str(missing.get("team")) + ":" + missing["field"])
    decisions = payload["qb_decisions"]
    _require(set(decisions) == teams, "QB_DECISIONS_REQUIRED")
    for team, decision in decisions.items():
        if (decision.get("status") != "confirmed" or not
                re.fullmatch(r"\d{2}-\d{7}", str(decision.get("player_id","")))):
            issues.append("UNRESOLVED_QB:" + team)
        elif decision["player_id"] not in payload["teams"][team].get("players", {}):
            issues.append("QB_PLAYER_CENSUS_MISMATCH:" + team)
    return issues

def validate_artifacts(root, payload, renderer, receipt, source_raw):
    """Verify bytes independently from the provided receipt and exact renderer."""
    root = Path(root)
    _require(receipt.get("schema") == SCHEMA and receipt.get("game_id") == payload["game_id"],
             "RECEIPT_IDENTITY")
    _require(receipt.get("board_sha256") == digest(source_raw), "RECEIPT_SOURCE_HASH")
    expected = {"payload": ("payload.json", canonical(payload))}
    for key, (kind, component, filename) in COMPONENTS.items():
        html = renderer(payload, kind)
        _require(isinstance(html, str) and component in html and payload["game_id"] in html,
                 "RENDERER_COMPONENT_OR_GAME_ID:" + key)
        _require(digest(canonical(payload)) in html, "RENDERER_PAYLOAD_BINDING:" + key)
        expected[key] = (filename, html.encode())
    for key, (filename, raw) in expected.items():
        entry = receipt["artifacts"][key]
        _require(entry["path"] == filename and entry["sha256"] == digest(raw), "ARTIFACT_RECEIPT:" + key)
        if key in COMPONENTS:
            _require(entry.get("renderer_id") == COMPONENTS[key][1], "RENDERER_VERSION:" + key)
        _require(not (root / filename).is_symlink(), "ARTIFACT_SYMLINK:" + key)
        _require((root / filename).read_bytes() == raw, "ARTIFACT_CONTENT:" + key)
    return True

def native_inputs(board, payload, repo, cutoff):
    """Native engine must consume the same verified QB and roster as the renderer."""
    from tools.dual_board_data import name_match
    if repo is None: raise ValueError("NATIVE_REPO_REQUIRED")
    for team, decision in payload['qb_decisions'].items():
        side=next((x for x in board['sides'].values() if x.get('offense')==team),None)
        rows=(side or {}).get('quarterbacks',[])
        named=(board['game'].get('listed_qbs') or {}).get(team)
        ids={r.get('player_id') for r in rows if name_match(r.get('player'),named)}
        _require(ids=={decision.get('player_id')},'NATIVE_QB_BOARD_CONFLICT:'+team)
    src=board['sources']['rosters']; root=Path(repo).resolve(); matches=[]
    for p in (root/'data/historical/nflverse').glob('roster_weekly_*.provenance.json'):
        try:
            doc=json.loads(p.read_bytes()); path=(root/doc['file']).resolve()
            if doc['sha256']==src['sha256'] and doc['source_url']==src['url'] and utc(doc['pulled_utc'])<=utc(src['retrieved_utc'])<=utc(cutoff) and path.is_relative_to(root/'data/historical/nflverse') and path.is_file() and digest(path.read_bytes())==src['sha256']:
                matches.append(path.relative_to(root).as_posix())
        except (OSError,TypeError,ValueError,KeyError): continue
    _require(len(set(matches))==1,'NATIVE_ROSTER_SNAPSHOT_NOT_PINNED')
    return {'roster_snapshot':matches[0],'sha256':src['sha256']}

def prepare(game, output_root, *, as_of=None, repo=None, spatial_entry=None, index_errors=(),
            builder=None, renderer=None, review_kwargs=None):
    """Generate both reusable boards and a fail-closed per-game receipt."""
    gid = game["game_id"]
    receipt = {"schema": SCHEMA, "game_id": gid, "renderer_ready": False,
               "data_complete": False, "research_complete": False, "simulation_ready": False,
               "production_certified": False, "artifacts": {}, "issues": []}
    root = Path(output_root) / gid
    try:
        if builder is None:
            from tools.dual_board_data import build_payload as builder
        if renderer is None:
            from tools import ghost6_dual_board_render as canonical_renderer
            renderer=canonical_renderer.render
            receipt["renderer_source_sha256"]=digest(Path(canonical_renderer.__file__).read_bytes())
        board_raw = Path(game["path"]).read_bytes()
        board = json.loads(board_raw)
        _require(board["game"]["game_id"] == gid, "SOURCE_GAME_MISMATCH")
        # Default to actual wall clock; no post-kickoff prospective generation.
        cutoff = as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        receipt["forecast_at"] = cutoff
        receipt["board_sha256"] = digest(board_raw)
        payload = builder(game["path"], cutoff=cutoff, **(review_kwargs or {}))
        data_issues = validate_payload(payload, board, board_raw, cutoff)
        receipt["issues"] += data_issues
        if payload.get("free_evidence"):  # reported beside the strict gate, never counted by it
            receipt["free_evidence_certification"] = payload["free_evidence"]
        # Render partial evidence with its explicit missing labels, but do not
        # confuse renderability with evidence completeness.
        files = {"payload": ("payload.json", canonical(payload), None)}
        for key, (kind, component, filename) in COMPONENTS.items():
            files[key] = (filename, renderer(payload, kind).encode(), component)
        for key, (filename, raw, component) in files.items():
            _write_immutable(root / filename, raw)
            receipt["artifacts"][key] = {"path": filename, "sha256": digest(raw)}
            if component:
                receipt["artifacts"][key]["renderer_id"] = component
        validate_artifacts(root, payload, renderer, receipt, board_raw)
        receipt["renderer_ready"] = True
        receipt["data_complete"] = not data_issues
        try:
            from tools.spatial_v4_gate import audit
            reviewed = audit(board, board_raw, spatial_entry, as_of=cutoff,
                             index_errors=index_errors, repo=repo)
            receipt["spatial_review"] = reviewed
            if not reviewed["evidence_verified"]:
                receipt["issues"] += reviewed["missing"]
        except ImportError:
            reviewed = {"evidence_verified": False}
            receipt["issues"].append("INDEPENDENT_SPATIAL_VALIDATOR_UNAVAILABLE")
        try:
            from engines.sim_v7.lesson_gate import receipt_for_board, require_game_recall, validate_operational_board
            rc, when, kickoff = receipt_for_board(gid, board, cutoff, repo=repo)
            validate_operational_board(board, repo=repo, game_id=gid,
                                       forecast_at=when, kickoff=kickoff, require_official=True)
            require_game_recall(rc, game_id=gid, forecast_at=when, kickoff=kickoff)
            _require(utc(kickoff) == utc(payload["kickoff_utc"]), "OFFICIAL_KICKOFF_MISMATCH")
            raw = canonical(rc)
            _write_immutable(root / "recall.json", raw)
            receipt["artifacts"]["recall"] = {"path": "recall.json", "sha256": digest(raw)}
            receipt["recall_verified"] = True
        except (ValueError, TypeError, KeyError, OSError, ImportError) as e:
            receipt["recall_verified"] = False
            receipt["issues"].append("RECALL_OR_OFFICIAL_SCHEDULE:" + str(e))
        receipt["research_complete"] = (receipt["renderer_ready"] and receipt["data_complete"]
                                      and reviewed["evidence_verified"] and receipt["recall_verified"])
        receipt["simulation_ready"] = False
        if receipt['research_complete']:
            try:
                receipt['native_inputs']=native_inputs(board,payload,repo,cutoff)
                receipt['simulation_ready']=True
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
                receipt['issues'].append('NATIVE_INPUTS:'+str(e))
    except (ValueError, TypeError, KeyError, OSError, ImportError, AttributeError) as e:
        receipt["issues"].append("DUAL_BOARD_INCOMPLETE:" + str(e))
    receipt["artifact_dir"] = str(root)
    try:
        _write_immutable(root / "receipt.json", canonical(receipt))
    except (ValueError, OSError) as e:
        receipt["issues"].append(str(e))
        receipt["simulation_ready"] = receipt["research_complete"] = receipt["renderer_ready"] = False
    return receipt

def native_acceptance(game, entry, receipt):
    if not receipt["simulation_ready"]:
        return {"executed": bool(entry), "accepted": False, "issues": ["DUAL_BOARD_NOT_READY"]}
    try:
        from tools.spatial_v4_gate import audit_native
        return audit_native(game["board"], dict(entry, expected_board_sha256=receipt["board_sha256"])
                            if entry else None, receipt["forecast_at"])
    except ImportError:
        return {"executed": bool(entry), "accepted": False, "issues": ["NATIVE_ACCEPTANCE_VALIDATOR_UNAVAILABLE"]}

