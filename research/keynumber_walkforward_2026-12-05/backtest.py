"""Walk-forward check of betmath.keynumbers against the smooth-normal baseline the brief warns about.

For each test season S (2016-2025) the margin and total distributions are built ONLY from games played before
S's first game (min season = S - 10). Every game in S is scored at its closing spread / total:
  - exact-margin log loss (probability given to the margin that happened)
  - 3-way (win / push / lose) log loss for the favourite laying the spread, and for the over at the total
  - push calibration on the key numbers: predicted vs actual push rate at spreads 3 and 7, totals 41/43/44/47/51
  - Wong teaser legs: predicted vs actual cover rate after +6
"key" = default ratio method, "kernel" = local empirical method. Baseline: normal(mean = spread, sd 13.5) / normal(mean = total, sd 13.0) discretized to whole points.
Note: nflverse lines are a single pre-game snapshot, so this checks the SHAPE given a line, not any betting edge.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from betmath import keynumbers as kn  # noqa: E402

OUT = Path(__file__).resolve().parent
EPS = 1e-9
NAMES = ("key", "kernel", "normal")  # key = default ratio method


def normal_side(s):
    return kn._normal_pmf(s, kn.SIDE_SD, -70, 70)


def normal_total(t):
    return kn._normal_pmf(t, kn.TOTAL_SD, 0, 120)


def ll(p):
    return -math.log(max(p, EPS))


def main():
    import pandas as pd
    allg = pd.read_csv(kn.GAMES_CSV, usecols=["season", "gameday", "spread_line", "total_line", "result", "total"])
    allg = allg.dropna()
    agg = defaultdict(lambda: defaultdict(float))
    calib = defaultdict(lambda: defaultdict(float))
    per_season = {}
    for S in range(2016, 2026):
        test = allg[allg.season == S]
        start = test.gameday.min()
        train = kn.load_games(min_season=S - 10, before=start)
        side_cache, tot_cache = {}, {}
        m = defaultdict(float)
        for r in test.itertuples():
            s, t = float(r.spread_line), float(r.total_line)
            # favourite perspective (spread > 0 = home favoured, result = home margin)
            fs, fm = (s, int(r.result)) if s >= 0 else (-s, -int(r.result))
            if fs not in side_cache:
                side_cache[fs] = (kn.margin_pmf(fs, train)["pmf"], kn.margin_pmf(fs, train, method="kernel")["pmf"],
                                  normal_side(fs))
            if t not in tot_cache:
                tot_cache[t] = (kn.total_pmf(t, train)["pmf"], kn.total_pmf(t, train, method="kernel")["pmf"],
                                normal_total(t))
            for name, pmf in zip(NAMES, side_cache[fs]):
                m[f"{name}_margin_ll"] += ll(pmf.get(fm, 0))
                sp = kn.side_probs(pmf, -fs)
                out = "win" if fm - fs > 0 else "push" if fm == fs else "lose"
                m[f"{name}_side3_ll"] += ll(sp[out])
                if fs in (3.0, 7.0):
                    calib[f"push_at_{int(fs)}"][f"{name}_pred"] += sp["push"]
                if 7.5 <= fs <= 8.5:  # favourite teased down 6
                    calib["teaser_fav_7.5_8.5"][f"{name}_pred"] += kn.side_probs(pmf, -fs + 6)["win"]
                if 1.5 <= fs <= 2.5:  # underdog of this game teased up 6
                    dog = {-k: v for k, v in pmf.items()}
                    calib["teaser_dog_1.5_2.5"][f"{name}_pred"] += kn.side_probs(dog, fs + 6)["win"]
            for name, pmf in zip(NAMES, tot_cache[t]):
                pts = int(r.total)
                m[f"{name}_points_ll"] += ll(pmf.get(pts, 0))
                tp = kn.total_probs(pmf, t, "over")
                out = "win" if pts > t else "push" if pts == t else "lose"
                m[f"{name}_total3_ll"] += ll(tp[out])
                if t in (41.0, 43.0, 44.0, 47.0, 51.0):
                    calib["push_on_key_totals"][f"{name}_pred"] += tp["push"]
            if fs in (3.0, 7.0):
                calib[f"push_at_{int(fs)}"]["actual"] += fm == fs
                calib[f"push_at_{int(fs)}"]["n"] += 1
            if 7.5 <= fs <= 8.5:
                calib["teaser_fav_7.5_8.5"]["actual"] += fm - fs + 6 > 0
                calib["teaser_fav_7.5_8.5"]["n"] += 1
            if 1.5 <= fs <= 2.5:
                calib["teaser_dog_1.5_2.5"]["actual"] += -fm + fs + 6 > 0
                calib["teaser_dog_1.5_2.5"]["n"] += 1
            if t in (41.0, 43.0, 44.0, 47.0, 51.0):
                calib["push_on_key_totals"]["actual"] += int(r.total) == t
                calib["push_on_key_totals"]["n"] += 1
            m["n"] += 1
        per_season[S] = {k: round(v / m["n"], 4) if k != "n" else int(v) for k, v in m.items()}
        for k, v in m.items():
            agg[k][S] = v
    n = sum(agg["n"].values())
    summary = {k: round(sum(v.values()) / n, 4) for k, v in agg.items() if k != "n"}
    summary["n_games"] = int(n)
    seasons_key_better = {f"{k}_vs_{b}": sum(per_season[S][f"key_{k}"] < per_season[S][f"{b}_{k}"] for S in per_season)
                          for k in ("margin_ll", "side3_ll", "points_ll", "total3_ll") for b in ("normal", "kernel")}
    cal = {k: {"n": int(v["n"]), "actual": round(v["actual"] / v["n"], 4),
               "key_pred": round(v["key_pred"] / v["n"], 4), "kernel_pred": round(v["kernel_pred"] / v["n"], 4), "normal_pred": round(v["normal_pred"] / v["n"], 4),
               "se_actual": round(math.sqrt(max(v["actual"] / v["n"] * (1 - v["actual"] / v["n"]), 1e-9) / v["n"]), 4)}
           for k, v in calib.items()}
    res = {"test_seasons": "2016-2025 (walk-forward, train = prior 10 seasons)", "summary_mean_log_loss": summary,
           "seasons_where_key_beats_normal(of 10)": seasons_key_better, "calibration": cal, "per_season": per_season}
    (OUT / "results.json").write_text(json.dumps(res, indent=2))
    print(json.dumps({k: res[k] for k in ("summary_mean_log_loss", "seasons_where_key_beats_normal(of 10)", "calibration")}, indent=2))


if __name__ == "__main__":
    main()
