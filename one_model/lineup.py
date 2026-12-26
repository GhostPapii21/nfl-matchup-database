"""Who is playing: quarterback, who is out or unsettled, and whether the official inactives are in.

Also holds `saved()`, the one way the first parts of the run read a file that gets overwritten: the newest version made
before `ctx.as_of`, from the working copy or from git history.
"""
from __future__ import annotations

import json
from pathlib import Path

from one_model.contract import result, utc, who

AVAIL = "research/learning_state/availability/latest.json"
FROZEN = "research/learning_state/brain/frozen/{}.json"
PACKET = "pregame/packets/{}/packet.json"
SITTING = ("OUT", "SQUAD")
UNSETTLED = ("QUESTIONABLE", "CHECK", "DOUBTFUL")


def saved(ctx, rel, stamp=None):
    """(document, source) as it stood before `ctx.as_of`, or (None, reason). `stamp` names the document's own time field."""
    f, own = Path(ctx.root) / rel, lambda d: d.get(stamp) if stamp and isinstance(d, dict) else None
    if f.is_file() and stamp:
        d = json.loads(f.read_text())
        if own(d) and utc(own(d)) <= ctx.as_of:
            return d, {"path": rel, "made_at": utc(own(d)).isoformat()}
    from ghost6.core import ROOT as REPO
    if Path(ctx.root).resolve() != Path(REPO).resolve():
        return None, f"{rel} has no version made before {ctx.as_of:%Y-%m-%d %H:%MZ}"
    from ghost6.pit import pit_json
    d, p = pit_json(rel, ctx.as_of, time_fields=(stamp,) if stamp else ())
    if d is None:
        return None, f"{rel}: {p['reason']}"
    return d, {"path": rel, "made_at": utc(own(d) or p["committed_at"]).isoformat(), "commit": p["commit"][:10]}


def frozen(ctx):
    """The game's frozen projections, read only."""
    return saved(ctx, FROZEN.format(ctx.game_id), "made_at")


def packet(ctx):
    return saved(ctx, PACKET.format(ctx.game_id), "generated_utc")


def _report(p, team):
    """The league's injury report from the packet, for defenders and linemen the player pages do not cover."""
    return [r for r in ((p.get("teams") or {}).get(team, {}).get("injuries") or {}).get("official_report") or []]


def build(ctx):
    av, s1 = saved(ctx, AVAIL, "at")
    fz, s2 = frozen(ctx)
    pk, s3 = packet(ctx)
    missing = [s for d, s in ((av, s1), (fz, s2), (pk, s3)) if d is None]
    sources = [s for d, s in ((av, s1), (fz, s2), (pk, s3)) if d is not None]
    data = {"qb": {}, "out": [], "questionable": [], "depth": {}, "line_and_defense": [], "official_inactives": False, "notes": (fz or {}).get("notes", [])}
    players, summary = {}, []
    passers = {}
    for r in (fz or {}).get("players", []):
        if r["market"] == "pass_att":
            passers.setdefault(r["team"], []).append((r["projection"], r["player_id"], r["player"]))
    for t in (ctx.away, ctx.home):
        v = ((av or {}).get("teams") or {}).get(t)
        if av and not v:
            missing.append(f"{t} is not in the saved player status file")
        v = v or {"players": {}, "order": {}}
        # official inactives are named by the source that read them, never guessed from the clock
        if any("inactives:" in p["why"] for p in v["players"].values()):
            data["official_inactives"] = True
        for i, p in v["players"].items():
            row = {"team": t, "id": i, "name": p["player"], "pos": p["pos"], "status": p["status"], "why": p["why"]}
            if p["status"] in SITTING:
                data["out"].append(row)
            elif p["status"] in UNSETTLED:
                data["questionable"].append(row)
                players[who(t, p["player"])] = [{"says": "note", "kind": "status", "strength": .5, "text": f"{p['player']} is {p['status'].lower()}: {p['why']}"}]
        data["depth"][t] = {k: [{"id": i, "name": v["players"].get(i, {}).get("player", i)} for i in ids] for k, ids in v["order"].items()}
        used = max(passers.get(t, []), default=None)
        qb = v.get("qb") or next(iter(v["order"].get("qb") or []), None)
        name = v["players"].get(qb, {}).get("player") if qb else None
        if used and qb and used[1] != qb:
            missing.append(f"{t}: the projections use {used[2]} at quarterback but the status file says {name}. Run the projections again")
        if not qb and used:
            qb, name = used[1], used[2]
        if qb:
            data["qb"][t] = {"id": qb, "name": name}
            st = v["players"].get(qb, {}).get("status")
            summary.append(f"{t} quarterback: {name}" + (f", {st.lower()}" if st in UNSETTLED else "") + ".")
        else:
            missing.append(f"{t}: no quarterback is settled")
        gone = [p["name"] for p in data["out"] if p["team"] == t and p["status"] == "OUT"]
        ask = [p["name"] for p in data["questionable"] if p["team"] == t]
        summary.append(f"{t} out: {', '.join(gone) or 'no skill player listed'}" + (f". Unsettled: {', '.join(ask)}" if ask else ""))
        if pk:
            big = [r for r in _report(pk, t) if r.get("game_status") in ("Out", "Doubtful", "Questionable") and r["position"] not in ("QB", "RB", "FB", "WR", "TE", "K", "P", "LS")]
            data["line_and_defense"] += [{"team": t, "name": r["player"], "pos": r["position"], "status": r["game_status"].upper(), "starter": bool(r.get("starter"))} for r in big]
            s = [f"{r['player']} ({r['position']}, {r['game_status'].lower()})" for r in big if r.get("starter")]
            if s:
                summary.append(f"{t} starters on the line or defense listed: {', '.join(s)}.")
    left = (ctx.kickoff_utc - ctx.as_of).total_seconds() / 60
    if not data["official_inactives"]:
        summary.append("The official inactives are not in yet." if left > 90 else "The official inactives should be out but were not read, so check them before trusting a player.")
        if left <= 90:
            missing.append("official inactives")
    summary = [x.rstrip(".") + "." for x in summary]                    # a name may end in "Jr."
    return result("lineup", "MISSING" if not av and not fz else "PARTIAL" if missing else "OK", summary, players, data=data, sources=sources, missing=missing)
