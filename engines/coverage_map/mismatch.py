"""Which receiver, tight end or back is likely to draw this defense's weak defenders.

soft = what the men likely near him allow a game against the average starter at their positions, weighted by the coverage estimate (1.2 = 20%
more than average). A defender with too few throws counts as average. This shows where to look. It has not been shown to predict yards:
`python -m engines.coverage_map.mismatch` tests it on earlier weeks only (mismatch_check.json).
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from . import defenders as DE
from . import layers as Y
from . import model as M

SOFT = 1.10               # his likely coverage has to give up at least this much more than average
NEAR = 0.15               # the named defender has to be this likely to be near him
MIN_TARGETS5 = 2.0        # and he has to be thrown at
VERDICT = Path(__file__).with_name("mismatch_check.json")


def softness(l7s: list) -> np.ndarray:
    """Each defender's yards a game over his position's average; 1 when he has too few throws to judge."""
    return np.array([x["ypg"] / x["avg"] if x and "avg" in x else 1.0 for x in l7s])


def find(defenses: dict, offenses: dict, shares: dict) -> dict:
    """{defense: {offense: {"all": {spot: [soft, defender spot, % likely near him]}, "top": [spots worth highlighting, one a position: softest coverage times targets]}}}"""
    out = {}
    for d, by_off in shares.items():
        P = defenses[d]["players"]
        out[d] = {}
        for o, rows in by_off.items():
            O, al = offenses[o]["players"], {}
            for k, (spots, s) in rows.items():
                r = softness([P[x].get("l7") for x in spots])
                i = int(np.argmax(np.where(s >= NEAR, s * (r - 1), -1)))
                if s[i] >= NEAR and r[i] > 1:
                    al[k] = [round(float(s @ r), 2), spots[i], int(round(100 * s[i]))]
            top = []
            for pos in M.POS:
                ok = [k for k, v in al.items() if O[k]["pos"] == pos and v[0] >= SOFT and O[k].get("tgt5", 0) >= MIN_TARGETS5]
                if ok:
                    top.append(max(ok, key=lambda k: (al[k][0] - 1) * O[k]["tgt5"]))
            out[d][o] = {"all": al, "top": top}
    return out


def plain() -> str:
    if not VERDICT.exists():
        return ""
    v = json.loads(VERDICT.read_text())
    lo, hi = v["gap_ci95"]
    return (f"Tested on {v['n']:,} player-games from {v['seasons'][0]} and {v['seasons'][1]}: players with the softest coverage did not reliably beat their own average "
            f"({v['soft_vs_own']:+.1f} yards against {v['rest_vs_own']:+.1f} for everyone else; the gap could be anywhere from {lo:+.1f} to {hi:+.1f}). Use it as a place to look, not a pick.")


def check(L: dict, pfr: dict, snaps: dict, gsis_by_pfr: dict, group_by_id: dict, first_week: int = 6) -> dict:
    """Softest quarter of receivers at each position each week against the rest: yards minus his own average so far. Coverage shares, defender form
    and zone mix all come from earlier weeks. 95% interval resamples defense-games."""
    C, rows = Y.credits(L, group_by_id), []
    for S, P in pfr.items():
        q = L["q"][L["q"].season == S]
        off = M.offense_snaps(snaps[S], gsis_by_pfr)
        side = snaps[S].assign(g=snaps[S].pfr_player_id.map(gsis_by_pfr)).dropna(subset=["g"])
        P = P[P.game_type == "REG"].assign(gsis_id=lambda d: d.pfr_player_id.map(gsis_by_pfr)).dropna(subset=["gsis_id"])
        for w in range(first_week, int(P.week.max()) + 1):
            T = Y.cover_tables(C[(C.season < S) | ((C.season == S) & (C.week < w))])
            l7 = DE.recent(P[P.week < w], gsis_by_pfr)
            for g in DE.GROUPS:
                men = [x for i, x in l7.items() if group_by_id.get(i) == g and x["g"] >= DE.MIN_GAMES and x["tgt"] >= DE.MIN_TARGETS and x["to"] >= w - 3]
                avg = float(np.mean([x["ypg"] for x in men]))
                for i, x in l7.items():
                    if group_by_id.get(i) == g and x["g"] >= DE.MIN_GAMES and x["tgt"] >= DE.MIN_TARGETS:
                        x["avg"] = avg
            rec = M.receivers(q[q.week < w], off[off.week < w])
            rec = rec[(rec.g >= 4) & (rec.tgt >= 3) & (rec.last_week >= w - 4)]
            now = q[q.week == w]
            y, played = now.groupby("receiver_player_id").yds.sum(), set(off[off.week == w].receiver_player_id)
            team, act = side[side.week == w].groupby("g").team.first(), P[P.week == w].groupby("team").gsis_id.agg(list)
            for o, d in now.groupby("posteam").defteam.first().items():
                men = [i for i in act.get(d, []) if i in group_by_id and i in l7]
                if len(men) < 6:
                    continue
                r = softness([l7[i] for i in men])
                Z = {p: Y.zone_shares(T, [(i, group_by_id[i], l7[i]["tpg"]) for i in men], p) for p in M.POS}
                for i, x in rec[[team.get(i) == o and i in played for i in rec.index]].iterrows():
                    rows.append((S, w, d, x.pos, float(y.get(i, 0)) - x.yds, float(x[M.ZONES].to_numpy(float) @ Z[x.pos] @ r)))
    R = pd.DataFrame(rows, columns=["season", "week", "d", "pos", "diff", "soft"])
    t = (R.groupby(["season", "week", "pos"]).soft.rank(pct=True) > .75).to_numpy()
    ids, y = pd.factorize(R.season.astype(str) + "_" + R.week.astype(str) + R.d)[0], R["diff"].to_numpy(float)
    A = np.stack([np.bincount(ids, v) for v in (t * y, t * 1.0, ~t * y, ~t * 1.0)], axis=1)
    D = np.random.default_rng(7).multinomial(len(A), np.full(len(A), 1 / len(A)), size=4000) @ A
    return {"seasons": sorted(int(s) for s in pfr), "from_week": first_week, "n": len(R), "n_soft": int(t.sum()), "soft_vs_own": round(float(y[t].mean()), 1),
            "rest_vs_own": round(float(y[~t].mean()), 1), "gap_ci95": [round(float(v), 1) for v in np.percentile(D[:, 0] / D[:, 1] - D[:, 2] / D[:, 3], [2.5, 97.5])]}


def main():
    from .build import NFLVERSE, ROOT, id_map
    ap = argparse.ArgumentParser(description="Do players who draw weak defenders beat their own average?")
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args()
    was = a.season - 1
    for name, path in ((f"roster_{was}", f"weekly_rosters/roster_weekly_{was}"), (f"snaps_{was}", f"snap_counts/snap_counts_{was}")):
        if not (a.work / f"{name}.parquet").exists():
            urllib.request.urlretrieve(f"{NFLVERSE}/{path}.parquet", a.work / f"{name}.parquet")
    pos = {}
    for f in (f"roster_{was}", "roster"):
        ro = pd.read_parquet(a.work / f"{f}.parquet").dropna(subset=["gsis_id"]).sort_values("week")
        pos |= dict(zip(ro.gsis_id, ro.position))
    snaps = {was: pd.read_parquet(a.work / f"snaps_{was}.parquet"), a.season: pd.read_parquet(a.work / "snaps.parquet")}
    pfr = {was: pd.read_parquet(ROOT / f"data/historical/nflverse/pfr_advstats/advstats_week_def_{was}.parquet"), a.season: pd.read_parquet(a.work / "pfr.parquet")}
    group = Y.groups(snaps[was], id_map()) | Y.groups(snaps[a.season], id_map())
    r = check(Y.load(a.work, pos), pfr, snaps, id_map(), group)
    VERDICT.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
