"""The plug-in file: how a person or an AI changes who is on the map and adds its own reads. Format in AI_GUIDE.md.

Every name is checked against that team's current roster. A wrong name, team or spot stops the build instead of being drawn.
"""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

import pandas as pd

OFFENSE = {"X": {"WR"}, "Z": {"WR"}, "SLOT": {"WR"}, "TE1": {"TE"}, "TE2": {"TE"}, "TE3": {"TE"}, "RB1": {"RB"}, "RB2": {"RB"},
           "FB": {"FB", "RB", "TE"}, "QB": {"QB"}}
DEF_POS = {"DL", "LB", "DB", "DE", "DT", "NT", "CB", "S", "SS", "FS", "ILB", "OLB", "MLB", "EDGE"}


class PlugError(ValueError):
    pass


def load(path: Path | None) -> dict:
    return json.loads(path.read_text()) if path else {}


def norm(name: str) -> str:
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", name.lower())
    return re.sub(r"[^a-z]", "", n)


def _find(roster: pd.DataFrame, team: str, name: str) -> tuple[str, str, str]:
    r = roster[roster.team == team]
    if r.empty:
        raise PlugError(f"unknown team {team!r}")
    hit = r[r.full_name.map(norm) == norm(name)]
    if len(hit) == 1:
        h = hit.iloc[0]
        return h.gsis_id, h.full_name, h.position
    near = difflib.get_close_matches(name, list(r.full_name), n=3, cutoff=0.5)
    raise PlugError(f"{name!r} is not {'one clear player' if len(hit) else 'on the'} {team} roster; close names: {near}")


def _keys(d: dict, allowed: set, where: str) -> None:
    extra = set(d) - allowed
    if extra:
        raise PlugError(f"{where}: unknown field {sorted(extra)}; allowed {sorted(allowed)}")


def resolve(plug: dict, roster: pd.DataFrame) -> dict:
    _keys(plug, {"as_of", "source", "teams", "reads"}, "plug file")
    teams = plug.get("teams") or {}
    if teams and not (plug.get("as_of") and plug.get("source")):
        raise PlugError("lineup changes need as_of (when) and source (where the depth chart or injury news came from)")
    o = {"as_of": plug.get("as_of"), "source": plug.get("source"), "reads": plug.get("reads") or [], "changes": [],
         "out": set(), "in": set(), "offense": {}, "defense": {}, "roster": roster}
    for t, c in teams.items():
        _keys(c, {"out", "offense", "defense"}, f"teams.{t}")
        for n in c.get("out", []):
            pid, full, _ = _find(roster, t, n)
            o["out"].add(pid)
            o["changes"].append(f"{t}: {full} out")
        for side in ("offense", "defense"):
            used = set()
            for spot, n in (c.get(side) or {}).items():
                pid, full, pos = _find(roster, t, n)
                if side == "offense" and spot not in OFFENSE:
                    raise PlugError(f"{t} offense has no spot {spot!r}; use {list(OFFENSE)}")
                if pos not in (OFFENSE[spot] if side == "offense" else DEF_POS):
                    raise PlugError(f"{full} is listed at {pos}, which does not fit {t} {side} {spot}")
                if pid in o["out"] or pid in used:
                    raise PlugError(f"{full} is {'also marked out' if pid in o['out'] else 'in two spots'} for {t}")
                used.add(pid)
                o["in"].add(pid)
                o[side].setdefault(t, {})[spot] = (pid, full)
                o["changes"].append(f"{t}: {full} at {spot}")
    return o


def apply_out(depth: pd.DataFrame, plug: dict) -> pd.DataFrame:
    return depth[~depth.gsis_id.isin(plug["out"])]


def attach_reads(plug: dict, offenses: dict, defenses: dict) -> dict:
    """{"DEF|OFF": {breakout: {key, why}, edge: {key, why}, note}} with each player tied to his spot on the map."""
    out = {}
    for r in plug["reads"]:
        _keys(r, {"defense", "offense", "breakout", "edge", "note"}, "reads")
        d, o = r.get("defense"), r.get("offense")
        if d not in defenses or o not in offenses or d == o:
            raise PlugError(f"a read needs two different teams, got defense {d!r} and offense {o!r}")
        x = {"note": r["note"]} if r.get("note") else {}
        for k in ("breakout", "edge"):
            if not r.get(k):
                continue
            _keys(r[k], {"player", "why"}, f"reads {d} vs {o} {k}")
            if not r[k].get("why"):
                raise PlugError(f"the {k} read on {r[k].get('player')!r} needs a why")
            pid, full, _ = _find(plug["roster"], o, r[k]["player"])
            key = next((s for s, p in offenses[o]["players"].items() if p["pid"] == pid and p["pos"] in ("WR", "TE", "RB")), None)
            if key is None:
                raise PlugError(f"{full} is not in the {o} lineup on the map (out, or too deep); add them under teams.{o}.offense")
            x[k] = {"key": key, "why": r[k]["why"]}
        out[f"{d}|{o}"] = x
    return out
