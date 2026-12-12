"""Rico's sweet spot: how accurate was the model 10 yards above and 10 yards below the line? Plus spreads, totals, TDs.

python research/breakout_triggers_2026-12-07/sweetspot.py --out /tmp/bt/out --snapshots /tmp/wt134/snapshots

A "call" at a rung is the model's side of that rung: over if the model's number is above it (or its read >= 50%).
Accuracy = share of calls on the right side. Also: when the model said OVER the rung, how often it cleared.
Sources, labelled by how they were saved:
  GENUINE  = saved before kickoff: pregame packets (42 graded games wk10-13), week-13 parlay reads (saved before the
             1 PM and late windows), the 31 game-model locks (snapshots/*/LOCK.json committed before kickoff).
  BACKTEST = built after the games from walk-forward inputs (no result used, but not saved before kickoff):
             wk8-12 ladder reads (parlay-reads legs_scored.csv), the red-zone TD model (fit on 2024).
Rungs: rec/rush/combined yds = line +/- 10 and +/- 15 (ladder reads use rungs 8-12 and 13-17 yds from the line);
receptions = line +/- 1 and +/- 2 (the nearest equivalent; a reception is ~10 yards).
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import norm  # noqa: E402
from markets import wilson  # noqa: E402

LEGS = "/mnt/project-files/parlay-reads-2026-12-05/legs_scored.csv"
EVAL = "/mnt/project-files/thirty-game-gate-2026-12-07/EVALUATION_with_pr134_locks.json"


def acc_row(label, source, market, rung, d):
    """d has columns over_call (bool), cleared (bool)."""
    d = d.dropna(subset=["over_call", "cleared"])
    n = len(d)
    right = int((d.over_call == d.cleared).sum())
    lo, hi = wilson(right, n)
    o = d[d.over_call]
    u = d[~d.over_call]
    olo, ohi = wilson(int(o.cleared.sum()), len(o))
    return {"source": source, "saved": label, "market": market, "rung": rung, "calls": n, "games": d.game_id.nunique() if "game_id" in d else None,
            "accuracy": right / n if n else np.nan, "acc_lo": lo, "acc_hi": hi,
            "over_calls": len(o), "over_hit": o.cleared.mean() if len(o) else np.nan, "over_lo": olo, "over_hi": ohi,
            "under_calls": len(u), "under_hit": (~u.cleared).mean() if len(u) else np.nan,
            "flag": "too thin" if n < 50 else ("thin" if n < 150 else "")}


def short_key(name: str) -> str:
    n = norm(name) or ""
    parts = n.replace(".", " ").split()
    return f"{parts[0][0]}{parts[-1]}" if len(parts) >= 2 else n


def packets(out: str) -> tuple[list, pd.DataFrame]:
    rows = []
    A = pd.read_csv(f"{out}/A_props_graded.csv")
    A["actual"] = pd.to_numeric(A["actual.value"], errors="coerce")
    for mk, step, lab in [("receiving_yards", 10, "rec yds"), ("rushing_yards", 10, "rush yds"), ("receptions", 1, "receptions")]:
        d = A[A.market_type == mk]
        steps = [step, 15] if step == 10 else [1, 2]
        for sgn, st in [(1, s_) for s_ in steps] + [(-1, s_) for s_ in steps]:
            rn = f"line{'+' if sgn > 0 else '-'}{st}"
            r = d.line + sgn * st
            x = pd.DataFrame({"game_id": d.game_id, "over_call": d.proj > r, "cleared": d.actual > r})
            rows.append(acc_row("GENUINE", "pregame packet (42 games)", lab, rn, x))
        x = pd.DataFrame({"game_id": d.game_id, "over_call": d.proj > d.line, "cleared": d.actual > d.line})
        rows.append(acc_row("GENUINE", "pregame packet (42 games)", lab, "main line", x))
    # combined rush+rec: packet player baselines (rec + rush) vs FanDuel rush+rec line (only week 13 has one saved)
    recs = [json.loads(l) for f in glob.glob("grading/results/2026_1[0-3]_*.jsonl") if "research" not in f for l in open(f)]
    P = pd.json_normalize(recs)
    P = P[(P.kind == "player_projection") & P.market_type.isin(["receiving_yards", "rushing_yards"])]
    P["proj"] = pd.to_numeric(P["projection.value"], errors="coerce")
    P["act"] = pd.to_numeric(P["actual.value"], errors="coerce")
    P["k"] = P.player.map(short_key)
    C = P.pivot_table(index=["game_id", "k"], columns="market_type", values=["proj", "act"], aggfunc="first")
    C.columns = [f"{a}_{b}" for a, b in C.columns]
    C = C.reset_index().fillna({"proj_rushing_yards": 0, "act_rushing_yards": 0, "proj_receiving_yards": 0, "act_receiving_yards": 0})
    C["proj"] = C.proj_receiving_yards + C.proj_rushing_yards
    C["act"] = C.act_receiving_yards + C.act_rushing_yards
    q = pd.read_csv("/tmp/bt/quotes_props.csv.gz")
    q = q[(q.market == "player_rush_rec_yards") & (q.book == "fanduel") & ~q.alt & (q.selection == "over") & q.pregame]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "player"]).tail(1)
    q["k"] = q.player.map(short_key)
    m = q.merge(C, on=["game_id", "k"], how="inner")
    for sgn, rn in [(1, "line+10"), (1.5, "line+15"), (-1, "line-10"), (-1.5, "line-15"), (0, "main line")]:
        r = m.line + sgn * 10
        x = pd.DataFrame({"game_id": m.game_id, "over_call": m.proj > r, "cleared": m.act > r})
        rows.append(acc_row("GENUINE", "pregame packet (wk13 only has a saved line)", "rush+rec yds", rn, x))
    return rows, m


def reads(out: str) -> list:
    rows = []
    L = pd.read_csv(LEGS)
    for mk, lab in [("rec_yds", "rec yds"), ("rush_yds", "rush yds")]:
        d = L[L.mk == mk]
        for rn, cond in [("line+10", d.off.between(8, 12)), ("line+15", d.off.between(13, 17)),
                         ("line-10", d.off.between(-12, -8)), ("line-15", d.off.between(-17, -13))]:
            g = d[cond]
            x = pd.DataFrame({"game_id": g.game_id, "over_call": g.p_read >= .5, "cleared": g.win == 1})
            rows.append(acc_row("BACKTEST", "ladder read wk8-12", lab, rn, x))
            x = pd.DataFrame({"game_id": g.game_id, "over_call": g.p_model >= .5, "cleared": g.win == 1})
            rows.append(acc_row("BACKTEST", "engines alone wk8-12", lab, rn, x))
    B = pd.read_csv(f"{out}/B_rungs_graded.csv")
    for st, lab in [("rec_yds", "rec yds"), ("rush_yds", "rush yds")]:
        for rn in ["line+10", "line-10"]:
            g = B[(B.stat == st) & (B.rung == rn)]
            x = pd.DataFrame({"game_id": g.game_id, "over_call": g.read >= .5, "cleared": g.win == 1})
            rows.append(acc_row("GENUINE", "ladder read wk13 (saved pre-kick)", lab, rn, x))
    return rows


def team_markets(snapdir: str) -> list:
    ev = json.load(open(EVAL))
    locks = {g["game_id"]: g["lock"] for g in ev["games"] if g["status"] == "SCORED"}
    recs = []
    for gid, lock in locks.items():
        f = f"{snapdir}/{lock.split('snapshots/', 1)[1]}/SCORE.json"
        try:
            s = json.load(open(f))
        except FileNotFoundError:
            continue
        vm = pd.DataFrame(s.get("vs_market", []))
        if vm.empty:
            continue
        vm = vm[~vm.reference_only.fillna(False)]
        for mk in ["spread", "total", "moneyline"]:
            v = vm[vm.market == mk]
            for b in ["fanduel", "pinnacle", "draftkings"]:
                if (v.book == b).any():
                    r = v[v.book == b].iloc[0]
                    p = r.get("p_model_cover", r.get("p_model", np.nan))
                    for c in ["p_model_cover", "p_model_over", "p_model_win", "p_model"]:
                        if c in r and pd.notna(r[c]):
                            p = r[c]
                            break
                    if pd.notna(r.result) and r.result in (0, 1, 0.0, 1.0):
                        recs.append({"game_id": gid, "market": mk, "book": b, "side": r.side, "line": r.get("line"),
                                     "p": p, "result": r.result})
                    break
    d = pd.DataFrame(recs)
    rows = []
    for mk, g in d.groupby("market"):
        # model's call = the listed side if p >= .5, else the other side; result is for the listed side
        x = pd.DataFrame({"game_id": g.game_id, "over_call": g.p >= .5, "cleared": g.result == 1})
        lab = {"spread": "spread (side)", "total": "total (over/under)", "moneyline": "moneyline (winner)"}[mk]
        rows.append(acc_row("GENUINE", "game-model locks (31 games)", lab, "book line", x))
    return rows, d


def tds(out: str) -> list:
    pg = pd.read_parquet(f"{out}/player_games.parquet")
    pg = pg[pg.grp.isin(["WR", "TE", "RB"]) & (pg.n_prior >= 4)].copy()
    pg["tds"] = pg.rec_td + pg.rush_td
    X = pd.DataFrame({"rz": np.log1p(pg.rz_tgt_l8.fillna(0) + pg.gl_car_l8.fillna(0)), "tgt": pg.targets_l8.fillna(0),
                      "car": pg.carries_l8.fillna(0), "tt": pg.implied_tt.fillna(22), "rb": (pg.grp == "RB").astype(int),
                      "te": (pg.grp == "TE").astype(int)})
    tr = pg.season == 2024
    rows = []
    te = (pg.season == 2026) & (pg.week >= 10)
    for k, lab in [(1, "anytime TD (1+)"), (2, "2+ TDs")]:
        y = (pg.tds >= k).astype(int)
        m = LogisticRegression(max_iter=1000).fit(X[tr], y[tr])
        p = m.predict_proba(X)[:, 1]
        x = pd.DataFrame({"game_id": pg.game_id[te], "over_call": p[te] >= .5, "cleared": y[te] == 1})
        rows.append(acc_row("BACKTEST", "red-zone TD model (fit 2024), wk10-13 2026", lab, "yes/no", x))
        # the top calls: players the model rates 40%+ (1+) or 10%+ (2+)
        thr = .4 if k == 1 else .1
        sel = te & (p >= thr)
        x = pd.DataFrame({"game_id": pg.game_id[sel], "over_call": True, "cleared": y[sel] == 1})
        rows.append(acc_row("BACKTEST", "red-zone TD model (fit 2024), wk10-13 2026", lab, f"model {int(thr*100)}%+ only", x))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/out")
    ap.add_argument("--snapshots", default="/tmp/wt134/snapshots")
    a = ap.parse_args()
    r1, comb = packets(a.out)
    r2 = reads(a.out)
    r3, tm = team_markets(a.snapshots)
    r4 = tds(a.out)
    t = pd.DataFrame(r1 + r2 + r3 + r4)
    t.to_csv(f"{a.out}/sweetspot.csv", index=False)
    tm.to_csv(f"{a.out}/team_market_calls.csv", index=False)
    pd.set_option("display.width", 250)
    print(t.round(3).to_string(index=False))
    print("combined rows matched:", len(comb), "games", comb.game_id.nunique())
    print(tm.groupby(["market", "book"]).size())


if __name__ == "__main__":
    main()
