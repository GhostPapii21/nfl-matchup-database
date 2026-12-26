"""Leak Finder, ground: where the back runs, and what this defense gives up there.

Seven lanes, as the league charts them: end, tackle and guard on each side, and up the middle. His carries over his last seven
games are set against what the defense has allowed to backs in each lane since week 1: yards a game and yards a carry, half each,
against the league average of 1.00. Shown as 0 to 100 (50 is ordinary). It never changes a projection.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from engines.coverage_map import model as M
from one_model import leak_common as K
from one_model.contract import result, who

LANES = ["left end", "left tackle", "left guard", "middle", "right guard", "right tackle", "right end"]
CARRY_PRIOR = 40.0                   # league-average carries mixed into a defense's yards a carry in one lane
MIX_PRIOR = 20.0                     # and into a back's own map
MIN_CARRIES = 4.0                    # a game, over his last seven
MARKETS = ["rush_yds"]


def runs(p, pos):
    """One row per back's carry with a charted lane."""
    r = p[(p.rush_attempt == 1) & (p.two_point_attempt != 1) & (p.qb_kneel != 1) & (p.qb_scramble != 1) & p.rusher_player_id.notna() & p.run_location.notna()].copy()
    r = r[r.rusher_player_id.map(pos).map(M.position_group) == "RB"]
    r["lane"] = np.where(r.run_location == "middle", "middle", r.run_location + " " + r.run_gap.fillna(""))
    r["yds"] = r.rushing_yards.fillna(0.0)
    return r[r.lane.isin(LANES)]


def tables(C):
    r, g = runs(C["p1"], C["pos"]), M.games_played(C["p1"])
    a = r.groupby(["defteam", "lane"]).agg(n=("yds", "size"), yds=("yds", "sum"), big=("yds", lambda x: int((x >= 10).sum())))
    a = a.reindex(pd.MultiIndex.from_product([sorted(g.index), LANES], names=["defteam", "lane"]), fill_value=0).reset_index()
    k = a.defteam.map(g)
    a["ypg"], a["ypc"] = a.yds / k, a.yds / a.n.where(a.n > 0)
    lg = a.groupby("lane").ypg.transform("mean")
    lc = a.lane.map(r.groupby("lane").yds.mean())
    a["lg_ypg"], a["lg_ypc"] = lg, lc
    a["ratio"] = ((a.yds + lg * M.PRIOR_GAMES) / (lg * (k + M.PRIOR_GAMES)) + (a.yds + lc * CARRY_PRIOR) / (lc * (a.n + CARRY_PRIOR))) / 2
    a["rank"] = a.groupby("lane").ypg.rank(method="min").astype(int)
    a["ypc_rank"] = a.groupby("lane").ypc.rank(method="min").fillna(0).astype(int)
    return {"d": a, "games": g, "league": r.lane.value_counts(normalize=True).reindex(LANES, fill_value=0).to_numpy(float), "runs": runs(C["pbp"], C["pos"])}


def back(C, T, pid):
    """His lanes over the last seven games he carried in."""
    r = T["runs"][T["runs"].rusher_player_id == pid]
    gs = r.drop_duplicates("game_id").sort_values("game_date").game_id.tail(K.LAST)
    r = r[r.game_id.isin(gs)]
    a = r.groupby("lane").agg(n=("yds", "size"), y=("yds", "sum")).reindex(LANES, fill_value=0)
    n = a.n.to_numpy(float)
    return {"games": len(gs), "old": int((r.drop_duplicates("game_id").season < C["season"]).sum()), "carries": int(n.sum()), "yards": float(a.y.sum()), "lanes": a,
            "mix": (n + MIX_PRIOR * T["league"]) / (n.sum() + MIX_PRIOR)}


def rate(C, T, off, dteam, pids):
    d = T["d"][T["d"].defteam == dteam].set_index("lane").reindex(LANES)
    if d.ratio.isna().any():
        return pd.DataFrame()
    out = []
    for pid in pids:
        b = back(C, T, pid)
        if not b["games"]:
            continue
        push = b["mix"] * (d.ratio.to_numpy(float) - 1)
        out.append({"pid": pid, "team": off, "leak": float(b["mix"] @ d.ratio.to_numpy(float)), "best": LANES[int(push.argmax())], "worst": LANES[int(push.argmin())], **b})
    return pd.DataFrame(out)


def build(ctx):
    V, C = K.verdict(), K.cut(K.load(ctx.season, str(ctx.root)), ctx.week)
    T, miss, gone = tables(C), [], K.out_now(ctx)
    players, teams, data, summary = {}, {}, {}, []
    for off in (ctx.away, ctx.home):
        d = ctx.other(off)
        if off not in T["games"].index or d not in T["games"].index:
            miss.append(f"{off} or {d} has no finished game this season")
            continue
        D, n = T["d"][T["d"].defteam == d].set_index("lane").reindex(LANES), int(T["games"][d])
        ids = [i for i in K.back_in_time(C, off, "offense", least=.1) if M.position_group(C["pos"].get(i)) == "RB" and who(off, C["name"][i]) not in gone]
        R = rate(C, T, off, d, ids)
        R = R[R.carries / R.games >= MIN_CARRIES] if len(R) else R
        lanes = [{"lane": k, "allowed_yards": round(float(D.ypg[k]), 1), "yards_a_carry": round(float(D.ypc[k]), 1) if D.ypc[k] == D.ypc[k] else None, "carries": int(D.n[k]), "runs_of_10": int(D.big[k]), "rank": int(D["rank"][k]), "vs_league": round(float(D.ratio[k]), 2)} for k in LANES]
        say = lambda x: f"{x['lane']}: {d} gives up {x['allowed_yards']:g} yards a game and {x['yards_a_carry']} a carry to backs there ({x['carries']} carries, rank {x['rank']} of 32, 32 is most)"
        soft = sorted((x for x in lanes if x["vs_league"] >= 1.05 and x["yards_a_carry"]), key=lambda x: -x["vs_league"])
        hard = sorted((x for x in lanes if x["vs_league"] <= .95 and x["yards_a_carry"]), key=lambda x: x["vs_league"])
        rows = []
        for r in R.sort_values("leak", ascending=False).to_dict("records") if len(R) else ():
            nm, sc = C["name"][r["pid"]], K.to_score("ground", r["leak"], V)
            i = LANES.index(r["best"] if sc >= 50 else r["worst"])
            own, x = r["lanes"].iloc[i], lanes[i]
            players[who(off, nm)] = [{"says": K.says(sc), "strength": K.strength("ground", sc, V), "kind": "ground_leak", "markets": MARKETS,
                                      "text": f"Ground leak {sc} of 100. {int(own.n)} of his {r['carries']} carries in {r['games']} games went {x['lane']}, where {d} allows {x['yards_a_carry']} a carry (rank {x['rank']} of 32 in yards a game, {n} games)"}]
            rows.append({"player": nm, "player_id": r["pid"], "score": sc, "leak": round(r["leak"], 3), "games": r["games"], "from_last_season": r["old"], "carries": r["carries"], "yards": int(r["yards"]), "best_lane": r["best"], "worst_lane": r["worst"],
                         "lanes": {k: {"carries": int(v.n), "yards": int(v.y), "share": round(float(m), 3)} for (k, v), m in zip(r["lanes"].iterrows(), r["mix"])}})
            if r["carries"] < 30:
                miss.append(f"{nm} has only {r['carries']} charted carries")
        if not rows:
            miss.append(f"no {off} back has {MIN_CARRIES:g} carries a game")
        teams[off] = {"against": d, "top_leaks": [say(x) for x in soft[:2]], "holds": [say(x) for x in hard[:2]]}
        data[off] = {"against": d, "defense_games": n, "lanes": lanes, "players": rows}
        summary.append(f"{off} running against {d}: " + (say(soft[0]) if soft else f"no lane is a clear leak ({n} games)") + "." + K.best(rows))
    summary.append(K.note(V, "ground"))
    data["verdict"] = V.get("ground") or {}
    return result("ground_leak", "MISSING" if not data.get(ctx.away) and not data.get(ctx.home) else "PARTIAL" if miss else "OK", summary, players, teams, data, K.sources(C, ctx), list(dict.fromkeys(miss)))
