"""Split the walk-forward into the development block (2025 wks 10-18: every DOOE design choice and the tempo
bug fix were made looking only at these weeks) and the final evaluation block (2026 wks 4-12: looked at once,
after the code was frozen). Team metrics: CRPS, bias, 80% coverage; paired game-level bootstrap CRPS differences.

    PYTHONPATH=. python research/dooe_wf/blocks.py --dir runs/dooe_wf --out runs/dooe_wf/blocks.json
"""
import argparse, glob, json, os
import numpy as np, pandas as pd

BLOCKS = {"development_2025_w10_18": (2025, 10, 18), "evaluation_2026_w4_12": (2026, 4, 12)}
PAIRS = [("V4_full", "V1"), ("V4_full", "V2"), ("V4_full", "league"), ("V4_full", "team"), ("V4_full", "V3_dynamic"),
         ("V4_full", "SP_V0"), ("V4_full", "V4_no_latent"), ("V4_full", "V4_indep_latent"), ("V4_full", "V4_no_defense"),
         ("V4_full", "V4_no_personnel"), ("V4_full", "V4_no_tempo"), ("V4_full", "V4_team_effects")]
METRICS = ["possessions", "plays", "plays_per_poss", "top_sec", "dropbacks", "pass_att", "targets", "sacks", "scrambles",
           "designed", "third_att", "third_conv", "rz_poss", "off_td"]


def paired(d, a, b, rng, B=2000):
    x = d[d.method == a].set_index(["game_id", "team"]).crps
    y = d[d.method == b].set_index(["game_id", "team"]).crps
    j = x.index.intersection(y.index)
    if len(j) < 10:
        return None
    diff = (x[j] - y[j]).groupby(level=0).sum()
    cnt = (x[j] - y[j]).groupby(level=0).size()
    g = diff.index.values
    idx = rng.integers(0, len(g), (B, len(g)))
    bs = diff.values[idx].sum(1) / cnt.values[idx].sum(1)
    lo, hi = np.quantile(bs, [.05, .95])
    return dict(diff=float((x[j] - y[j]).mean()), ci90=[float(lo), float(hi)], n=int(len(j)),
                significant=bool(lo > 0 or hi < 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(a.dir, "team_*.parquet"))])
    P = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(a.dir, "player_*.parquet"))])
    rng = np.random.default_rng(12)
    out = {}
    for blk, (s, w0, w1) in BLOCKS.items():
        d = t[(t.season == s) & t.week.between(w0, w1)]
        res = dict(n_games=int(d.game_id.nunique()), n_team_games=int(d[d.method == "V4_full"].shape[0]), metrics={})
        for m in METRICS:
            x = d[d.metric == m]
            if not len(x):
                continue
            summ = {}
            for meth, g in x.groupby("method"):
                summ[meth] = dict(crps=float(g.crps.mean()), bias=float((g["mean"] - g.y).mean()),
                                  mae_p50=float((g.p50 - g.y).abs().mean()),
                                  cov80=float(((g.y >= g.p10) & (g.y <= g.p90)).mean()))
            res["metrics"][m] = dict(methods=summ, paired={f"{p}_minus_{q}": paired(x, p, q, rng) for p, q in PAIRS})
        pl = P[(P.season == s) & P.week.between(w0, w1)].rename(columns={"player_id": "pid"})
        pl = pl.assign(team=pl.team + "|" + pl.pid)
        res["player"] = {}
        for m in sorted(pl.metric.unique()):
            for role in [None] + sorted(pl.role.dropna().unique()):
                x = pl[(pl.metric == m) & ((pl.role == role) if role else True)]
                if len(x) < 30:
                    continue
                key = m if role is None else f"{m}|{role}"
                summ = {meth: dict(n=int(len(g)), crps=float(g.crps.mean()), bias=float((g["mean"] - g.y).mean()),
                                   mae_p50=float((g.p50 - g.y).abs().mean())) for meth, g in x.groupby("method")}
                res["player"][key] = dict(methods=summ, paired={f"V4_full_minus_{q}": paired(x, "V4_full", q, rng)
                                                                for q in ("SP_V0", "V3_dynamic", "V4_no_personnel")})
        out[blk] = res
    json.dump(out, open(a.out, "w"), indent=1)
    for blk, r in out.items():
        print("==", blk, r["n_games"], "games")
        for m, v in r["metrics"].items():
            M = v["methods"]
            line = " ".join(f"{k}:{M[k]['crps']:.3f}/{M[k]['bias']:+.2f}" for k in ("V4_full", "V3_dynamic", "V1", "league", "SP_V0") if k in M)
            sig = [k.replace("V4_full_minus_", "") + f"({p['diff']:+.3f}{'*' if p['significant'] else ''})"
                   for k, p in v["paired"].items() if p and k.endswith(("V1", "league", "V3_dynamic", "SP_V0"))]
            print(m.ljust(14), line, "|", " ".join(sig))
        for k, v in r["player"].items():
            M = v["methods"]
            print("  P", k.ljust(22), " ".join(f"{q}:{M[q]['crps']:.3f}/{M[q]['bias']:+.2f}" for q in ("V4_full", "SP_V0") if q in M),
                  " ".join(f"{q[14:]}({p['diff']:+.3f}{'*' if p['significant'] else ''})" for q, p in v["paired"].items() if p))


if __name__ == "__main__":
    main()
