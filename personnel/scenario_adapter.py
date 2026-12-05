"""Convert a hash-verified personnel snapshot to an opt-in research scenario.

An unavailable player and a player with zero opportunities of one kind are not
the same. A dual-zero row is an explicit scenario exclusion. Single-kind zero remains an exact constraint for the relevant opportunity kind.
"""
from collections.abc import Mapping
from math import isfinite

from .ledger import (
    Conflict, Evidence, PersonnelError, PersonnelPlayer,
    _digest, _timestamp, build_snapshot,
)


def snapshot_from_document(document):
    if not isinstance(document, Mapping) or document.get("schema") != "nfl-personnel-snapshot/1":
        raise PersonnelError("unsupported personnel snapshot")
    try:
        players = []
        for raw in document["players"]:
            row = dict(raw)
            row["evidence"] = tuple(Evidence(**e) for e in row.get("evidence", ()))
            row["conflicts"] = tuple(Conflict(**c) for c in row.get("conflicts", ()))
            players.append(PersonnelPlayer(**row))
        snap = build_snapshot(players, as_of=document["as_of"])
    except (TypeError, KeyError) as exc:
        raise PersonnelError("malformed personnel snapshot") from exc
    if snap.fingerprint != document.get("fingerprint") or dict(snap.player_fingerprints) != document.get("player_fingerprints"):
        raise PersonnelError("snapshot fingerprint mismatch")
    return snap


def scenario_from_snapshot(document, scenario, teams, as_of, kickoff=None):
    snap = snapshot_from_document(document)
    run_time = _timestamp(as_of, "run")
    if _timestamp(snap.as_of, "snapshot") > run_time:
        raise PersonnelError("snapshot after run cutoff")
    if kickoff and run_time >= _timestamp(kickoff, "kickoff"):
        raise PersonnelError("run is not pregame")
    teams = set(teams)
    rows = {r["player_id"]: r for r in snap.players if r["team_id"] in teams}
    if {r["team_id"] for r in rows.values()} != teams or len(teams) != 2:
        raise PersonnelError("snapshot must represent both scheduled teams")
    excluded = {p for p, r in rows.items()
                if r["roster_status"] in {"ir", "pup", "suspended", "released", "other_reserve", "practice_squad"}
                or r["game_day_inactive"] or r["game_designation"] == "out" or r["availability"] == "inactive"}
    s = dict(scenario or {})
    extra = set(s.get("exclude_add", ()))
    if extra - rows.keys():
        raise PersonnelError("unknown scenario exclusion")
    excluded |= extra
    workload = {}
    for pid, w in s.get("workload", {}).items():
        if pid not in rows or pid in excluded:
            raise PersonnelError("workload player missing or excluded")
        if rows[pid]["roster_status"] != "active" or any(c["resolution"] == "unresolved" for c in rows[pid]["conflicts"]):
            raise PersonnelError("unverified workload eligibility")
        if not isinstance(w, Mapping) or not w:
            raise PersonnelError("empty or malformed workload intervention")
        for k, v in w.items():
            if (k not in {"carry", "target", "carry_share", "target_share"} or isinstance(v, bool)
                    or not isinstance(v, (float, int)) or not isfinite(v) or v < 0
                    or (k.endswith("_share") and v > 1)):
                raise PersonnelError("invalid workload input")
        if any(k in w and k + "_share" in w for k in ("carry", "target")):
            raise PersonnelError("ambiguous workload")
        zeros = {k.removesuffix("_share") for k, v in w.items() if v == 0}
        if zeros == {"carry", "target"}:
            excluded.add(pid)
            continue
        workload[pid] = dict(sorted(w.items()))
    if s.get("starter_qbs") or s.get("starter_qb_ids"):
        raise PersonnelError("use structured QB resolver with ledger scenarios")
    returning = sorted(p for p, r in rows.items()
                       if p not in excluded and r["roster_status"] == "active"
                       and r["returning_from_injury"] is True
                       and not any(c["resolution"] == "unresolved" for c in r["conflicts"]))
    s["exclude_add"] = sorted(excluded)
    s["returning_add"] = returning
    s["workload"] = workload
    s["ledger_fingerprint"] = snap.fingerprint
    s["ledger_as_of"] = snap.as_of
    scenario_payload = {"schema": "nfl-personnel-scenario/1", "ledger_fingerprint": snap.fingerprint,
                        "ledger_as_of": snap.as_of, "run_as_of": run_time.isoformat(),
                        "teams": sorted(teams), "label": s.get("label"), "exclude_add": s["exclude_add"],
                        "returning_add": returning, "workload": workload}
    s["personnel_scenario_fingerprint"] = _digest(scenario_payload)
    s["evidence"] = list(s.get("evidence", ())) + [{"ledger_fingerprint": snap.fingerprint, "as_of": snap.as_of}]
    return s


def applied_personnel_receipt(game):
    """Bind a ledger scenario to the actual post-exclusion engine payload."""
    scen = game.get("personnel_scenario") or {}
    if not scen.get("ledger_fingerprint"):
        return {}
    payload = {
        "schema": "nfl-applied-personnel/1",
        "ledger_fingerprint": scen["ledger_fingerprint"],
        "ledger_as_of": scen["ledger_as_of"],
        "personnel_scenario_fingerprint": scen["personnel_scenario_fingerprint"],
        "exclude": sorted(set(game.get("exclude", ()))),
        "returning": sorted(set(game.get("returning", ()))),
        "workload": game.get("workload") or {},
    }
    return {
        "ledger_fingerprint": payload["ledger_fingerprint"],
        "ledger_as_of": payload["ledger_as_of"],
        "personnel_scenario_fingerprint": payload["personnel_scenario_fingerprint"],
        "applied_personnel_fingerprint": _digest(payload),
    }


def verified_frozen_personnel(game):
    """Check the person-ledger binding before running downstream engines."""
    try:
        expected = applied_personnel_receipt(game)
    except KeyError as exc:
        raise PersonnelError("ledger-derived frozen config lacks fingerprint fields") from exc
    if (game.get("personnel_receipt") or {}) != expected:
        raise PersonnelError("frozen personnel receipt does not match applied config")
    return expected
