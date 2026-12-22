"""Finished games drawn on the same map: who lined up, what each zone gave up that day, and what the charting adds.

postgame.py does the numbers; this puts each game into the shape the page already draws (lineups, zones, picks).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import model as M
from . import plug as P
from . import postgame as PG


def _depths(work: Path) -> dict:
    """{team: [(when posted, that chart)]}, oldest first."""
    d = pd.read_parquet(work / "depth.parquet")
    d = d[d.pos_grp.str.contains("Base") | (d.pos_grp == "3WR 1TE")].sort_values(["pos_grp", "pos_abb", "pos_rank"])
    out: dict[str, list] = {}
    for (t, dt), x in d.groupby(["team", "dt"]):
        out.setdefault(t, []).append((dt, x))
    return out


def _as_of(depth: dict, team: str, kickoff: str) -> pd.DataFrame:
    """The last chart posted before kickoff day ended, so a later promotion cannot appear in an old game."""
    return [x for dt, x in depth[team] if dt[:10] <= kickoff][-1]


def _zones(q: pd.DataFrame, S: dict, all_zones: dict) -> dict:
    out = {"ALL": {z: [v["yds"], v["rec"], v["tgt"], v["exp"], v["heat"]] for z, v in all_zones.items()}}
    for pos in M.POS:
        x = q[q.pos == pos].groupby("zone").agg(y=("yds", "sum"), r=("complete_pass", "sum"), t=("yds", "size"))
        lg = S["lg_pos"][pos]
        out[pos] = {z: [int(x.y.get(z, 0)), int(x.r.get(z, 0)), int(x.t.get(z, 0)), None,
                        round(float((x.y.get(z, 0) + S["floor"]) / (lg[z] + S["floor"])), 2)] for z in M.ZONES}
    return out


def page_side(r: dict, S: dict, prior: dict | None, depth: dict, jersey: dict, packages: dict) -> dict:
    from .build import defense_side, offense_side
    gid, d, o = r["game_id"], r["def"], r["off"]
    q = S["by"]["q"].get((gid, d), S["q"].iloc[:0])
    played = lambda t, c: set(S["by"]["snaps"].get((gid, t), S["snaps"].iloc[:0]).query(f"{c} > 0").pfr_player_id.map(S["pfr_to_gsis"]).dropna())
    pf = S["by"]["pfr"].get((gid, d), S["pfr"].iloc[:0])
    ds = pf.assign(gsis_id=pf.pfr_player_id.map(S["pfr_to_gsis"])).dropna(subset=["gsis_id"]).fillna(
        {"def_targets": 0, "def_completions_allowed": 0, "def_yards_allowed": 0, "def_receiving_td_allowed": 0}).groupby("gsis_id").agg(
        tgt=("def_targets", "sum"), rec=("def_completions_allowed", "sum"), yds=("def_yards_allowed", "sum"), td=("def_receiving_td_allowed", "sum"))
    ds["g"], ds["share"] = 1, ds.yds / max(1, ds.yds.sum())
    dep, on = depth[d], played(d, "defense_snaps")
    sn = S["by"]["snaps"].get((gid, d), S["snaps"].iloc[:0]).sort_values("defense_snaps", ascending=False)
    spare = [(S["pfr_to_gsis"][x.pfr_player_id], x.player, x.position) for x in sn.itertuples() if x.defense_snaps > 0 and x.pfr_player_id in S["pfr_to_gsis"]]
    try:
        D = defense_side(d, dep[dep.gsis_id.isin(on)], jersey, ds, {}, chart=dep, spare=spare)
    except (P.PlugError, IndexError):                # snap counts not posted yet, or a thin position: show the chart as listed
        D = defense_side(d, dep, jersey, ds, {})
    L = {k: {x: p[x] for x in ("name", "short", "pos", "no", "tgt", "rec", "yds", "td") if x in p} for k, p in D["players"].items()}
    worst = max(L.values(), key=lambda p: p.get("yds", 0))
    if worst.get("yds", 0) > 0:
        worst["star"] = True
    rec = prior["rec"] if prior else S["rec_all"]
    dep, on = depth[o], played(o, "offense_snaps")
    O = offense_side(o, dep[dep.gsis_id.isin(on)] if on else dep, jersey, rec, packages, {})
    act = {x["pid"]: x for x in r["rec"]}
    key, OL = {}, {}
    for k, p in O["players"].items():
        a = act.get(p["pid"], {})
        key[p["pid"]] = k
        OL[k] = {**{x: p[x] for x in ("name", "short", "pos", "no")}, **({x: a.get(x, 0) for x in ("tgt", "rec", "yds", "td")} if p["pos"] in M.POS else {}),
                 **{x: a[x] for x in ("base", "sep", "cush", "left", "zone") if a.get(x) is not None}}
        if "zone" in OL[k]:
            OL[k]["zone"] = M.ZONES.index(OL[k]["zone"])
    by = q.groupby("pos").agg(y=("yds", "sum"), r=("complete_pass", "sum"))
    return {"front": D["front"], "D": L, "O": OL, "pk": O["packages"], "z": _zones(q, S, r["zones"]),
            "pos": {p: [int(by.y.get(p, 0)), int(by.r.get(p, 0))] for p in M.POS},
            "picks": {k: {**{x: v[x] for x in ("name", "base", "yds", "mult", "beat", "big")}, "key": key.get(v["pid"])} for k, v in r["picks"].items()},
            "find": [[f["seen_in"], f["text"]] for f in r["findings"]],
            "miss": [n for n, ok in (("FTN charting", r["charted"]), ("Next Gen Stats", r["ngs"]), ("defender charting", r["pfr"]), ("snap counts, so no graded picks", r["snaps"])) if not ok]}


def past(work: Path, season: int, S: dict, records: list[dict], sched: pd.DataFrame) -> list[dict]:
    """Every finished game, newest first: {id, week, date, away, home, score, sides: {defense: page side}}."""
    pers = json.loads((work / "personnel.json").read_text())["teams"]
    jersey = {k: int(v) for k, v in zip(S["roster"].gsis_id, S["roster"].jersey_number) if pd.notna(v)}
    S["lg_pos"] = {p: (x.groupby("zone").yds.sum() / S["by_games"]).reindex(M.ZONES, fill_value=0.0) for p, x in S["q"][S["q"].pos.notna()].groupby("pos")}
    S["rec_all"] = M.receivers(S["q"], S["osnaps"])
    dep, day = _depths(work), dict(zip(sched.game_id, sched.gameday))

    def week(w: int) -> dict:
        games: dict[str, dict] = {}
        for r in (r for r in records if r["week"] == w):
            gid = r["game_id"]
            dd = {t: _as_of(dep, t, day[gid]) for t in (r["def"], r["off"])}
            g = games.setdefault(gid, {"id": gid, "week": w, "date": day[gid], "score": r["score"], "away": gid.split("_")[2],
                                       "home": gid.split("_")[3], "sides": {}})
            g["sides"][r["def"]] = page_side(r, S, PG.prior_to(S, w), dd, jersey, pers[r["off"]]["personnel"]["packages"])
        return games

    games = [g for G in PG.spread(week, sorted({r["week"] for r in records})) for g in G.values()]
    return sorted(games, key=lambda g: (g["week"], g["date"], g["id"]), reverse=True)
