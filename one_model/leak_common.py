"""What both halves of the Leak Finder share: saved data cut at the game week, the 0 to 100 scale, and how hard the evidence may push.

Zones, receivers, quarterback and coverage estimate come from `engines.coverage_map`. Everything here uses finished weeks
before the game's week, whatever is in the files.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from engines.coverage_map import layers as Y, model as M
from engines.coverage_map.defenders import COLS, MIN_GAMES, MIN_TARGETS
from one_model.contract import ROOT, utc, who

NV = "data/historical/nflverse"
CHECK = Path(__file__).with_name("leak_check.json")
PLAYS = sorted(set(Y.PBP) | {"run_location", "run_gap", "qb_kneel", "qb_scramble", "rusher_player_name", "receiver_player_name"})
LAST = 7                                  # games of a quarterback's throws or a back's carries
REGULAR = .5                              # share of defensive snaps that makes a defender a regular
COVERS = 1.5                              # targets a game a linebacker needs to be judged: fewer and he is a pass rusher, not a cover man
WORD = {"GIVES UP": "gives up yards", "LIMITS": "limits his man", "AVERAGE": "about average", "TOO FEW": "too few throws to judge"}


# -- data ---------------------------------------------------------------------------------------------------------------

def _pulled(f: Path):
    """When a file was fetched, from the note saved beside it."""
    j = f.with_name(f.name.replace(".parquet", ".provenance.json"))
    if not j.is_file():
        return None
    d = json.loads(j.read_text())
    return next((d[k] for k in ("retrieved_utc", "pulled_utc", "retrieved_at_utc", "retrieved_at") if d.get(k)), None)


def _newest(folder: Path, name: str, season: int):
    """A dated pull sorts after an undated one, and by its time."""
    fs = list(folder.glob(f"{name}_{season}.parquet")) + sorted(folder.glob(f"{name}_{season}_pulled_*.parquet"))
    return fs[-1] if fs else None


@lru_cache(4)
def load(season: int, root: str = str(ROOT)) -> dict:
    """This season and the one before: plays, snaps, defender charting, names. No cut is made here; `cut` does that."""
    r, src = Path(root), []
    pins = json.loads((r / "engines/current_inputs.json").read_text())["inputs"]
    plays, latest = [], {}
    for s in (season - 1, season):
        pin = pins.get(f"pbp_{s}_full") or pins.get(f"pbp_{s}")
        if not pin:
            continue
        plays.append(pd.read_parquet(r / pin["path"], columns=PLAYS))
        latest[s] = int(plays[-1][plays[-1].season_type == "REG"].week.max())
        src.append({"path": pin["path"], "pulled": pin.get("pulled_utc")})
    have = set().union(*(set(p.game_id) for p in plays))
    for f in sorted((r / f"data/historical/pbp_log/{season}").glob("wk*/*.nflverse.parquet")):   # finished games newer than the pinned file
        if f.name.startswith(f"{season}_") and f.name.split(".")[0] not in have:                 # the folder also holds whole-week files
            plays.append(pd.read_parquet(f, columns=PLAYS))
            src.append({"path": str(f.relative_to(r)), "pulled": None})
    p = pd.concat(plays, ignore_index=True)
    if p.duplicated(["game_id", "play_id"]).any():
        raise ValueError("a game was loaded twice: every rate would be double")
    p = p[p.season_type == "REG"].reset_index(drop=True).assign(blitzers=np.nan, pa=np.nan)      # blitz splits belong to another part
    snaps = []
    for s in (season - 1, season):
        f = _newest(r / NV, "snaps", s) or _newest(r / NV, "snap_counts", s)
        if f:
            snaps.append(pd.read_parquet(f))
            src.append({"path": str(f.relative_to(r)), "pulled": _pulled(f)})
    n = pd.concat(snaps, ignore_index=True)
    n = n[n.game_type == "REG"]
    m = pd.read_csv(r / NV / "pfr_advstats/pfr_gsis_map.csv").dropna(subset=["pfr_id", "gsis_id"])
    ids = dict(zip(m.pfr_id, m.gsis_id))
    n = n.assign(pid=n.pfr_player_id.map(ids)).dropna(subset=["pid"])
    ros = _newest(r / NV, "roster_weekly", season)
    pos, name = dict(zip(n.pid, n.position)), dict(zip(n.pid, n.player))
    if ros:
        z = pd.read_parquet(ros, columns=["gsis_id", "position", "full_name"]).dropna()
        pos |= {k: v for k, v in zip(z.gsis_id, z.position) if k not in pos}
        name |= dict(zip(z.gsis_id, z.full_name))
    f = _newest(r / NV / "pfr_advstats", "advstats_week_def", season)
    d = pd.read_parquet(f)
    src.append({"path": str(f.relative_to(r)), "pulled": _pulled(f)})
    d = d[d.game_type == "REG"].assign(pid=lambda x: x.pfr_player_id.map(ids)).dropna(subset=["pid"]).rename(columns=COLS)
    return {"season": season, "pbp": p, "q": M.targets(p, pos), "snaps": n, "pfr": d, "pos": pos, "name": name, "sources": src,
            "group": {k: Y.GROUP[v] for k, v in pos.items() if v in Y.GROUP}}


def cut(D: dict, week: int) -> dict:
    """Only what was finished before this week: last season whole, this season up to the week before."""
    old = lambda x: x[(x.season < D["season"]) | (x.week < week)]
    now = lambda x: x[(x.season == D["season"]) & (x.week < week)]
    p, q, n = old(D["pbp"]), old(D["q"]), old(D["snaps"])
    return {**D, "week": week, "pbp": p, "q": q, "snaps": n, "p1": now(p), "q1": now(q), "n1": now(n), "pfr": D["pfr"][D["pfr"].week < week]}


def through(C: dict, team: str) -> int:
    w = C["p1"][(C["p1"].posteam == team)].week
    return int(w.max()) if len(w) else 0


def sources(D: dict, ctx) -> list:
    """`made_at` only for a copy that existed then. A later copy is said to be later: its plays are cut at the week."""
    out = []
    for s in D["sources"]:
        r = {"path": s["path"], "used": f"finished games before week {ctx.week}"}
        if s["pulled"] and utc(s["pulled"]) <= ctx.as_of:
            r["made_at"] = s["pulled"]
        elif s["pulled"]:
            r["note"] = f"this copy was pulled later ({s['pulled']}); only earlier weeks are read"
        out.append(r)
    return out


def packet(ctx) -> tuple[dict | None, str | None]:
    """The game's saved packet if it was written before `as_of`."""
    f = Path(ctx.root) / f"pregame/packets/{ctx.game_id}/packet.json"
    if not f.is_file():
        return None, "no game packet: starters are read from recent snaps"
    j = json.loads(f.read_text())
    if utc(j["generated_utc"]) > ctx.as_of:
        return None, "the saved packet is from after this moment: starters are read from recent snaps"
    return j, None


def lineup(ctx) -> dict:
    return (ctx.prior.get("lineup") or {}).get("data") or {}


def out_now(ctx) -> set:
    """Keys of players the lineup part says will not play."""
    v = lineup(ctx).get("out") or []
    v = [x for t in v.values() for x in t] if isinstance(v, dict) else v
    return {x if isinstance(x, str) else who(x.get("team", ""), x.get("player") or x.get("name", "")) for x in v}


def back_in_time(C: dict, team: str, side: str, last: int = 2, least: float = .25) -> dict:
    """{player: snap share} for the men this team used in its last two games."""
    c = f"{side}_pct"
    n = C["n1"][(C["n1"].team == team) & (C["n1"][c] > 0)]
    ws = sorted(C["n1"][C["n1"].team == team].week.unique())[-last:]
    v = n[n.week.isin(ws)].groupby("pid")[c].max()
    return v[v >= least].to_dict()


# -- defenders ------------------------------------------------------------------------------------------------------------

def defenders(C: dict) -> pd.DataFrame:
    """Every defender this season: yards a game he allowed, pulled toward his position's average by four games, and his label.

    LIMITS is the best quarter of the regulars at his position, GIVES UP the worst. A part-time man is never called a limiter:
    few snaps also mean few yards."""
    a = C["pfr"].assign(grp=lambda x: x.pid.map(C["group"])).dropna(subset=["grp"])
    if a.empty:
        return pd.DataFrame(columns=["grp", "g", "tgt", "rec", "yds", "td", "ypg", "avg", "ratio", "label", "rank", "of", "snap"])
    d = a.groupby("pid").agg(grp=("grp", "last"), g=("week", "nunique"), tgt=("tgt", "sum"), rec=("rec", "sum"), yds=("yds", "sum"), td=("td", "sum"))
    d["snap"] = C["n1"][C["n1"].defense_snaps > 0].groupby("pid").defense_pct.mean().reindex(d.index).fillna(0)
    d["ypg"] = d.yds / d.g
    ok = (d.g >= MIN_GAMES) & (d.tgt >= MIN_TARGETS) & (d.snap >= REGULAR) & ((d.grp != "LB") | (d.tgt / d.g >= COVERS))
    d["avg"] = d.grp.map(d[ok].groupby("grp").ypg.mean())
    d["ratio"] = ((d.yds + M.PRIOR_GAMES * d.avg) / ((d.g + M.PRIOR_GAMES) * d.avg)).where(d.avg > 0, 1.0).fillna(1.0)
    d.loc[~ok, "ratio"] = d.ratio[~ok].clip(lower=.9)                  # little evidence he is good is not evidence he is good
    k = d[ok].groupby("grp").ypg
    d["rank"], d["of"] = k.rank(method="min"), k.transform("size")
    pct = k.rank(pct=True).reindex(d.index)
    d["label"] = np.where(~ok, "TOO FEW", np.where(pct > .75, "GIVES UP", np.where(pct <= .25, "LIMITS", "AVERAGE")))
    return d


# -- scale and strength ----------------------------------------------------------------------------------------------------

def verdict() -> dict:
    return json.loads(CHECK.read_text()) if CHECK.is_file() else {}


def to_score(kind: str, v: float, V: dict | None = None) -> int:
    """0 to 100: the share of past player-games with a smaller leak. 50 is an ordinary matchup."""
    q = ((V if V is not None else verdict()).get("scale") or {}).get(kind)
    return 50 if not q or v != v else int(round(float(np.interp(v, q, np.linspace(0, 100, len(q))))))


def strength(kind: str, score: int, V: dict | None = None) -> float:
    """How far from ordinary, capped by what the study found. Not proven is capped low, so it can never carry a pick alone."""
    cap = {"HELD": .8, "NOT PROVEN": .3, "AGAINST": .1}.get(((V if V is not None else verdict()).get(kind) or {}).get("verdict"), .3)
    return round(cap * min(1.0, abs(score - 50) / 50), 2)


def says(score: int) -> str:
    return "up" if score >= 70 else "down" if score <= 30 else "note"


def note(V: dict, kind: str) -> str:
    return (V.get(kind) or {}).get("plain") or "The leak score has not been checked on past games yet."


def best(rows: list) -> str:
    """The top man of a list sorted by score, said only as strongly as the score allows."""
    if not rows:
        return ""
    r = rows[0]
    return f" Best matchup: {r['player']} ({r['score']} of 100)." if r["score"] >= 60 else f" Nobody stands out: the highest is {r['player']} at {r['score']} of 100."
