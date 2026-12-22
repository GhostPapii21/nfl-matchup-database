"""Does what the finished map shows carry into the next game?

Every kind of finding in postgame.py gets one test on three seasons of maps: what happened in the NEXT game, measured against
what was expected before the finding (so the flagged game itself never sits in the baseline, which would fake a bounce-back). A finding is only called repeating when the 99% interval (ten tests, so a wider bar than
95%) stays on one side of zero and all three seasons agree on the direction. Anything else keeps weight 0 and is said to be unproven.

    for s in 2024 2025 2026: python -m engines.coverage_map.postgame --season $s --work /tmp/cm_$s --records-only /tmp/cm_records
    python -m engines.coverage_map.carryforward --records /tmp/cm_records --out engines/coverage_map/carryforward.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

BOOT = 4000


def tables(records: list[dict], season: int) -> dict[str, pd.DataFrame]:
    """One row per (this game, next game) pair for each test: columns season, cl (what to resample), x, y[, grp]."""
    T = {k: [] for k in ("zone_leak", "zone_leak_updated", "open_not_paid", "left_on_field", "defender_attacked", "blitz", "play_action", "motion",
                         "run_over_expected", "qb_accuracy")}
    by_def, by_off = {}, {}
    for r in sorted(records, key=lambda r: r["week"]):
        by_def.setdefault(r["def"], []).append(r)
        by_off.setdefault(r["off"], []).append(r)
    add = lambda k, cl, x, y: T[k].append((season, f"{season}{cl}", x, y))
    for t, G in by_def.items():
        for a, b in zip(G, G[1:]):
            for z, v in a["zones"].items():
                w = b["zones"][z]
                if v["exp"] is not None:
                    add("zone_leak", t, int(v["tgt"] >= 3 and v["yds"] - v["exp"] >= 25), w["yds"] - v["exp"])
                if v["exp"] is not None and w["exp"] is not None:
                    add("zone_leak_updated", t, int(v["tgt"] >= 3 and v["yds"] - v["exp"] >= 25), w["yds"] - w["exp"])
            for k in ("blitz", "play_action", "motion"):
                if a["splits"].get(k) and b["splits"].get(k):
                    add(k, t, a["splits"][k]["gap"], b["splits"][k]["gap"])
            ry = [sum(q["ryoe"] or 0 for q in r["rb"]) / max(1, sum(q["att"] for q in r["rb"])) if r["rb"] else None for r in (a, b)]
            if None not in ry:
                add("run_over_expected", t, *ry)
            if a["qb"] and b["qb"] and None not in (a["qb"]["cpoe"], b["qb"]["cpoe"]):
                add("qb_accuracy", t, a["qb"]["cpoe"], b["qb"]["cpoe"])
        seen: dict[str, list] = {}
        for i, a in enumerate(G):                                   # a defender against his own average before this game
            nxt = {p["name"]: p for p in G[i + 1]["dfs"]} if i + 1 < len(G) else {}
            for p in a["dfs"]:
                h = seen.setdefault(p["name"], [])
                if p["name"] in nxt and len(h) >= 2:
                    add("defender_attacked", p["name"], int(p["tgt"] >= 5 and p["yds"] >= 50), nxt[p["name"]]["yds"] - np.mean(h))
                h.append(p["yds"])
    for G in by_off.values():
        for a, b in zip(G, G[1:]):
            nxt = {p["pid"]: p for p in b["rec"]}
            for p in a["rec"]:
                n = nxt.get(p["pid"])
                if n is None or p["base"] is None or p["tgt"] < 4:
                    continue
                y = n["yds"] - p["base"]
                if p["sep"] is not None and p["yds"] < p["base"]:    # both groups fell short; only one of them was open
                    add("open_not_paid", p["pid"], int(p["open"]), y)
                add("left_on_field", p["pid"], int(p["left"] >= 25), y)
    return {k: pd.DataFrame(v, columns=["season", "cl", "x", "y"]) for k, v in T.items()}


def _stat(x, y, flag):
    if flag:
        return y[x == 1].mean() - y[x == 0].mean() if 0 < x.sum() < len(x) else np.nan
    return np.corrcoef(x, y)[0, 1]


def test(d: pd.DataFrame, flag: bool, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    x, y = d.x.to_numpy(float), d.y.to_numpy(float)
    idx = [g.to_numpy() for _, g in pd.Series(np.arange(len(d))).groupby(d.cl.to_numpy())]
    # resample whole teams or players: with sums per cluster this is one matrix product instead of a Python loop
    f = (lambda i: [(x[i] == 1).sum(), y[i][x[i] == 1].sum(), (x[i] == 0).sum(), y[i][x[i] == 0].sum()]) if flag else \
        (lambda i: [len(i), x[i].sum(), y[i].sum(), (x[i] ** 2).sum(), (y[i] ** 2).sum(), (x[i] * y[i]).sum()])
    S = np.array([f(i) for i in idx], float)
    W = rng.multinomial(len(idx), np.full(len(idx), 1 / len(idx)), size=BOOT) @ S
    if flag:
        b = W[:, 1] / W[:, 0] - W[:, 3] / W[:, 2]
    else:
        n, sx, sy, xx, yy, xy = W.T
        b = (n * xy - sx * sy) / np.sqrt((n * xx - sx ** 2) * (n * yy - sy ** 2))
    lo, hi = np.nanpercentile(b, [0.5, 99.5])
    by = {int(s): round(float(_stat(g.x.to_numpy(float), g.y.to_numpy(float), flag)), 3) for s, g in d.groupby("season")}
    return {"n": len(d), "flagged": int(x.sum()) if flag else None, "effect": round(float(_stat(x, y, flag)), 3), "ci99": [round(float(lo), 3), round(float(hi), 3)],
            "by_season": by, "repeats": bool((lo > 0 or hi < 0) and len(set(np.sign(list(by.values())))) == 1)}


def plain(f: Path) -> str:
    """The verdicts in two sentences, for the page, the briefs and the recall notes."""
    if not f.exists():
        return "Whether these repeat has not been tested."
    d = json.loads(f.read_text())
    t, span = d["tests"], f"{d['seasons'][0]} to {d['seasons'][-1]}"
    z = t["zone_leak"]
    lead = (f"Tested on {span}: after a zone leaks, it gives up about {z['effect']:.0f} more yards than before in the next game"
            + (", and the season average already picks that up" if t["zone_leak_updated"]["effect"] <= 0 else "") + ".") if z["repeats"] else \
        f"Tested on {span}: a zone leak did not reliably repeat."
    rest = [v["label"].lower() for k, v in t.items() if not k.startswith("zone_leak") and v["repeats"]]
    return lead + (f" Also repeats: {', '.join(rest)}." if rest else " Nothing else listed here was shown to repeat, so read it as what happened, not what will happen.")


LABEL = {"zone_leak": ("A zone that leaked", "yards the next game over the average before the leak, against zones that did not leak"),
         "zone_leak_updated": ("The same leak once the season average includes it", "yards the next game over the updated average, against zones that did not leak"),
         "open_not_paid": ("Open but not paid", "yards the next game against his average before the finding, against receivers who also fell short but were not open"),
         "left_on_field": ("Catchable yards left on the field", "yards the next game against his average before the finding, against receivers who left little"),
         "defender_attacked": ("A defender who was attacked", "yards allowed the next game against his average before the finding, against other defenders"),
         "blitz": ("The blitz gap", "correlation with the same defense's gap in its next game"),
         "play_action": ("The play-action gap", "correlation with the same defense's gap in its next game"),
         "motion": ("The motion gap", "correlation with the same defense's gap in its next game"),
         "run_over_expected": ("Rush yards over expected allowed", "correlation with the same defense's next game"),
         "qb_accuracy": ("Completions over expected allowed", "correlation with the same defense's next game")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    parts = [tables(d["records"], d["season"]) for d in (json.loads(f.read_text()) for f in sorted(a.records.glob("20*.json")))]
    res = {}
    for k, (label, unit) in LABEL.items():
        d = pd.concat([p[k] for p in parts], ignore_index=True)
        r = test(d, flag=set(d.x.unique()) <= {0, 1})
        up = r["effect"] > 0
        r["verdict"] = ("repeats" if up else "goes the other way") if r["repeats"] else "not proven to repeat"
        res[k] = {"label": label, "measure": unit, **r}
        print(f"{label:36s} n={r['n']:6d} flagged={r['flagged']}  {r['effect']:+.3f}  99% {r['ci99']}  {r['by_season']}  {r['verdict']}")
    if a.out:
        a.out.write_text(json.dumps({"seasons": sorted({int(s) for r in res.values() for s in r["by_season"]}), "tests": res}, indent=1) + "\n")


if __name__ == "__main__":
    main()
