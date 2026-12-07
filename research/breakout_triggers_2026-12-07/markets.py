"""Rank markets by how the model did on the graded games (2026 weeks 10-13).

python research/breakout_triggers_2026-12-07/markets.py --out /tmp/bt/out

A. Packet projections vs the FanDuel main line, every game with a pre-kickoff packet (grading/results/*.jsonl written by
   `python -m grading.grade --game <id> --write` for all 56 wk10-13 games; 42 have FanDuel props). The model's side is
   the sign of (packet baseline - line). Hit rate excludes pushes; ROI is flat stake at the saved pre-kick price.
B. Week-13 action reads with FanDuel ladders (parlay reads saved before the 1 PM and late windows): every priced rung
   graded, by rung (line-20 .. line+20, 60+..100+) and by action (AGREE / STEP_UP / FADE).
C. Anytime TD, 2+ TD, passing yards: we have no saved pre-game model probabilities for them on these games, so they are
   listed as "not testable yet" with what exists (Rico's own slip legs).
"""
from __future__ import annotations

import argparse
import glob
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import games, names, norm, team_env  # noqa: E402

READS = ["/mnt/project-files/parlay-reads-2026-12-05/sunday_w13_1pm/reads.csv",
         "/mnt/project-files/parlay-reads-2026-12-05/sunday_w13_late/reads.csv"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def payout(a):
    a = np.asarray(a, dtype=float)
    return np.where(a > 0, a / 100, 100 / -a)


def summarize(d: pd.DataFrame, by: list[str], min_n=0) -> pd.DataFrame:
    out = []
    for k, g in d.groupby(by, dropna=False):
        n = len(g)
        w = int(g.win.sum())
        lo, hi = wilson(w, n)
        be = (1 / (1 + payout(g.price))).mean() if "price" in g else np.nan
        out.append({**dict(zip(by, k if isinstance(k, tuple) else (k,))), "n": n, "games": g.game_id.nunique(),
                    "hit": w / n if n else np.nan, "ci_lo": lo, "ci_hi": hi, "break_even": be,
                    "roi": g.ret.mean() if "ret" in g else np.nan,
                    "call": ("too thin" if n < 100 else ("clearly below break-even" if hi < be else
                             ("clearly above break-even" if lo > be else "can't tell yet")))})
    return pd.DataFrame(out)


def part_a() -> pd.DataFrame:
    rows = []
    for f in glob.glob("grading/results/2026_1[0-3]_*.jsonl"):
        if f.endswith(".research.jsonl"):
            continue
        for line in open(f):
            j = json.loads(line)
            if j.get("kind") == "flagged_prop" and j.get("book") == "fanduel":
                rows.append(j)
    d = pd.json_normalize(rows)
    d = d[d.result.isin(["win", "loss"])].copy()
    d["week"] = d.game_id.str[5:7].astype(int)
    d["win"] = (d.result == "win").astype(int)
    d["price"] = pd.to_numeric(d["bet_price.value"], errors="coerce").fillna(-110)
    d["ret"] = np.where(d.win == 1, payout(d.price), -1.0)
    d["line"] = pd.to_numeric(d["bet_line.value"], errors="coerce")
    d["proj"] = pd.to_numeric(d["projection.value"], errors="coerce")
    d["gap_pct"] = (d.proj - d.line).abs() / d.line.clip(lower=1)
    d["gap"] = pd.cut(d.gap_pct, [-1, .10, .25, 9], labels=["<10%", "10-25%", "25%+"])
    nm = names()
    nm["nkey"] = nm.name.map(norm)
    pos = nm.dropna(subset=["nkey"]).drop_duplicates("nkey").set_index("nkey").position
    d["pos"] = d.player.map(norm).map(pos).replace({"FB": "RB"})
    env = team_env(games())
    d = d.merge(env[["game_id", "team", "team_spread", "implied_tt", "dome"]], on=["game_id", "team"], how="left")
    d["role"] = np.select([d.team_spread <= -3, d.team_spread >= 3], ["favorite 3+", "underdog 3+"], "close game")
    d["team_total"] = pd.cut(d.implied_tt, [0, 20, 24, 99], labels=["<20", "20-24", "24+"])
    return d


def part_b() -> pd.DataFrame:
    pg = pd.read_parquet("/tmp/bt/out/player_games.parquet")
    pg = pg[(pg.season == 2026) & (pg.week == 13)]
    act = {(norm(r.name), s): getattr(r, s) for r in pg.itertuples() for s in ("rec_yds", "rush_yds", "rec")}
    rows = []
    for f in READS:
        r = pd.read_csv(f)
        for x in r.to_dict("records"):
            stat = {"rec_yds": "rec_yds", "rush_yds": "rush_yds", "receptions": "rec"}.get(x["stat"])
            a = act.get((norm(x["player"]), stat))
            if a is None or stat is None:
                continue
            for rung in ["line-20", "line-10", "main", "line+10", "line+20"]:
                if pd.notna(x.get(f"{rung}_price")) and pd.notna(x.get(f"{rung}_rung")):
                    rows.append({"game_id": x["game"], "player": x["player"], "stat": x["stat"], "action": x["action"],
                                 "rung": rung, "line": x[f"{rung}_rung"], "price": x[f"{rung}_price"],
                                 "read": x[f"{rung}_read"], "actual": a})
            for k in ["60+", "70+", "80+", "90+", "100+"]:
                if pd.notna(x.get(f"{k}_price")):
                    rows.append({"game_id": x["game"], "player": x["player"], "stat": x["stat"], "action": x["action"],
                                 "rung": k, "line": float(k[:-1]) - .5, "price": x[f"{k}_price"], "read": x[f"{k}_read"],
                                 "actual": a})
    d = pd.DataFrame(rows).drop_duplicates(["game_id", "player", "stat", "rung", "line"])
    d["win"] = (d.actual > d.line).astype(int)
    d["ret"] = np.where(d.win == 1, payout(d.price), -1.0)
    d["implied"] = 1 / (1 + payout(d.price))
    d["value"] = np.where(d.read > d.implied, "our read above price", "our read at/below price")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    pd.set_option("display.width", 220)
    A = part_a()
    print("A: FanDuel props graded:", len(A), "games", A.game_id.nunique(), "weeks", sorted(A.week.unique()))
    tabs = {}
    for name, by in [("market", ["market_type"]), ("market_side", ["market_type", "side"]), ("position", ["market_type", "pos"]),
                     ("gap", ["market_type", "gap"]), ("role", ["market_type", "role"]), ("team_total", ["market_type", "team_total"]),
                     ("week", ["week"]), ("all", ["kind"])]:
        t = summarize(A, by)
        tabs[f"A_{name}"] = t
        print(f"\n== A by {name}\n", t.round(3).to_string(index=False))
    B = part_b()
    print("\nB: week-13 ladder rungs graded:", len(B), "games", B.game_id.nunique())
    for name, by in [("rung", ["stat", "rung"]), ("action", ["action"]), ("action_rung", ["action", "rung"]),
                     ("value", ["value"]), ("value_rung", ["value", "rung"])]:
        t = summarize(B, by)
        t["implied"] = [B.groupby(by).implied.mean().get(tuple(r[c] for c in by) if len(by) > 1 else r[by[0]]) for _, r in t.iterrows()]
        tabs[f"B_{name}"] = t
        print(f"\n== B by {name}\n", t.round(3).to_string(index=False))
    with open(f"{a.out}/markets.json", "w") as fh:
        json.dump({k: v.round(4).to_dict("records") for k, v in tabs.items()}, fh, indent=1, default=str)
    A.to_csv(f"{a.out}/A_props_graded.csv", index=False)
    B.to_csv(f"{a.out}/B_rungs_graded.csv", index=False)


if __name__ == "__main__":
    main()
