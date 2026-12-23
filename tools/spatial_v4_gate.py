"""Release review for full-game spatial evidence, never a projection model.

The CLI accepts a reviewed index digest separately, then binds each artifact and
source payload to that immutable index. Byte integrity does not itself establish
a source's authority: the reviewer must independently authorize the index.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from engines.spatial.zones import RUSH_LANES, ZONES


IDS = re.compile(r"\d{2}-\d{7}")
GAME = re.compile(r"20\d\d_\d\d_[A-Z]{2,3}_[A-Z]{2,3}")
DIGEST = re.compile(r"[0-9a-f]{64}")
PASS_STATS = ("attempts", "targets", "receptions", "yards")
RUSH_STATS = ("carries", "yards")
ROLES = {"QB", "RB", "FB", "WR", "TE"}
METHODS = ("mc", "gr", "bias")
CELLS = ("favorite_controls", "competitive", "underdog_chases", "residual")
WINDOWS = {"season", "last10", "last5"}


def ensure(flag, code):
    if not flag:
        raise ValueError(code)


def utc(val):
    t = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
    ensure(t.utcoffset() is not None, "TIMESTAMP_MUST_BE_OFFSET_AWARE")
    return t.astimezone(timezone.utc)


def file_bytes(root, path, sha):
    root = Path(root).resolve()
    target = (root / path).resolve()
    ensure(target.is_relative_to(root), "PATH_OUTSIDE_EVIDENCE_BUNDLE")
    ensure(DIGEST.fullmatch(str(sha)), "BAD_SOURCE_DIGEST")
    ensure(target.stat().st_size <= 20_000_000, "EVIDENCE_BYTE_BUDGET")
    raw = target.read_bytes()
    ensure(hmac.compare_digest(hashlib.sha256(raw).hexdigest(), sha), "SOURCE_BYTES_CHANGED")
    return raw


def _finite(v):
    if isinstance(v, dict):
        return all(_finite(x) for x in v.values())
    if isinstance(v, list):
        return all(_finite(x) for x in v)
    return not isinstance(v, float) or math.isfinite(v)


def load_index(path, sha):
    if not path or not sha:
        return {}, ["INDEPENDENT_SPATIAL_INDEX_AND_DIGEST_REQUIRED"]
    p = Path(path).resolve()
    try:
        doc = json.loads(file_bytes(p.parent, p.name, sha))
        ensure(doc["schema"] == "ghost6-reviewed-spatial-index/1", "WRONG_SPATIAL_INDEX_SCHEMA")
        entries = {}
        for gid, row in doc["games"].items():
            ensure(GAME.fullmatch(gid), "BAD_INDEX_GAME_ID")
            entries[gid] = (p.parent, row)
        return entries, []
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:
        return {}, [f"INVALID_REVIEWED_SPATIAL_INDEX: {e}"]


def _source(s, root, at):
    link = urlsplit(s["url"])
    ensure(link.scheme == "https" and link.hostname and not link.username and not link.password, "SOURCE_URL")
    ensure(s["publisher"].strip(), "SOURCE_PUBLISHER_REQUIRED")
    published, observed = utc(s["published_at"]), utc(s["observed_at"])
    ensure(published <= observed <= at, "FUTURE_OR_INVERTED_SOURCE_CLOCK")
    ensure(utc(s["window_end"]) <= published, "SOURCE_WINDOW_AFTER_PUBLICATION")
    file_bytes(root, s["path"], s["sha256"])
    return observed


def _verified_charting(refs, root, key, player_id, gid, zone=None, shell=None):
    ensure(key in refs and refs[key].get("kind") == "verified_play_charting",
           "MEASURED_ASSIGNMENT_REQUIRES_CHARTING_SOURCE")
    r=refs[key]
    d=json.loads(file_bytes(root,r["path"],r["sha256"]))
    ensure(d.get("schema")=="ghost6-verified-play-charting/1" and
           any(row.get("player_id")==player_id and
               (zone is None or row.get("zone")==zone) and
               (shell is None or row.get("shell")==shell) and
               row.get("game_id") != gid and GAME.fullmatch(str(row.get("game_id",""))) and
               re.fullmatch(r"[0-9]+",str(row.get("play_id","")))
               for row in d.get("observations",[])), "MEASURED_ASSIGNMENT_NOT_FOUND_IN_CHARTING")


def _maps(m, keys, stats, refs, root, at, gid, map_key):
    ensure(set(m["cells"]) == set(keys) and "UNK" in m["cells"], "WRONG_ZONE_OR_LANE_TAXONOMY")
    ensure(m["windows"] and WINDOWS.issubset(m["windows"]), "REQUIRED_WINDOWS_MISSING")
    for name in WINDOWS:
        w=m["windows"][name]
        ensure(w["game_ids"] and len(set(w["game_ids"]))==len(w["game_ids"]) and
               all(GAME.fullmatch(g) and g!=gid for g in w["game_ids"]) and
               len(w["game_ids"]) <= {"season":18,"last10":10,"last5":5}[name] and
               type(w["sample_count"]) is int and w["sample_count"]>=0, "MAP_WINDOW_CENSUS_OR_DENOMINATOR")
    ensure(m["source_ref"] in refs and m["official_total_source"] in refs, "MAP_PROVENANCE_REQUIRED")
    data_ref=refs[m["source_ref"]]
    ensure(at-utc(data_ref["window_end"]) <= timedelta(days=21), "STALE_MAP_DATA")
    total_ref=refs[m["official_total_source"]]
    totals=json.loads(file_bytes(root,total_ref["path"],total_ref["sha256"]))
    ensure(totals["game_id"]==gid and totals["official_totals_by_map"][map_key]==m["official_totals"],
           "OFFICIAL_TOTAL_ATTESTATION_MISMATCH")
    for zone,cell in m["cells"].items():
        for stat in stats:
            ensure(type(cell[stat]) is int, "COUNTS_OR_YARDS_MUST_BE_INTEGRAL")
            ensure(stat == "yards" or cell[stat] >= 0, "NEGATIVE_COUNT")
        if stats == PASS_STATS:
            ensure(cell["receptions"] <= cell["targets"] <= cell["attempts"], "PASS_ACCOUNTING")
        if "assignment" in cell:
            a = cell["assignment"]
            ensure(a in {"verified_charting", "schematic", "unknown"}, "BAD_ASSIGNMENT_CLASS")
            ensure(a == "verified_charting" or cell.get("defender_id") is None, "UNVERIFIED_ASSIGNMENT_AS_DATA")
            if a == "verified_charting":
                ensure(IDS.fullmatch(str(cell.get("defender_id",""))), "INVALID_TRACKED_DEFENDER_ID")
                _verified_charting(refs,root,cell.get("charting_source"),cell["defender_id"],gid,zone=zone)
    for stat in stats:
        ensure(sum(c[stat] for c in m["cells"].values()) == m["official_totals"][stat], "OFFICIAL_TOTAL_MISMATCH")


def audit(board, board_bytes, entry, *, as_of, index_errors=(), repo=None):
    """Validate genuine payload, not the presence of a boolean or a report."""
    result = {"complete": False, "data_collected": bool(board), "research_only": True,
              "research_visualization_available": any(x.get("visual") for x in board.get("sides", {}).values()),
              "evidence_verified": False, "status": "INCOMPLETE", "missing": list(index_errors),
              "projection_ready": False}
    if not entry:
        result["missing"].append("NO_REVIEWED_SPATIAL_GAME_ARTIFACT")
        return result
    root, row = entry
    try:
        game = board["game"]
        gid = game["game_id"]
        teams = {game["away"], game["home"]}
        from engines.sim_v7.lesson_gate import kickoff_of, validate_operational_board
        kickoff = utc(kickoff_of(board, repo=repo, game_id=gid, forecast_at=as_of))
        if repo is not None:
            validate_operational_board(board, repo=repo, game_id=gid, forecast_at=as_of,
                                       kickoff=kickoff.isoformat(), require_official=True)
        at = utc(as_of)
        ensure(at < kickoff and utc(board["board_built_utc"]) <= at and board.get("result") is None,
               "PREGAME_CLOCK_OR_BOARD_RESULT")
        ensure(row["board_sha256"] == hashlib.sha256(board_bytes).hexdigest(), "BOARD_HASH_MISMATCH")
        raw = file_bytes(root, row["path"], row["sha256"])
        d = json.loads(raw)
        ensure(d["schema"] == "ghost6-spatial-evidence/4" and _finite(d), "SCHEMA_OR_NONFINITE")
        ensure(d["game_id"] == gid and utc(d["kickoff_utc"]) == kickoff and utc(d["forecast_utc"]) == at,
               "GAME_OR_FORECAST_CLOCK_MISMATCH")
        ensure(set(d["sides"]) == teams and len(teams) == 2, "BOTH_MATCHUP_DIRECTIONS_REQUIRED")
        refs = d["sources"]
        ensure(refs, "NO_SOURCE_PROVENANCE")
        starts = {k: _source(ref, root, at) for k, ref in refs.items()}
        ensure(d["recall_source"] in refs, "NO_MANDATORY_RECALL_SOURCE")
        rc_ref = refs[d["recall_source"]]
        rc = json.loads(file_bytes(root, rc_ref["path"], rc_ref["sha256"]))
        from ghost6.core import content_hash
        ensure(rc.get("receipt_id")==content_hash({k:v for k,v in rc.items() if k!="receipt_id"}),
               "RECALL_CONTENT_HASH_MISMATCH")
        ensure(all(utc(x["available_at"])<at for x in rc["native_lessons"]+rc["external_lessons"]),
               "RECALL_EVIDENCE_AFTER_CUTOFF")
        ensure(rc.get("game_id") == gid and utc(rc["as_of"]) == at and utc(rc["kickoff"]) == kickoff and
               rc.get("state") in {"READY", "RESEARCH_ONLY"} and not rc.get("blockers") and
               rc.get("silent_bypass") is False, "MANDATORY_RECALL_INVALID")
        for team, side in d["sides"].items():
            ensure(side["offense"] == team and side["defense"] == next(iter(teams - {team})), "OPPONENT_ID_MISMATCH")
            active = side["active_offense"]
            ensure(all(IDS.fullmatch(pid) and role in ROLES for pid, role in active.items()), "PLAYER_ID_OR_POSITION")
            ensure(len(active) >= 4 and side["qb_id"] in active and active[side["qb_id"]] == "QB", "PLAYER_CENSUS_OR_QB_ID")
            ref = side["roster_source"]
            ensure(ref in refs and at-starts[ref] <= timedelta(hours=48), "STALE_OR_MISSING_ROSTER")
            attested = json.loads(file_bytes(root, refs[ref]["path"], refs[ref]["sha256"]))
            ensure(attested["game_id"] == gid and attested["teams"][team]["active_offense"] == active and
                   attested["teams"][team]["qb_id"] == side["qb_id"], "CENSUS_ATTESTATION_MISMATCH")
            ensure(side["qb_map"]["player_id"] == side["qb_id"] and side["qb_map"]["scope"] == "individual_qb", "NOT_INDIVIDUAL_QB_DATA")
            ensure(set(side["receivers"]) == {pid for pid,role in active.items() if role != "QB"}, "RECEIVER_CENSUS_GAP")
            ensure(set(side["rushers"]) == {pid for pid,role in active.items() if role in {"RB", "FB"}} | {side["qb_id"]}, "RUSHER_CENSUS_GAP")
            for label, m in [("defense_pass",side["defense_pass"]), ("qb_map",side["qb_map"]),
                             *((f"receivers:{pid}",m) for pid,m in side["receivers"].items())]:
                _maps(m, ZONES, PASS_STATS, refs, root, at, gid, f"{team}:{label}")
            for label, m in [("defense_rush",side["defense_rush"]),
                             *((f"rushers:{pid}",m) for pid,m in side["rushers"].items())]:
                _maps(m, RUSH_LANES, RUSH_STATS, refs, root, at, gid, f"{team}:{label}")
            for key in ("receivers", "rushers"):
                ensure(all(m["player_id"] == pid for pid,m in side[key].items()), "PLAYER_MAP_ID_MISMATCH")
            ensure(set(side["positional_allowance"]) == {"WR","TE","RB","RB_RUSH"}, "POSITIONAL_ALLOWANCE_INCOMPLETE")
            for role, summary in side["positional_allowance"].items():
                ensure(summary["source_ref"] in refs and type(summary["games"]) is int and
                       summary["games"]>0, "POSITIONAL_DENOMINATOR_OR_SOURCE")
                for metric in (("carries","yards","explosives","touchdowns") if role=="RB_RUSH" else
                               ("targets","receptions","yards","air_yards","yac","touchdowns")):
                    v=summary[metric]
                    ensure((v is None and summary.get("missing_reason")) or
                           (type(v) is int and (metric in {"yards","air_yards","yac"} or v>=0)),
                           "POSITIONAL_ALLOWANCE_MISSING_FIELDS")
            ensure(set(side["compatibility"]) == set(ZONES), "COMPATIBILITY_ZONE_GAP")
            for z,c in side["compatibility"].items():
                ensure(c["qb_attempts"]==side["qb_map"]["cells"][z]["attempts"] and
                       c["defense_attempts"]==side["defense_pass"]["cells"][z]["attempts"] and
                       c["effect_class"] in {"descriptive","unavailable"} and
                       c.get("production_weight",0)==0, "COMPATIBILITY_NOT_BOUND_TO_MAPS")
            for key, split in side["role_and_injury_splits"].items():
                ensure(split["status"] in {"verified","no_applicable_change","unknown"} and
                       split.get("source_ref") in refs and split.get("detail"), "INVALID_SPLIT_STATUS_OR_SOURCE")
            ensure({"starter_backup","injury_return"}.issubset(side["role_and_injury_splits"]), "ROLE_OR_INJURY_SPLIT_MISSING")
            ensure(side["defender_overlays"] and all(IDS.fullmatch(x["player_id"]) and
                   isinstance(x["name"],str) and x["name"].strip() and x["shell"] in
                   {"Cover 0","Cover 1","Cover 2","Cover 3","Cover 4","Cover 6","other","unknown"} and
                   x["source_ref"] in refs and x["evidence_class"] in {"schematic","verified_alignment","verified_assignment","unknown"} and
                   (x["evidence_class"] not in {"verified_alignment","verified_assignment"} or
                    x.get("charting_source") in refs) for x in side["defender_overlays"]), "DEFENDER_ATTRIBUTION")
            for x in side["defender_overlays"]:
                if x["evidence_class"] in {"verified_alignment","verified_assignment"}:
                    _verified_charting(refs,root,x["charting_source"],x["player_id"],gid,shell=x["shell"])
        result.update(complete=True, evidence_verified=True, status="EVIDENCE_VERIFIED")
    except (OSError, KeyError, TypeError, ValueError, AttributeError, OverflowError, StopIteration) as e:
        result["missing"].append(f"SPATIAL_EVIDENCE_INVALID: {e}")
    return result


def audit_native(board, entry, as_of, n_required=100_000):
    """Check saved method/cell records and recall; never infer success from exit 0."""
    if not entry:
        return {"executed":False,"accepted":False,"issues":["NO_NATIVE_SIM_ARTIFACT"]}
    try:
        d=entry["doc"]; gid=board["game"]["game_id"]; meta=d["meta"]
        ensure(meta["game"]["game_id"]==gid, "SIM_GAME_ID_MISMATCH")
        ensure(entry.get("expected_board_sha256") and
               meta["game"]["board_sha256"]==entry["expected_board_sha256"],
               "SIM_BOARD_HASH_MISMATCH")
        ensure((meta.get("lesson_recall") or {}).get("silent_bypass") is False and
               utc(meta["lesson_recall"]["forecast_at"])==utc(as_of), "SIM_LESSON_RECALL_INVALID")
        ensure((meta["game"].get("roster_input") or {}).get("mode")=="BOARD_HASH_VERIFIED_SNAPSHOT",
               "SIM_ROSTER_NOT_HASH_BOUND")
        rc=meta["ghost6_recall"]
        ensure(rc["game_id"]==gid and rc.get("silent_bypass") is False and not rc.get("blockers") and
               utc(rc["as_of"])==utc(as_of) and utc(rc["kickoff"])==utc(board["weather"]["kickoff_utc"]),
               "SIM_RECALL_MISSING_OR_MISMATCHED")
        ensure(meta["probability_calibration_gate"]["eligible"] is True, "BIAS_CALIBRATION_INELIGIBLE")
        rows=(d.get("records") or [])+(d.get("residual_records") or [])
        for method in METHODS:
            for cell in CELLS:
                rs=[r for r in rows if r["method"]==method and r["scenario"]==cell]
                ensure(rs and all(r["game_id"]==gid and r["trial_count"]==n_required and
                       r["execution_status"]=="OK" and isinstance(r["distribution"],dict) and _finite(r["distribution"])
                       for r in rs), f"SIM_CELL_NOT_ACCEPTED:{method}:{cell}")
                ensure({"pass_yds","rush_yds","rec_yds","receptions","rush_rec_yds","anytime_td"} <=
                       {r["market"] for r in rs}, f"SIM_MARKETS_INCOMPLETE:{method}:{cell}")
        return {"executed":True,"accepted":True,"issues":[]}
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as e:
        return {"executed":True,"accepted":False,"issues":[str(e)]}
