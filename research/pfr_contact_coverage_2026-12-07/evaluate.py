"""Held-out test: do PFR contact / tackling / coverage features improve the post-game learner?

    python -m research.pfr_contact_coverage_2026-12-07.evaluate   (or: python research/pfr_contact_coverage_2026-12-07/evaluate.py)

Same walk-forward learner as postgame_review.run (fit on weeks < w, predict week w). Compared:
  base            = the current feature groups (production)
  base + group    = one PFR group added
  base + all PFR  = all three PFR groups
Scored out of sample on 2026 (wk4-12) and on the untouched-for-choices eval slice 2026 wk8-12:
  MAE of the learned median vs actual (gain vs base, bootstrap 95% CI over games),
  and, where a FanDuel line exists, how often the learned number is on the right side of the line.
A group "HELPS" only if the eval-slice CI is above 0 in a market. Nothing here changes production.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from postgame_review import evaluate as EV  # noqa: E402
from postgame_review import features as FE  # noqa: E402
from postgame_review import learn as L  # noqa: E402
from postgame_review import run as R  # noqa: E402

OUT = Path(__file__).resolve().parent
CACHE = Path("/tmp/postgame_cache/pfr_eval_F.pkl")
MARKETS = ["rec_yds", "receptions", "rush_yds", "pass_yds", "combined_yds"]


def base_frame():
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    from postgame_review import attribute as AT, grade as GR
    G = GR.build()
    A = AT.attribute(G.drop(columns=["q"]))
    F = FE.build(A)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(F))
    return F


def side_hit(d):
    m = d.line.notna() & (d.actual != d.line)
    x = d[m]
    return float((np.sign(x.adj_med - x.line) == np.sign(x.actual - x.line)).mean()) if len(x) else np.nan, int(m.sum())


def main():
    F = FE.pfr_features(base_frame())
    variants = {"base": FE.GROUPS}
    for g in FE.PFR_GROUPS:
        variants[f"base+{g}"] = {**FE.GROUPS, g: FE.PFR_GROUPS[g]}
    variants["base+all_pfr"] = {**FE.GROUPS, **FE.PFR_GROUPS}
    W = {}
    for name, groups in variants.items():
        w, c = L.walk_forward(F, groups=groups, markets=MARKETS, log_coefs=True)
        W[name] = w.assign(adj_med=R.fast_adj_med(w))
        if name == "base+all_pfr":
            c.to_csv(OUT / "refits_all_pfr.csv", index=False, float_format="%.5f")
    rows = []
    b = W["base"]
    for name in variants:
        if name == "base":
            continue
        v = W[name]
        for sl, m0 in (("2026_wk4_12", (b.season == 2026)), ("eval_2026_wk8_12", (b.season == 2026) & (b.week >= 8))):
            for mk in MARKETS:
                m = m0 & b.played.astype(bool) & (b.market == mk)
                if not m.any():
                    continue
                d = pd.DataFrame({"game_id": b.game_id[m], "v": ((b.actual - b.adj_med).abs() - (v.actual - v.adj_med).abs())[m]})
                lo, hi = EV.boot_ci(d, lambda x: x.v.mean())
                sh_b, n_l = side_hit(b[m])
                sh_v, _ = side_hit(v[m])
                rows.append(dict(variant=name, slice=sl, market=mk, n=int(m.sum()), games=int(d.game_id.nunique()),
                                 mae_base=float((b.actual - b.adj_med).abs()[m].mean()), mae_variant=float((v.actual - v.adj_med).abs()[m].mean()),
                                 gain=float(d.v.mean()), ci_lo=lo, ci_hi=hi, n_with_line=n_l, side_hit_base=sh_b, side_hit_variant=sh_v,
                                 verdict="HELPS" if lo > 0 else ("HURTS" if hi < 0 else "NOT PROVEN")))
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "results.csv", index=False, float_format="%.4f")
    # raw signal check: do the features line up with the base learner's remaining error at all? (2026 OOS)
    o = b[(b.season == 2026) & b.played.astype(bool)].copy()
    o["resid_after_base"] = np.log((o.actual.clip(lower=0) + o.market.map(FE.K)) / (o.adj_med.clip(lower=0) + o.market.map(FE.K)))
    cors = []
    for grp in FE.PFR_MARKETS.values():
        for c, mks in grp.items():
            for mk in mks:
                x = o[o.market == mk].join(F[[c]], rsuffix="_pfr")
                x = x[x[c + "_pfr"] != 0] if c + "_pfr" in x else x
                col = c + "_pfr" if c + "_pfr" in x else c
                if len(x) > 30:
                    cors.append(dict(feature=c, market=mk, n=len(x), corr_with_remaining_error=float(np.corrcoef(x[col], x.resid_after_base)[0, 1])))
    pd.DataFrame(cors).to_csv(OUT / "feature_vs_remaining_error.csv", index=False, float_format="%.4f")
    cov = {c: dict(nonzero_share=float((F[c] != 0).mean())) for g in FE.PFR_GROUPS.values() for c in g}
    (OUT / "results.json").write_text(json.dumps(dict(feature_coverage=cov, rows=len(F)), indent=1))
    pd.set_option("display.width", 220)
    print(res.round(3).to_string())
    print(pd.DataFrame(cors).round(3).to_string())


if __name__ == "__main__":
    main()
