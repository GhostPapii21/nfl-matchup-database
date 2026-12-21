"""Walk-forward check of the map's two green picks. Each week uses only earlier weeks.

    python -m engines.coverage_map.backtest --pbp play_by_play_2026.parquet --roster roster_weekly_2026.parquet --snaps snap_counts_2026.parquet
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from . import model as M


def run(pbp: pd.DataFrame, pos: dict, snaps: pd.DataFrame, first: int = 6) -> pd.DataFrame:
    q = M.targets(pbp, pos)
    out = []
    for w in range(first, int(q.week.max()) + 1):
        past = q[q.week < w]
        g = M.games_played(pbp[pbp.week < w])
        r, dz, dp = M.receivers(past, snaps[snaps.week < w]), M.defense_zones(past, g), M.defense_positions(past, g)
        now = q[q.week == w]
        act = now.groupby(["posteam", "defteam", "receiver_player_id"]).yds.sum().reset_index()
        for (o, d), a in act.groupby(["posteam", "defteam"]):
            a = a.set_index("receiver_player_id").yds        # players with a target that day; no-shows are not scored
            s = M.score(r.loc[r.index.intersection(a.index)], dz, dp, d)
            s = s[(s.tgt5 >= M.MIN_BREAK_TGT) & (s.snap2 >= M.MIN_SNAPS)]        # same pool for picks and comparison
            if s.empty:
                continue
            edge, brk = M.picks(s)
            top = s.base.idxmax()
            for pid in s.index:
                out.append({"week": w, "off": o, "def": d, "pid": pid, "base": s.base[pid], "mult": s.mult[pid], "act": a[pid],
                            "edge": pid == edge, "brk": pid == brk, "top": pid == top, "edge_ok": s.tgt5[pid] >= M.MIN_EDGE_TGT})
    t = pd.DataFrame(out)
    t["beat"] = t.act > t.base
    t["boom"] = (t.act >= 1.5 * t.base) & (t.act >= t.base + 20)
    t["ratio"] = t.act / t.base.clip(lower=1)
    return t


def summary(t: pd.DataFrame, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    res = {}
    for k, pick, pool in (("strong_edge", t.edge, t.edge_ok & ~t.edge), ("breakout", t.brk, ~t.brk & ~t.edge)):
        a, b = t[pick], t[pool]
        d = {"n_picks": int(len(a)), "n_others": int(len(b))}
        for m in ("beat", "boom"):
            x, y = a[m].to_numpy(float), b[m].to_numpy(float)
            bs = [rng.choice(x, len(x)).mean() - rng.choice(y, len(y)).mean() for _ in range(2000)]
            d[m] = {"pick": round(x.mean(), 3), "others": round(y.mean(), 3),
                    "diff_ci95": [round(v, 3) for v in np.percentile(bs, [2.5, 97.5])]}
        d["yds_vs_avg"] = {"pick": round((a.act - a.base).mean(), 1), "others": round((b.act - b.base).mean(), 1)}
        res[k] = d
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbp", required=True)
    ap.add_argument("--roster", required=True)
    ap.add_argument("--snaps", required=True)
    ap.add_argument("--map", default="data/historical/nflverse/pfr_advstats/pfr_gsis_map.csv")
    ap.add_argument("--out")
    a = ap.parse_args()
    pbp = pd.read_parquet(a.pbp, columns=M.PBP_COLS)
    ro = pd.read_parquet(a.roster, columns=["gsis_id", "position", "week"]).dropna().sort_values("week")
    m = pd.read_csv(a.map).dropna(subset=["pfr_id", "gsis_id"])
    snaps = M.offense_snaps(pd.read_parquet(a.snaps), dict(zip(m.pfr_id, m.gsis_id)))
    res = summary(run(pbp, dict(zip(ro.gsis_id, ro.position)), snaps))
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
