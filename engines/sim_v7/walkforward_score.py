"""Score saved walk-forward forecasts: MAE and RMSE of the median, CRPS, 80%/90% coverage, threshold Brier and approved-book Brier.

  python engines/sim_v7/walkforward_score.py --runs before=DIR,after=DIR --lines lines.csv --out report.json

Every variant is scored on the same player-games. Who counts is decided by the FIRST run's pregame mean, and by
whether the player took a snap or touched the ball; the result never decides it. Intervals resample whole games.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from engines.sim_v7 import ensemble as ENS  # noqa: E402

APPROVED = ("fanduel", "draftkings", "pinnacle", "betmgm")
FLOOR = {"rec_yds": 10, "rush_yds": 10, "pass_yds": 50, "receptions": 1, "targets": 1.5, "rush_att": 3, "pass_att": 10,
         "pass_cmp": 5, "any_td": 0.03, "rush_rec_yds": 15}
EVENTS = {"rec_yds": (24.5, 49.5, 74.5), "rush_yds": (24.5, 49.5, 74.5), "pass_yds": (199.5, 249.5, 299.5),
          "receptions": (2.5, 4.5, 6.5), "targets": (4.5, 7.5), "rush_att": (9.5, 14.5), "pass_att": (29.5, 34.5, 39.5),
          "pass_cmp": (19.5, 24.5), "points": (17.5, 23.5, 29.5), "margin": (-7.5, -0.5, 7.5), "any_td": (0.5,),
          "rush_rec_yds": (24.5, 49.5, 74.5), "total": (37.5, 44.5, 51.5)}
METRICS = ("ae", "crps", "brier", "in80", "in90")


def median(q) -> float:
    return float((q[len(q) // 2 - 1] + q[len(q) // 2]) / 2)


def crps(q, actual: float) -> float:
    """Twice the mean pinball loss over an even quantile grid."""
    q = np.asarray(q, dtype=float)
    level = (np.arange(len(q)) + 0.5) / len(q)
    return float(2 * np.mean((np.where(actual < q, 1.0, 0.0) - level) * (q - actual)))


def over(q, line: float) -> tuple:
    """(P over, P push) from the grid."""
    q = np.asarray(q, dtype=float)
    return float((q > line).mean()), float((q == line).mean())


def load(folder: str) -> dict:
    """{(game, player, market): row}. Each row holds one quantile grid per method; "ens" is the published one, "old_ens" what sim_v7.4 published."""
    out, status = {}, {}
    for f in sorted(glob.glob(os.path.join(folder, "*.pkl"))):
        with open(f, "rb") as fh:
            rec = pickle.load(fh)
        status[rec["status"]] = status.get(rec["status"], 0) + 1
        if rec["status"] != "OK":
            continue
        game = {}
        for r in rec["rows"]:
            row = game.setdefault((rec["game_id"], r["pid"], r["market"]),
                                  {x: r.get(x) for x in ("actual", "played", "role", "pos", "name", "team")} |
                                  {"week": rec["week"], "board": rec["board"], "grid": {}, "mean": {}, "told": {}})
            row["grid"][r["method"]], row["mean"][r["method"]], row["told"][r["method"]] = r["q"], r.get("mean"), r.get("told")
        for (gid, pid, market), row in game.items():
            if row["role"] == "TEAM":
                continue
            row["last"] = rec["last_ten"].get((pid, market)) or []
            x, row["recipe"] = ENS.publish(market, row["role"], row["grid"], row["last"])
            row["grid"]["ens"] = np.sort(x)
            row["grid"]["old_ens"] = np.sort(ENS.quantile_average(row["grid"]["mc"], row["last"])
                                             if row["recipe"] == "MC50_LAST10_50" else x)      # sim_v7.4's published blend
        out.update(game)
    print(folder, status, file=sys.stderr)
    return out


def score_rows(rows: dict, keys: list, method: str) -> pd.DataFrame:
    out = []
    for k in keys:
        row = rows[k]
        q, a, ev = row["grid"].get(method, row["grid"]["mc"]), row["actual"], EVENTS.get(k[2], ())
        told = row["told"].get(method)
        out.append(dict(gid=k[0], pid=k[1], market=k[2], ae=abs(median(q) - a), se=(median(q) - a) ** 2, bias=median(q) - a, crps=crps(q, a), sd=float(np.std(q)),
                        brier=np.mean([(over(q, e)[0] - (a > e)) ** 2 for e in ev]) if ev else np.nan,
                        in80=float(np.quantile(q, .1) <= a <= np.quantile(q, .9)),
                        in90=float(np.quantile(q, .05) <= a <= np.quantile(q, .95)), told=np.nan if told is None else abs(told - a)))
    return pd.DataFrame(out)


def paired(a: pd.DataFrame, b: pd.DataFrame, col: str, draws: int = 2000) -> dict:
    """b minus a on the same rows, 95% interval from resampling games. Negative means b is better."""
    d = pd.DataFrame({"gid": a.gid.to_numpy(), "d": b[col].to_numpy() - a[col].to_numpy()}).dropna()
    if d.empty:
        return {"diff": None}
    g = d.groupby("gid").d.agg(["sum", "count"]).to_numpy(float)
    pick = np.random.default_rng(7).integers(0, len(g), (draws, len(g)))
    boot = g[pick, 0].sum(1) / g[pick, 1].sum(1)
    return {"diff": round(float(d.d.mean()), 4), "lo": round(float(np.quantile(boot, .025)), 4), "hi": round(float(np.quantile(boot, .975)), 4)}


def paired_rmse(a: pd.DataFrame, b: pd.DataFrame, draws: int = 2000) -> dict:
    """RMSE of b minus RMSE of a on the same rows, resampling games."""
    d = pd.DataFrame({"gid": a.gid.to_numpy(), "a": a.se.to_numpy(), "b": b.se.to_numpy(), "n": 1.0}).groupby("gid")[["a", "b", "n"]].sum()
    g = d.to_numpy(float)
    pick = np.random.default_rng(7).integers(0, len(g), (draws, len(g)))
    t = g[pick].sum(1)
    boot = np.sqrt(t[:, 1] / t[:, 2]) - np.sqrt(t[:, 0] / t[:, 2])
    return {"diff": round(float(np.sqrt(b.se.mean()) - np.sqrt(a.se.mean())), 4), "lo": round(float(np.quantile(boot, .025)), 4),
            "hi": round(float(np.quantile(boot, .975)), 4)}


def book_rows(rows: dict, lines: pd.DataFrame, method: str) -> pd.DataFrame:
    """One row per book line with a two-sided pregame price. A push is left out."""
    out = []
    for r in lines.itertuples(index=False):
        row = rows.get((r.game_id, r.pid, r.market))
        if row is None or not row["played"] or row["actual"] == r.line:
            continue
        q = row["grid"].get(method, row["grid"]["mc"])
        p, push = over(q, r.line)
        won, mid = row["actual"] > r.line, median(q)
        pick = None if mid == r.line else mid > r.line
        profit = np.nan if pick is None else (r.over_dec if pick else r.under_dec) - 1 if pick == won else -1.0
        out.append(dict(gid=r.game_id, pid=r.pid, market=r.market, week=row["week"], book=r.book, line=r.line,
                        brier=(p / max(1 - push, 1e-9) - won) ** 2, book_brier=(r.fair_over - won) ** 2,
                        hit=np.nan if pick is None else float(pick == won), profit=profit,
                        decision=ENS.disagreement_filter({m: median(row["grid"][m]) for m in ("mc", "gr") if m in row["grid"]},
                                                         r.line)["decision"]))
    return pd.DataFrame(out)


def books(data: dict, lines: pd.DataFrame) -> dict:
    if not set(lines.book) <= set(APPROVED):
        raise SystemExit("lines file holds a book that is not approved")
    out, base = {}, None
    for name, (rows, method) in data.items():
        raw = book_rows(rows, lines, method)
        one = raw.groupby(["gid", "pid", "market"]).agg(brier=("brier", "mean"), book_brier=("book_brier", "mean")).reset_index()
        base = one if base is None else base
        both = base.merge(one, on=["gid", "pid", "market"], suffixes=("_a", ""))
        out[name] = {}
        for market in ["ALL"] + sorted(one.market.unique()):
            x, z = (both, raw) if market == "ALL" else (both[both.market == market], raw[raw.market == market])
            first = z.sort_values("book").drop_duplicates(["gid", "pid", "market"])   # one bet per player-market
            out[name][market] = {
                "player_markets": len(x), "book_lines": len(z), "brier": round(float(x.brier.mean()), 4),
                "book_brier": round(float(x.book_brier.mean()), 4),
                "d_brier": paired(x.assign(b=x.brier_a), x.assign(b=x.brier), "b"),
                "d_vs_book": paired(x.assign(b=x.book_brier), x.assign(b=x.brier), "b"),
                "filter": {k: {"n": int(v.hit.notna().sum()), "hit": round(float(v.hit.mean()), 4), "roi": round(float(v.profit.mean()), 4)}
                           for k, v in list(first.groupby("decision")) + [("ALL", first)]}}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", required=True, help="name=DIR[:method],... the first is the baseline; method is mc unless given")
    ap.add_argument("--lines", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    data, cache = {}, {}
    for item in a.runs.split(","):
        name, _, where = item.partition("=")
        folder, _, method = where.partition(":")
        if folder not in cache:
            cache[folder] = load(folder)
        data[name] = (cache[folder], method or "mc")
    names = list(data)
    base = data[names[0]][0]
    keys = [k for k, r in base.items() if r["played"] and all(k in d for d, _ in data.values())
            and (r["role"] == "TEAM" or (r["mean"].get("mc") or 0) >= FLOOR.get(k[2], np.inf))]
    report = {"games": len({k[0] for k in keys}), "player_games": len({k[:2] for k in keys if base[k]["role"] != "TEAM"}), "markets": {}}
    scored = {n: score_rows(d, keys, m) for n, (d, m) in data.items()}
    for market in EVENTS:
        block = report["markets"][market] = {}
        b = scored[names[0]][scored[names[0]].market == market].reset_index(drop=True)
        for n in names if len(b) else []:
            s = scored[n][scored[n].market == market].reset_index(drop=True)
            block[n] = {"n": len(s), **{c: round(float(s[c].mean()), 4) for c in METRICS + ("bias", "sd")}, "rmse": round(float(np.sqrt(s.se.mean())), 4),
                        "told": None if s.told.isna().all() else round(float(s.told.mean()), 3),
                        **({f"d_{c}": paired(b, s, c) for c in METRICS} | {"d_rmse": paired_rmse(b, s)} if n != names[0] else {})}
    if a.lines:
        report["books"] = books(data, pd.read_csv(a.lines))
    with open(a.out, "w") as f:
        json.dump(report, f, indent=1)


if __name__ == "__main__":
    main()
