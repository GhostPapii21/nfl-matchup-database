"""Does the rung chance in slips.py hold up? Walk-forward test on 2026 FanDuel ladders, then the tickets it would have built.

    python -m one_model.slip_study [--cache DIR]      about 10 minutes, writes slip_check.json

Projections are remade for each block of weeks from earlier weeks only, and the weights for a week use only rungs from earlier
weeks. The model's own settings were chosen while 2026 was being looked at, so this is a check, not a clean trial.
Prices: legs.csv of the 5 December study (weeks 8 to 12, 90 minutes before kickoff) and the saved direct lines after that.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import brain as B, history as H, learner as M, line_results as L
from engines.intelligence.reason import clear
from one_model import slips as S
from rico_slips import common as K, prices as P

OLD_LEGS = "research/parlay_reads_2026-12-05/legs.csv"
OLD_13 = "research/breakout_triggers_2026-12-07/out/B_rungs_graded.csv"
FIRST = 202608
Q19 = M.QC[4:95:5]                   # the quantiles a frozen file keeps, rounded the same way


def _walk(market):
    hist, res = H.load(), pd.read_csv(P.ROOT / L.STORE / "results.csv.gz")
    x = M.frame(hist, M.snaps(), res[[*M.KEY, "line", "fair_over"]])
    cfg = json.loads((P.ROOT / "research/learning_state/brain/state.json").read_text())["champion"]["settings"]
    return M.walk(x[x.market == market], cfg, [b for b in M.blocks(x) if max(b) >= FIRST])


def forecasts():
    with ProcessPoolExecutor(2) as ex:
        return pd.concat(ex.map(_walk, S.MARKETS), ignore_index=True)


def ladders():
    """Every saved FanDuel over rung, one snapshot a game, the last before kickoff."""
    ids, out = L.player_ids(P.ROOT), []
    for f in sorted((P.ROOT / "pregame/direct_lines").glob("2026_*.json")):
        g = f.stem
        s = P.snapshot(g) if int(g[5:7]) >= FIRST % 100 else None
        if not s:
            continue
        d = P.player_rows(s)
        d = d[d.book == "fanduel"]
        for (p, m), _ in d.groupby(["player", "stat"]):
            i = next(((t, ids[2026, t, L._norm(p)]) for t in g.split("_")[2:] if (2026, t, L._norm(p)) in ids), None)
            if m not in S.MARKETS or i is None:
                continue
            q = P.fd_main(d, p, m)
            out.append(P.fd_ladder(d, p, m).rename(columns={"be": "needs"}).assign(game_id=g, player=p, team=i[0], player_id=i[1], market=m, main=q[0] if q else np.nan))
    a = pd.concat(out, ignore_index=True)
    b = pd.read_csv(P.ROOT / OLD_LEGS).rename(columns={"mk": "market", "rung": "line", "price": "american", "be": "needs", "main_line": "main"})
    b["old"] = [K.p_read(n, K.gap_rel(m, x)) for n, m, x in zip(b.needs, b.med, b.main)]
    b["action"] = [K.action(K.gap_rel(m, x)) for m, x in zip(b.med, b.main)]
    a = a[~a.game_id.isin(b.game_id)]
    o = pd.read_csv(P.ROOT / OLD_13).rename(columns={"stat": "market", "read": "old"})
    o["game_id"] = "2026_13_" + o.game_id
    o = o.drop_duplicates(["game_id", "player", "market", "line"])[["game_id", "player", "market", "line", "old", "action"]]
    return pd.concat([a.merge(o, "left", on=["game_id", "player", "market", "line"]), b[[*a.columns, "old", "action"]]], ignore_index=True)


def locked():
    """Games whose projection was frozen before kickoff and that have finished: the only clean trial there is."""
    _, rows = B.grade(H.load(), M.snaps())
    y, out = {(r["game_id"], r["player_id"], r["market"]): r["actual"] for r in rows}, []
    for g in sorted({r["game_id"] for r in rows}):
        for r in json.loads((P.ROOT / B.STORE / "frozen" / f"{g}.json").read_text())["players"]:
            k = (g, r["player_id"], r["market"])
            if k in y and r["market"] in S.MARKETS:
                out.append({"game_id": g, "player_id": k[1], "market": k[2], "actual": y[k], **dict(zip(Q19, r["q"]))})
    return pd.DataFrame(out)


def join(l, q):
    d = l.merge(q[["game_id", "player_id", "market", "actual", *Q19]], on=["game_id", "player_id", "market"])
    d["raw"] = [S.raw_chance(v, x) for v, x in zip(d[Q19].to_numpy(float).round(1), d.line)]
    return d.assign(win=(d.actual > d.line) * 1.0, dec=d.american.map(K.dec), key=d.team + "|" + d.player_id, week=d.game_id.str[5:7].astype(int)).drop(columns=Q19)


def fit(z, use=True, ridge=20):
    """Weights for [1, price, projection against price], pulled toward the price alone."""
    b = S.logit(z.needs)
    a, y, s = np.c_[np.ones(len(z)), b, (S.logit(z.raw) - b) * use], z.win.to_numpy(), np.array([0, 1., 0])
    w = s.copy()
    for _ in range(40):
        p = 1 / (1 + np.exp(-a @ w))
        w = w + np.linalg.solve((a * (p * (1 - p))[:, None]).T @ a + ridge * np.eye(3), a.T @ (y - p) - ridge * (w - s))
    return w


def loss(p, y):
    p = np.clip(p, .01, .99)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def walk_weeks(d):
    out, w = [], []
    for k in sorted(d.week.unique()):
        tr, te = d[d.week < k], d[d.week == k].copy()
        if len(tr) < 400:
            continue
        a, b = fit(tr), fit(tr, use=False)
        te["ours"], te["book"] = S.chance(a, te.needs, te.raw), S.chance(b, te.needs, te.needs)
        w.append({"used_for": 202600 + int(k), "weights": [round(float(v), 4) for v in a], "rungs": len(tr)})
        out.append(te)
    return pd.concat(out), w


def grade(t):
    """One row per ticket: hit, what single prices multiplied would return, and the chance we gave."""
    if not len(t):
        return {"tickets": 0}
    r = np.where(t.hit, t.pays, 0) - 1
    return {"tickets": len(t), "games": int(t.game_id.nunique()), "hit": round(float(t.hit.mean()), 3), "we_said": round(float(t.said.mean()), 3), "price_needs": round(float((1 / t.pays).mean()), 3),
            "return": round(float(r.mean()), 3), "return_95": boot(r, t.game_id)}


def boot(v, g, n=4000):
    s = pd.DataFrame({"v": v, "g": np.asarray(g)}).groupby("g").v.agg(["sum", "size"]).to_numpy()
    i = np.random.default_rng(7).integers(0, len(s), (n, len(s)))
    return [round(float(x), 3) for x in np.percentile(s[i, 0].sum(1) / s[i, 1].sum(1), [2.5, 97.5])]


def our_tickets(o):
    out = []
    for g, d in o.groupby("game_id"):
        d = d.assign(edge=d.ours - d.needs, side="over", score=0.0)
        d = d[~d.apply(S.stopped, axis=1)]
        out += [{"game_id": g, "kind": t["kind"], "said": t["chance"], "pays": t["pays"], "legs": len(t["legs"]), "hit": all(x["win"] for x in t["legs"])} for t in (S.tickets(d) if len(d) else [])]
    return pd.DataFrame(out, columns=["game_id", "kind", "said", "pays", "legs", "hit"])


def old_tickets(o):
    """rico_slips.generate.best_block with its own defaults, on the games its reads were saved for."""
    from rico_slips.generate import best_block
    out = []
    for g, d in o[o.old.notna()].groupby("game_id"):
        d = d.assign(p=d.old).reset_index(drop=True)
        b = best_block(d, 4, 250, .55, set())
        if b.empty:
            b = best_block(d, 3, 250, .55, set())
        if len(b):
            out.append({"game_id": g, "said": b.p.prod(), "pays": b.dec.prod(), "legs": len(b), "hit": bool(b.win.all())})
    return pd.DataFrame(out, columns=["game_id", "said", "pays", "legs", "hit"])


def table(o):
    o = o.assign(b=pd.cut(o.ours, [0, .2, .35, .5, .6, .7, .8, .9, 1]))
    return [{"we_said": round(float(v.ours.mean()), 3), "hit": round(float(v.win.mean()), 3), "price_needs": round(float(v.needs.mean()), 3), "rungs": len(v)} for _, v in o.groupby("b", observed=True)]


def by_edge(o, col="ours"):
    e, out = o[col] - o.needs, []
    for a, b in ((-1, -.08), (-.08, -.04), (-.04, 0), (0, .02), (.02, 1)):
        v = o[(e > a) & (e <= b)]
        if len(v):
            r = v.win * v.dec - 1
            out.append({"edge": f"{a:+.0%} to {b:+.0%}", "rungs": len(v), "games": int(v.game_id.nunique()), "hit": round(float(v.win.mean()), 3), "price_needs": round(float(v.needs.mean()), 3), "return": round(float(r.mean()), 3), "return_95": boot(r, v.game_id)})
    return out


def study(d, froze):
    o, w = walk_weeks(d)
    y = o.win
    both = o[o.old.notna()]
    mine, old = our_tickets(o), old_tickets(o)
    same = mine[mine.game_id.isin(old.game_id)]
    r = {"schema": "one_model_slip_check/1", "fitted_through": 202600 + int(d.week.max()), "weights": [round(float(v), 4) for v in fit(d)], "by_week": w,
         "rungs": {"tested": len(o), "games": int(o.game_id.nunique()), "weeks": sorted(int(k) for k in o.week.unique()),
                   "log_loss": {n: round(float(loss(o[c], y).mean()), 4) for n, c in (("price and projection", "ours"), ("price alone", "book"), ("projection alone", "raw"), ("price as posted", "needs"))},
                   "ours_minus_price_alone": clear(loss(o.ours, y) - loss(o.book, y), o.game_id),
                   "same_rungs_as_old_read": {"rungs": len(both), "games": int(both.game_id.nunique()), "ours": round(float(loss(both.ours, both.win).mean()), 4), "old": round(float(loss(both.old, both.win).mean()), 4),
                                              "ours_minus_old": clear(loss(both.ours, both.win) - loss(both.old, both.win), both.game_id)},
                   "calibration": table(o), "by_edge": by_edge(o), "old_by_edge": by_edge(both, "old")},
         "tickets": {"new": {k: grade(mine[mine.kind == k]) for k in S.KINDS}, "games_offered": int(o.game_id.nunique()),
                     "on_the_old_games": {"new": {k: grade(same[same.kind == k]) for k in S.KINDS}, "old": grade(old)},
                     "note": "Payouts multiply single prices, which FanDuel does not pay on a same-game ticket. The old reads were fitted on weeks 8 to 12, so those weeks flatter them."}}
    if len(froze):
        v = froze.assign(ours=S.chance(r["weights"], froze.needs, froze.raw), book=S.chance(fit(d, use=False), froze.needs, froze.needs))
        t = our_tickets(v)
        r["frozen_games"] = {"games": sorted(v.game_id.unique()), "rungs": len(v), "log_loss": {"price and projection": round(float(loss(v.ours, v.win).mean()), 4), "price alone": round(float(loss(v.book, v.win).mean()), 4)},
                             "tickets": {k: grade(t[t.kind == k]) for k in S.KINDS}, "note": "Too few games to conclude anything."}
    return r, o, mine, old


def verdict(r):
    """What the numbers allow us to say, in plain words."""
    a, t = r["rungs"], r["tickets"]
    lo, hi = a["ours_minus_price_alone"][1:]
    said = "beats the price alone" if hi < 0 else "is worse than the price alone" if lo > 0 else "ties the price alone"
    say = [f"On {a['tested']:,} past rungs in {a['games']} games our chance {said}."]
    for k, v in t["new"].items():
        if v["tickets"]:
            say.append(f"{k.capitalize()} tickets hit {v['hit']:.0%} of {v['tickets']} where the price needed {v['price_needs']:.0%}.")
    good = [v for v in t["new"].values() if v["tickets"] >= 100 and v["return_95"][0] > 0]
    return " ".join(say + ["No profit is shown: treat every ticket as research."] * (not good))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", help="folder to keep the forecasts and ladders in, so a second run is quick")
    a = ap.parse_args(argv)
    f = Path(a.cache) / "slip_study.pkl" if a.cache else None
    if f and f.is_file():
        d = pd.read_pickle(f)
    else:
        l = ladders()
        d = {"walk": join(l, forecasts()), "frozen": join(l, locked())}
        if f:
            f.parent.mkdir(parents=True, exist_ok=True)
            pd.to_pickle(d, f)
    r, *_ = study(d["walk"], d["frozen"])
    r["verdict"] = verdict(r)
    S.FIT.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
