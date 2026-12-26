"""Leak Finder, air: where the quarterback throws, where this defense gives it up, and who is likely to be there.

Three questions for each receiver, tight end and back, each answered against the league average of 1.00:
  zone      his share of throws by zone, tilted to where this quarterback has thrown over his last seven games, times what the
            defense has allowed there since week 1 (yards and catches)
  position  what the defense has allowed to his position
  defender  what the men likely to cover him have allowed. Who covers whom is estimated; it is not public.
The leak is their average, shown as 0 to 100 (50 is ordinary). It never changes a projection.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from engines.coverage_map import layers as Y, model as M
from one_model import leak_common as K
from one_model.contract import result, who

QB_PRIOR = 20.0                      # league-average throws mixed into a quarterback's own map
MIN_TARGETS = 2.0                    # targets a game over his last five to be scored
MARKETS = ["targets", "receptions", "rec_yds"]
AREA = {"behind": "behind the line", "short": "short", "intermediate": "15 to 24 yards", "deep": "25 yards and deeper"}


def place(z):
    d, s = z.split("_")
    return f"{AREA[d]}, {s}"


def tables(C):
    """League-wide tables for one week, all from earlier games."""
    q, g = C["q1"], M.games_played(C["p1"])
    dz = M.defense_zones(q, g)
    k = dz.groupby(["p", "zone"]).rec_pg
    lg, n = k.transform("mean"), dz.defteam.map(g)
    dz["rec_ratio"] = ((dz.rec_pg * n + lg * M.PRIOR_GAMES) / (lg * (n + M.PRIOR_GAMES))).fillna(1.0)
    dz["rec_rank"] = k.rank(method="min").astype(int)
    s = C["n1"][C["n1"].offense_snaps > 0].rename(columns={"pid": "receiver_player_id"})[["receiver_player_id", "week", "offense_pct"]].drop_duplicates(["receiver_player_id", "week"])
    lgz = q.zone.value_counts(normalize=True).reindex(M.ZONES, fill_value=0)
    return {"dz": dz, "dp": M.defense_positions(q, g), "r": M.receivers(q, s), "men": K.defenders(C), "cover": Y.cover_tables(Y.credits(C, C["group"])),
            "league": lgz.to_numpy(float), "games": g}


def passer(C, team):
    """The man who threw the most in this team's last game."""
    p = C["p1"][(C["p1"].posteam == team) & (C["p1"].qb_dropback == 1) & C["p1"].passer_player_id.notna()]
    return p[p.week == p.week.max()].passer_player_id.mode().iloc[0] if len(p) else None


def throws(C, T, qb):
    """His zones over the last seven games, and how each compares with the league (1 = the same)."""
    y = Y.quarterback({"pbp": C["pbp"], "season": C["season"], "ngs": None, "q": C["q"]}, qb, C["name"].get(qb, qb)) if qb else {"games": 0}
    n = np.array([(y.get("z") or {}).get(z, [0])[0] for z in M.ZONES], float)
    share = (n + QB_PRIOR * T["league"]) / (n.sum() + QB_PRIOR)
    return y, share, share / np.maximum(T["league"], 1e-6)


def cover(C, T, team, only=None, gone=()):
    """The defenders likely to play and the estimate of who covers each position in each zone."""
    use = only if only else [i for i, v in K.back_in_time(C, team, "defense").items() if i in C["group"]]
    use = [i for i in use if i not in gone and i in C["group"]]
    if len(use) < 5:
        return [], {}
    tpg = (T["men"].tgt / T["men"].g).reindex(use).fillna(1.0)
    spots = [(i, C["group"][i], float(tpg[i])) for i in use]
    return use, {p: Y.zone_shares(T["cover"], spots, p) for p in M.POS}


def rate(C, T, off, dteam, qb, pids, only=None, gone=()):
    """One row per receiver: the three fits, the leak, and what is needed to explain it."""
    z = T["dz"][(T["dz"].defteam == dteam) & (T["dz"].p == "ALL")].set_index("zone").reindex(M.ZONES)
    if z.yds_pg.isna().any():
        return pd.DataFrame()
    y, share, tilt = throws(C, T, qb)
    fit = ((z.ratio + z.rec_ratio) / 2).to_numpy(float)
    P = T["dp"][T["dp"].defteam == dteam].set_index("pos")
    use, near = cover(C, T, dteam, only, gone)
    soft = T["men"].ratio.reindex(use).fillna(1.0).to_numpy(float)
    out = []
    for pid in pids:
        if pid not in T["r"].index:
            continue
        r = T["r"].loc[pid]
        w = r[M.ZONES].to_numpy(float) * tilt
        w = w / w.sum()
        s = w @ near[r.pos] if use else np.zeros(0)
        f = {"zone": float(w @ fit), "position": float(P.ratio[r.pos]), "defender": float(s @ soft) if use else 1.0}
        push = w * (fit - 1)
        out.append({"pid": pid, "team": off, "pos": r.pos, "g": int(r.g), "tgt5": float(r.tgt5), "yds5": float(r.yds5), "adot": float(r.adot), **f,
                    "leak": float(np.exp(np.mean(np.log(list(f.values()))))), "best": M.ZONES[int(push.argmax())], "worst": M.ZONES[int(push.argmin())],
                    "mix": w.round(3).tolist(), "men": [(use[i], float(s[i])) for i in np.argsort(-s)[:3]] if use else []})
    return pd.DataFrame(out)


def _drawn(pk, C, team):
    """Defenders on the game packet's map, by id."""
    if not pk:
        return None
    d = (((pk.get("coverage_map") or {}).get("defenses") or {}).get(team) or {}).get("coverage_last_seven", {}).get("players") or {}
    k = {who(team, C["name"][i]): i for i in C["n1"][C["n1"].team == team].pid.unique() if i in C["name"]}
    return [k[who(team, n)] for n in d if who(team, n) in k] or None


def build(ctx):
    V, C = K.verdict(), K.cut(K.load(ctx.season, str(ctx.root)), ctx.week)
    T, miss = tables(C), []
    pk, why = K.packet(ctx)
    if why:
        miss.append(why)
    gone, players, teams, data, summary = K.out_now(ctx), {}, {}, {}, []
    chart = int(C["pfr"].week.max()) if len(C["pfr"]) else 0
    for off in (ctx.away, ctx.home):
        d = ctx.other(off)
        if off not in T["games"].index or d not in T["games"].index:
            miss.append(f"{off} or {d} has no finished game this season")
            continue
        for t in (off, d):
            if K.through(C, t) < max((w for w in C["p1"].week.unique()), default=0) - 1:
                miss.append(f"{t} plays end at week {K.through(C, t)}")
        given = (K.lineup(ctx).get("qb") or {}).get(off) or {}
        qb = given.get("id")
        if not qb:
            name = given.get("name") or ((((pk or {}).get("coverage_map") or {}).get("defenses") or {}).get(d, {}).get("quarterback") or {}).get("name")
            qb = next((i for i in C["pbp"][C["pbp"].passer_player_id.notna()].passer_player_id.unique() if name and who(off, C["name"].get(i, "")) == who(off, name)), None)
            if name and not qb:
                miss.append(f"{name} has no saved throws: {off} zones are the receivers' own")
        if not qb and not given.get("name") and not (pk and name):
            qb = passer(C, off)
            miss.append(f"{off} quarterback taken from its last game: {C['name'].get(qb, qb)}")
        drawn = _drawn(pk, C, d)
        out_ids = {i for i in C["name"] if who(d, C["name"][i]) in gone}
        use = K.back_in_time(C, off, "offense")
        ids = [i for i in use if i in T["r"].index and T["r"].tgt5[i] >= MIN_TARGETS and who(off, C["name"][i]) not in gone]
        R = rate(C, T, off, d, qb, ids, drawn, out_ids)
        y, share, tilt = throws(C, T, qb)
        z = T["dz"][(T["dz"].defteam == d) & (T["dz"].p == "ALL")].set_index("zone").reindex(M.ZONES)
        n = int(T["games"][d])
        zones = [{"zone": k, "where": place(k), "qb_share": round(float(share[i]), 3), "qb_vs_league": round(float(tilt[i]), 2), "qb_line": (y.get("z") or {}).get(k),
                  "allowed_yards": round(float(z.yds_pg[k]), 1), "allowed_catches": round(float(z.rec_pg[k]), 1), "yards_rank": int(z["rank"][k]), "catch_rank": int(z.rec_rank[k]),
                  "vs_league": round(float(z.ratio[k]), 2)} for i, k in enumerate(M.ZONES)]
        hot = sorted(zones, key=lambda x: -x["qb_share"] * (x["vs_league"] - 1))
        qn = y.get("name") or C["name"].get(qb, "the quarterback")
        leaks = [f"{x['where']}: {qn} throws {x['qb_share']:.0%} there, {d} gives up {x['allowed_yards']:g} yards and {x['allowed_catches']:g} catches a game (rank {x['yards_rank']} of 32, 32 is most)" for x in [h for h in hot if h["qb_share"] >= .04 and h["vs_league"] > 1.03][:2]]
        men = {}
        for i in (drawn or cover(C, T, d, None, out_ids)[0]):
            if i in out_ids:
                continue
            m = T["men"].loc[i] if i in T["men"].index else None
            men[C["name"][i]] = {"position": C["group"].get(i), "label": "TOO FEW" if m is None else m.label, **({} if m is None else {
                "games": int(m.g), "targets": int(m.tgt), "catches": int(m.rec), "yards": int(m.yds), "yards_a_game": round(float(m.ypg), 1), "average_at_position": round(float(m.avg), 1) if m.avg == m.avg else None,
                "rank": None if m["rank"] != m["rank"] else int(m["rank"]), "of": None if m.of != m.of else int(m.of)})}
        rows = []
        for r in R.sort_values("leak", ascending=False).itertuples() if len(R) else ():
            nm, sc = C["name"][r.pid], K.to_score("air", r.leak, V)
            e, cap = [], K.strength("air", 100, V)
            i = M.ZONES.index(r.best if sc >= 50 else r.worst)
            x = zones[i]
            e.append({"says": K.says(sc), "strength": K.strength("air", sc, V), "kind": "air_leak", "markets": MARKETS,
                      "text": f"Air leak {sc} of 100. {r.mix[i]:.0%} of his expected throws go {x['where']}, where {d} allows {x['allowed_yards']:g} yards a game (rank {x['yards_rank']} of 32, {n} games)"})
            near = []
            for pid, s in r.men:
                nn, m = C["name"][pid], men.get(C["name"][pid], {"label": "TOO FEW"})
                near.append({"player": nn, "chance_on_him": round(s, 2), **m})
                if m["label"] in ("GIVES UP", "LIMITS") and s >= .12:
                    e.append({"says": "up" if m["label"] == "GIVES UP" else "down", "strength": round(cap * .5 * min(1, s / .4), 2), "kind": "gives_up" if m["label"] == "GIVES UP" else "limiter", "markets": MARKETS,
                              "text": f"{nn} ({m['position']}) {K.WORD[m['label']]}: {m['yards_a_game']:g} yards a game against {m['average_at_position']:g} for his position, {m['targets']} targets in {m['games']} games. Estimated {s:.0%} to be on him"})
            players[who(off, nm)] = e
            rows.append({"player": nm, "player_id": r.pid, "pos": r.pos, "score": sc, "leak": round(r.leak, 3), "zone_fit": round(r.zone, 3), "position_fit": round(r.position, 3), "defender_fit": round(r.defender, 3),
                         "targets_last5": round(r.tgt5, 1), "yards_last5": round(r.yds5, 1), "games": r.g, "best_zone": r.best, "worst_zone": r.worst, "zone_mix": dict(zip(M.ZONES, r.mix)), "likely_defenders": near})
        limit = [f"{k} ({v['position']}, {v['yards_a_game']:g} a game on {v['targets']} targets)" for k, v in men.items() if v["label"] == "LIMITS"]
        weak = [f"{k} ({v['position']}, {v['yards_a_game']:g} a game on {v['targets']} targets)" for k, v in men.items() if v["label"] == "GIVES UP"]
        teams[off] = {"against": d, "top_leaks": leaks, "gives_up": weak, "limits": limit}
        data[off] = {"against": d, "quarterback": {"id": qb, "name": qn, "games": y.get("games", 0), "from_last_season": y.get("old", 0), "throws": y.get("zoned", 0)}, "defense_games": n, "zones": zones, "defenders": men, "players": rows}
        if y.get("games", 0) < 4:
            miss.append(f"{qn} has only {y.get('games', 0)} full games to read")
        summary.append(f"{off} passing against {d}: " + (leaks[0] if leaks else f"no zone {qn} uses much is a clear leak") + "." + K.best(rows))
        if limit:
            summary.append(f"{d} defenders who limit: {', '.join(limit)}.")
        if weak:
            summary.append(f"{d} defenders who give it up: {', '.join(weak)}.")
    if chart < ctx.week - 1:
        miss.append(f"defender charting ends at week {chart}")
    summary.append(K.note(V, "air"))
    if V.get("defender_plain"):
        summary.append(V["defender_plain"])
    data["verdict"], data["defender_check"] = V.get("air") or {}, V.get("defender_labels") or {}
    return result("air_leak", "MISSING" if not data.get(ctx.away) and not data.get(ctx.home) else "PARTIAL" if miss else "OK", summary, players, teams, data, K.sources(C, ctx), list(dict.fromkeys(miss)))


