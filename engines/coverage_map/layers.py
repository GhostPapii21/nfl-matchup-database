"""Three layers on top of the zones: this week's quarterback, each receiver's routes, and who is likely to cover whom.

Each layer carries a label that says what it is, and what is missing stays visible:
- QB: MEASURED. Every throw of the listed starter's last seven games (10+ dropbacks), by zone, from nflverse play-by-play, with FTN and
  Next Gen Stats splits. Games from last season are used only when he has fewer than seven this season, and are counted out loud.
- Routes: MEASURED, LAST SEASON. The route run on each throw to him (NGS charting via nflverse participation). That file has not been
  posted for the current season, and it never covers routes where he was not thrown at.
- Coverage: ESTIMATED. Nobody publishes who covered whom. See zone_shares().
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import model as M

LAST = 7
MIN_DROPBACKS = 10
PBP = sorted(set(M.PBP_COLS + ["season", "play_id", "qb_dropback", "passer_player_id", "passer_player_name", "interception", "epa", "desc",
                               "pass_defense_1_player_id", "game_date"]))
FTN = {"nflverse_game_id": "game_id", "nflverse_play_id": "play_id", "n_blitzers": "blitzers", "is_play_action": "pa"}
GROUP = {"CB": "CB", "DB": "CB", "S": "S", "FS": "S", "SS": "S", "LB": "LB", "ILB": "LB", "OLB": "LB", "MLB": "LB"}
GROUPS = ["CB", "S", "LB"]
SIDE_PRIOR = 6.0          # credited plays of league-average side split mixed into each defender's own
ROUTE = {"QUICK OUT": "quick out", "HITCH/CURL": "hitch", "GO": "go", "SCREEN": "screen", "IN/DIG": "dig", "DEEP OUT": "deep out",
         "SHALLOW CROSS/DRAG": "drag", "SLANT": "slant", "POST": "post", "SWING": "swing", "CORNER": "corner", "WHEEL": "wheel", "TEXAS/ANGLE": "angle"}
VERDICT = Path(__file__).with_name("covers_check.json")


def extra_files(season: int) -> dict:
    """Last season's files. Any of them may be missing without stopping the map."""
    p = season - 1
    return {"pbp_prev": f"pbp/play_by_play_{p}.parquet", "ftn_prev": f"ftn_charting/ftn_charting_{p}.parquet",
            "part_prev": f"pbp_participation/pbp_participation_{p}.parquet", "part": f"pbp_participation/pbp_participation_{season}.parquet"}


def load(work: Path, pos_by_id: dict) -> dict:
    frames = []
    for k in ("_prev", ""):
        if not (work / f"pbp{k}.parquet").exists():
            continue
        p = pd.read_parquet(work / f"pbp{k}.parquet", columns=PBP)
        p = p[p.season_type == "REG"]
        if (work / f"ftn{k}.parquet").exists():
            p = p.merge(pd.read_parquet(work / f"ftn{k}.parquet", columns=list(FTN)).rename(columns=FTN), how="left", on=["game_id", "play_id"])
        frames.append(p)
    p = pd.concat(frames, ignore_index=True)
    for c in ("blitzers", "pa"):
        if c not in p:
            p[c] = np.nan
    parts = [pd.read_parquet(f, columns=["nflverse_game_id", "play_id", "route"]) for f in (work / "part_prev.parquet", work / "part.parquet") if f.exists()]
    r = pd.concat(parts).rename(columns={"nflverse_game_id": "game_id"}) if parts else None
    ngs = pd.read_parquet(work / "ngs_passing.parquet") if (work / "ngs_passing.parquet").exists() else None
    return {"pbp": p, "q": M.targets(p, pos_by_id), "routes": r, "season": int(p.season.max()), "ngs": ngs}


def _split(g: pd.DataFrame, on: pd.Series) -> list | None:
    a = g[on]
    return None if len(a) < 15 else [len(a), round(float(a.epa.mean()), 2)]


def quarterback(L: dict, pid: str, name: str) -> dict:
    """His last seven games with 10+ dropbacks, newest first."""
    p = L["pbp"]
    d = p[(p.passer_player_id == pid) & (p.qb_dropback == 1) & (p.two_point_attempt != 1)]
    n = d.groupby(["game_date", "game_id"]).size()
    games = [g for _, g in n[n >= MIN_DROPBACKS].sort_index(ascending=False).index[:LAST]]
    out = {"name": name, "games": len(games), "old": sum(int(g[:4]) < L["season"] for g in games), "ids": games}
    if not games:
        return out
    d = d[d.game_id.isin(games)]
    t = d[(d.pass_attempt == 1) & (d.sack != 1)]
    z = t[t.air_yards.notna() & t.pass_location.isin(M.SIDES)].copy()
    z["zone"] = pd.cut(z.air_yards, [-99, -1, 14, 24, 99], labels=M.DEPTHS).astype(str) + "_" + z.pass_location
    a = z.assign(yards=z.receiving_yards.fillna(0)).groupby("zone").agg(n=("epa", "size"), c=("complete_pass", "sum"), y=("yards", "sum"),
                                                                        td=("touchdown", "sum"), i=("interception", "sum"), e=("epa", "mean"))
    out["z"] = {k: [int(a.n[k]), int(a.c[k]), int(a.y[k]), int(a.td[k]), int(a.i[k]), round(float(a.e[k]), 2)] for k in M.ZONES if k in a.index}
    known = d[d.blitzers.notna() & d.epa.notna()]
    b, pa = known.blitzers > 0, known.pa.fillna(False).astype(bool)
    out |= {"att": len(t), "zoned": len(z), "cmp": int(t.complete_pass.sum()), "yds": int(t.receiving_yards.sum()), "int": int(t.interception.sum()),
            "td": int(((t.touchdown == 1) & (t.complete_pass == 1)).sum()), "sacks": int((d.sack == 1).sum()), "epa": round(float(d.epa.mean()), 2),
            "blitz": _split(known, b), "calm": _split(known, ~b), "pa": _split(known, pa), "nopa": _split(known, ~pa)}
    if L["ngs"] is not None:
        wk = {(int(g[:4]), int(g[5:7])) for g in games}
        g = L["ngs"]
        g = g[(g.player_gsis_id == pid) & (g.week > 0)]
        g = g[[(s, w) in wk for s, w in zip(g.season, g.week)]]
        if len(g):
            w = g.attempts / g.attempts.sum()
            out |= {"ttt": round(float((g.avg_time_to_throw * w).sum()), 2), "cpoe": round(float((g.completion_percentage_above_expectation * w).sum()), 1),
                    "ngs_g": len(g)}
    return out


def routes(L: dict) -> dict:
    """{player: {"n": charted targets, "season": year, "r": [[route, targets, catches, yards], ...]}} from the newest season charted."""
    if L["routes"] is None:
        return {}
    r = L["q"].merge(L["routes"], on=["game_id", "play_id"])
    r = r[r.route.isin(list(ROUTE))]
    r = r[r.season == r.season.max()]
    out = {}
    for pid, g in r.groupby("receiver_player_id"):
        a = g.groupby("route").agg(t=("yds", "size"), c=("complete_pass", "sum"), y=("yds", "sum")).sort_values(["t", "y"], ascending=False)
        out[pid] = {"n": len(g), "season": int(g.season.iloc[0]), "team": g.posteam.iloc[-1],
                    "r": [[ROUTE[k], int(v.t), int(v.c), int(v.y)] for k, v in a.iterrows()]}
    return out


def credits(L: dict, group_by_id: dict) -> pd.DataFrame:
    """Every throw a defender was credited with breaking up or picking off: the only play-level link between a defender and a target."""
    c = L["q"][L["q"].pass_defense_1_player_id.notna() & L["q"].pos.notna()].copy()
    c["did"] = c.pass_defense_1_player_id
    c["grp"] = c.did.map(group_by_id)
    return c[c.grp.notna()]


def cover_tables(c: pd.DataFrame) -> dict:
    """League: which position group breaks up throws to a WR, TE or RB at each depth. Defender: which side his break-ups come on."""
    g = c.groupby(["pos", "depth", "grp"]).size().unstack(fill_value=0).reindex(columns=GROUPS, fill_value=0) + 1.0
    side = c.groupby(["grp", "pass_location"]).size().unstack(fill_value=0).reindex(index=GROUPS, columns=M.SIDES, fill_value=0) + 1.0
    return {"group": g.div(g.sum(axis=1), axis=0), "side": side.div(side.sum(axis=1), axis=0),
            "own": c.groupby(["did", "pass_location"]).size().unstack(fill_value=0).reindex(columns=M.SIDES, fill_value=0)}


def zone_shares(T: dict, defenders: list[tuple[str, str, float]], pos: str) -> np.ndarray:
    """P(defender | throw to this position in this zone), rows = zones, columns = defenders (id, group, charted targets a game).

    First the position group, from the league's break-ups at that depth. Then the man inside the group, by how often he is thrown at
    (PFR charting) and which side he breaks passes up on, pulled toward his position's normal split."""
    grp = np.array([d[1] for d in defenders])
    seen = np.array([d[2] + 0.25 for d in defenders])
    own = np.stack([T["own"].loc[d[0]].to_numpy(float) if d[0] in T["own"].index else np.zeros(3) for d in defenders])
    prior = np.stack([T["side"].loc[g].to_numpy(float) for g in grp])
    side = (own + SIDE_PRIOR * prior) / (own.sum(axis=1, keepdims=True) + SIDE_PRIOR)
    out = np.zeros((len(M.ZONES), len(defenders)))
    for i, z in enumerate(M.ZONES):
        depth, s = z.split("_")
        w = seen * side[:, M.SIDES.index(s)]
        for g in set(grp):
            p = T["group"].loc[(pos, depth)].get(g, 0.0) if (pos, depth) in T["group"].index else 1.0
            out[i, grp == g] = p * w[grp == g] / w[grp == g].sum()
    return out / out.sum(axis=1, keepdims=True)


def check(L: dict, pfr: pd.DataFrame, group_by_id: dict, first_week: int = 6) -> dict:
    """Walk-forward: using earlier weeks only, how often is the man credited with a break-up the estimate's first or among its top three,
    against simply naming whoever is thrown at most?"""
    c = credits(L, group_by_id)
    now, rows = c[c.season == L["season"]], []
    pfr = pfr[pfr.gsis_id.notna()]
    for w in sorted(now.week.unique()):
        if w < first_week:
            continue
        T = cover_tables(c[(c.season < L["season"]) | (c.week < w)])
        seen = pfr[pfr.week < w].groupby("gsis_id").agg(t=("def_targets", "mean"))
        active = pfr[pfr.week == w].groupby("team").gsis_id.agg(set)
        for d, G in now[now.week == w].groupby("defteam"):
            men = [(i, group_by_id[i], float(seen.t[i])) for i in sorted(active.get(d, set())) if i in group_by_id and i in seen.index]
            if len(men) < 6:
                continue
            ids, base = [m[0] for m in men], np.argsort([-m[2] for m in men])
            P = {p: zone_shares(T, men, p) for p in M.POS}
            for x in G.itertuples():
                if x.did in ids:
                    j, p = ids.index(x.did), P[x.pos][M.ZONES.index(x.zone)]
                    rows.append((f"{w}{d}", int(p.argmax() == j), int(j in np.argsort(-p)[:3]), int(base[0] == j), int(j in base[:3])))
    r = pd.DataFrame(rows, columns=["cl", "top1", "top3", "base1", "base3"])
    s = r.groupby("cl").agg(["sum"]).droplevel(1, axis=1)
    n = r.groupby("cl").size().reindex(s.index).to_numpy()
    W = np.random.default_rng(7).multinomial(len(s), np.full(len(s), 1 / len(s)), size=4000)
    diff = lambda a, b: [round(float(v), 3) for v in np.percentile((W @ (s[a] - s[b]).to_numpy()) / (W @ n), [2.5, 97.5])]
    return {"season": L["season"], "from_week": first_week, "n": len(r), **{k: round(float(r[k].mean()), 3) for k in ("top1", "top3", "base1", "base3")},
            "top1_gain_ci95": diff("top1", "base1"), "top3_gain_ci95": diff("top3", "base3")}


def groups(snaps: pd.DataFrame, gsis_by_pfr: dict) -> dict:
    s = snaps.assign(g=snaps.pfr_player_id.map(gsis_by_pfr)).dropna(subset=["g"]).sort_values("week")
    return {k: GROUP[v] for k, v in zip(s.g, s.position) if v in GROUP}


def attach(L: dict, defenses: dict, offenses: dict, rec: pd.DataFrame, group_by_id: dict) -> tuple[dict, dict]:
    """Add the QB and routes to each offense. Returns {defense: {offense: {receiver spot: [[defender spot, percent] x3]}}} and the same with every
    defender: {receiver spot: (defender spots, shares)}."""
    R = routes(L)
    for t, o in offenses.items():
        P = o["players"]
        o["qb"] = quarterback(L, P["QB"]["pid"], P["QB"]["name"]) if "QB" in P else None
        for p in P.values():
            if p["pos"] in M.POS and p["pid"] in R:
                r = R[p["pid"]]
                p["routes"] = {"n": r["n"], "season": r["season"], "with": None if r["team"] == t else r["team"], "r": r["r"][:6]}
    T = cover_tables(credits(L, group_by_id))
    where = dict(zip(rec.index, rec[M.ZONES].to_numpy(float)))
    mix = {t: [(k, p["pos"], where[p["pid"]]) for k, p in o["players"].items() if p["pos"] in M.POS and p["pid"] in where] for t, o in offenses.items()}
    out, full = {}, {}
    for d, D in defenses.items():
        spots = [(k, (p["pid"], GROUP.get(p["pos"]), p.get("tgt", 0) / max(1, p.get("g", 1)))) for k, p in D["players"].items() if GROUP.get(p["pos"])]
        Z = {pos: zone_shares(T, [s[1] for s in spots], pos) for pos in M.POS}
        out[d], full[d] = {}, {}
        for o, O in offenses.items():
            if o == d:
                continue
            row, full[d][o] = {}, {}
            for k, pos, zones in mix[o]:
                s = zones @ Z[pos]
                full[d][o][k] = ([x[0] for x in spots], s)
                row[k] = [[spots[i][0], int(round(100 * s[i]))] for i in np.argsort(-s)[:3]]
            out[d][o] = row
    return out, full


def status(L: dict | None, season: int, week: int, lineup_date: str, why: str = "", live: str = "") -> list[list[str]]:
    """[layer, what it is, how current, what is missing] for the page, the brief and the packet."""
    v = json.loads(VERDICT.read_text()) if VERDICT.exists() else None
    out = [["Zones a defense gives up", "Measured", f"{season} season through week {week}", "nflverse play-by-play."],
           ["Defenders, last seven games", "Measured", "Each man's own last seven", "Pro Football Reference charting, which lands a day or two after each game. "
            "Not PFF: its terms do not allow its data to be pulled, republished or used with AI tools."],
           ["Lineups", "Listed", f"Depth charts posted {lineup_date}", (f"Injuries from ESPN's live list on {live} and the official report. " if live else
                "ESPN's live injury list was down, so only the official report was used. ") + "Recent snaps move a man up only when they clearly beat the chart. Where each man lines up on a snap is not public, so spots are standard ones."]]
    if L is None:
        return out + [["Quarterback, routes and coverage", "Missing", "Not in this build", why]]
    rs = None if L["routes"] is None else int(L["q"].merge(L["routes"][L["routes"].route.isin(list(ROUTE))][["game_id", "play_id"]], on=["game_id", "play_id"]).season.max())
    out.append(["Starting quarterback, last seven games", "Measured", f"Through week {week}", "Games with 10 or more dropbacks. nflverse, FTN and Next Gen Stats."])
    out.append(["Receiver routes", "Measured" if rs else "Missing", f"{rs} season" if rs else "No file", (f"The {L['season']} route file is not posted yet. " if rs != L["season"] else "")
                + "Only routes he was thrown at on are charted, so rookies can have none. Drawn shapes are standard, not tracked paths."])
    out.append(["Who covers whom", "Estimated", f"Through week {week}", "Real assignments are not public. Built from who gets thrown at (PFR), who breaks up passes to that position and depth, "
                "and on which side." + (f" Checked on {v['n']} break-ups from week {v['from_week']} on: the right man was in the top three {100 * v['top3']:.0f}% of the time, "
                                        f"against {100 * v['base3']:.0f}% for naming the most targeted men." if v else "")])
    return out


def main():
    from .build import id_map
    ap = argparse.ArgumentParser(description="Check the coverage estimate against credited break-ups, earlier weeks only.")
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    a = ap.parse_args()
    ro = pd.read_parquet(a.work / "roster.parquet").dropna(subset=["gsis_id"]).sort_values("week")
    pfr = pd.read_parquet(a.work / "pfr.parquet")
    pfr = pfr[pfr.game_type == "REG"].assign(gsis_id=lambda d: d.pfr_player_id.map(id_map()))
    r = check(load(a.work, dict(zip(ro.gsis_id, ro.position))), pfr, groups(pd.read_parquet(a.work / "snaps.parquet"), id_map()))
    VERDICT.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
