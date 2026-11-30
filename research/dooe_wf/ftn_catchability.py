"""Eq J test: does FTN catchability (two-stage completion = P(catchable) x P(catch | catchable)) predict
completions out of sample better than the single-stage completion model?

Chronological, week by week: everything is estimated on targets strictly before the week's first kickoff and
scored on that week's targets. Both models share a league air-yards baseline (logit by depth bucket) and add
empirical-Bayes shrunk passer and receiver effects (one Newton step from the baseline, prior precision K).
  single    logit P(cmp)             = b(ay) + u_qb + v_rec
  two-stage logit P(catchable)       = c(ay) + u_qb^c + v_rec^c
            logit P(cmp | catchable) = h(ay) + u_qb^h + v_rec^h ; P(cmp | uncatchable) = league rate by depth
Uses only FTN fields known after the play for TRAINING; the predictive inputs are passer, receiver and air yards,
which the simulator draws itself. Development 2025 wks 10-18 (FTN 2025 only), evaluation 2026 wks 4-12.

    PYTHONPATH=. python research/dooe_wf/ftn_catchability.py --out runs/dooe_wf_bench/ftn_catchability.json
"""
import argparse, json, os
import numpy as np, pandas as pd
from scipy.special import expit, logit

from engines.spatial import data as SD

BINS = [-99, 0, 5, 10, 15, 20, 30, 99]
K = 30.0


def base_rate(tr, col):
    return tr.groupby("ab")[col].mean().clip(0.02, 0.98)


def eb(tr, p0, col, key):
    r = (tr[col].values - p0)
    w = p0 * (1 - p0)
    g = pd.DataFrame({"k": tr[key].values, "r": r, "w": w}).groupby("k").sum()
    return (g.r / (g.w + K)).to_dict()


def predict_single(tr, te):
    b = base_rate(tr, "cmp")
    p0 = tr.ab.map(b).values
    uq = eb(tr, p0, "cmp", "passer_player_id")
    # receiver effect estimated after the passer effect
    p1 = expit(logit(p0) + tr.passer_player_id.map(uq).fillna(0).values)
    vr = eb(tr, p1, "cmp", "receiver_player_id")
    e = logit(te.ab.map(b).fillna(tr.cmp.mean()).values) + te.passer_player_id.map(uq).fillna(0).values \
        + te.receiver_player_id.map(vr).fillna(0).values
    return expit(e)


def predict_two(tr, te):
    trc = tr[tr.catch_ok.notna()].copy()
    trc["c"] = trc.catch_ok.astype(float)
    bc = base_rate(trc, "c")
    p0 = trc.ab.map(bc).values
    uq = eb(trc, p0, "c", "passer_player_id")
    p1 = expit(logit(p0) + trc.passer_player_id.map(uq).fillna(0).values)
    vr = eb(trc, p1, "c", "receiver_player_id")
    h = trc[trc.c == 1]
    bh = base_rate(h, "cmp")
    q0 = h.ab.map(bh).values
    vh = eb(h, q0, "cmp", "receiver_player_id")
    q1 = expit(logit(q0) + h.receiver_player_id.map(vh).fillna(0).values)
    uh = eb(h, q1, "cmp", "passer_player_id")
    un = trc[trc.c == 0].groupby("ab").cmp.mean().clip(0.0, 0.5)
    pc = expit(logit(te.ab.map(bc).fillna(trc.c.mean()).values) + te.passer_player_id.map(uq).fillna(0).values
               + te.receiver_player_id.map(vr).fillna(0).values)
    ph = expit(logit(te.ab.map(bh).fillna(h.cmp.mean()).values) + te.receiver_player_id.map(vh).fillna(0).values
               + te.passer_player_id.map(uh).fillna(0).values)
    pu = te.ab.map(un).fillna(0.02).values
    return pc * ph + (1 - pc) * pu


def score(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return dict(brier=float(((p - y) ** 2).mean()), logloss=float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t = SD.targets(with_ftn=True)
    t = t[t.season_type == "REG"].copy() if "season_type" in t else t
    t = t[t.air_yards.notna() & t.passer_player_id.notna() & t.receiver_player_id.notna()].copy()
    t["ab"] = pd.cut(t.air_yards, BINS).astype(str)
    t["catch_ok"] = t.is_catchable_ball.map({True: 1.0, False: 0.0, 1: 1.0, 0: 0.0})
    blocks = {"development_2025_w10_18": [(2025, w) for w in range(10, 19)],
              "evaluation_2026_w4_12": [(2026, w) for w in range(4, 13)]}
    out = {"K_prior_precision": K, "air_yard_bins": BINS}
    rng = np.random.default_rng(5)
    for blk, weeks in blocks.items():
        rows = []
        for s, w in weeks:
            te = t[(t.season == s) & (t.week == w)]
            if not len(te):
                continue
            cut = te.game_date.min()
            tr = t[(t.game_date < cut) & (t.season >= 2025)]     # FTN exists from 2025
            rows.append(pd.DataFrame(dict(game_id=te.game_id.values, y=te.cmp.values.astype(float),
                                          single=predict_single(tr, te), two=predict_two(tr, te))))
        r = pd.concat(rows)
        d = ((r.two - r.y) ** 2 - (r.single - r.y) ** 2)
        gd = d.groupby(r.game_id.values).sum()
        bs = [gd.values[rng.integers(0, len(gd), len(gd))].sum() / len(d) for _ in range(2000)]
        out[blk] = dict(n_targets=int(len(r)), single=score(r.single.values, r.y.values), two_stage=score(r.two.values, r.y.values),
                        brier_two_minus_single=dict(mean=float(d.mean()), ci90_game_bootstrap=[float(np.quantile(bs, .05)),
                                                                                              float(np.quantile(bs, .95))]))
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
