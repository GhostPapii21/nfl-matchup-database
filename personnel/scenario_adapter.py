"""Convert a verified personnel snapshot to an opt-in engine scenario."""
from dataclasses import fields
from math import isfinite
from .ledger import PersonnelPlayer, Evidence, Conflict, PersonnelError, build_snapshot, _timestamp

def scenario_from_snapshot(document, scenario, teams, as_of, kickoff=None):
    if document.get("schema")!="nfl-personnel-snapshot/1":
        raise PersonnelError("unsupported personnel snapshot")
    if _timestamp(document["as_of"],"snapshot")>_timestamp(as_of,"run"):
        raise PersonnelError("snapshot after run cutoff")
    if kickoff and _timestamp(as_of,"run")>=_timestamp(kickoff,"kickoff"):
        raise PersonnelError("run is not pregame")
    players=[]
    for raw in document["players"]:
        row=dict(raw)
        row["evidence"]=tuple(Evidence(**e) for e in row.get("evidence",[]))
        row["conflicts"]=tuple(Conflict(**c) for c in row.get("conflicts",[]))
        players.append(PersonnelPlayer(**row))
    snap=build_snapshot(players,as_of=document["as_of"])
    if snap.fingerprint!=document.get("fingerprint") or dict(snap.player_fingerprints)!=document.get("player_fingerprints"):
        raise PersonnelError("snapshot fingerprint mismatch")
    rows={r["player_id"]:r for r in snap.players if r["team_id"] in teams}
    excluded={p for p,r in rows.items() if r["roster_status"] in {"ir","pup","suspended","released","other_reserve","practice_squad"} or r["game_day_inactive"] or r["game_designation"]=="out" or r["availability"]=="inactive"}
    s=dict(scenario or {})
    extra=set(s.get("exclude_add",[]))
    if extra-rows.keys():
        raise PersonnelError("unknown scenario exclusion")
    excluded|=extra
    for pid,w in s.get("workload",{}).items():
        if pid not in rows or pid in excluded:
            raise PersonnelError("workload player missing or excluded")
        if rows[pid]["roster_status"]!="active" or any(c["resolution"]=="unresolved" for c in rows[pid]["conflicts"]):
            raise PersonnelError("unverified workload eligibility")
        for k,v in w.items():
            if k not in {"carry","target","carry_share","target_share"} or not isinstance(v,(float,int)) or not isfinite(v) or v<0 or (k.endswith("_share") and v>1):
                raise PersonnelError("invalid workload input")
        if any(k in w and k+"_share" in w for k in ("carry","target")):
            raise PersonnelError("ambiguous workload")
    # Starter overrides must use the separate evidence-backed QB resolver.
    if s.get("starter_qbs") or s.get("starter_qb_ids"):
        raise PersonnelError("use structured QB resolver with ledger scenarios")
    s["exclude_add"]=sorted(excluded)
    s["ledger_fingerprint"]=snap.fingerprint
    s["ledger_as_of"]=snap.as_of
    s["evidence"]=list(s.get("evidence",[]))+[{"ledger_fingerprint":snap.fingerprint,"as_of":snap.as_of}]
    return s
