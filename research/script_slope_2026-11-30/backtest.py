"""Walk-forward test of the team-specific game-script slope in engines/spatial/fit.py (VolumeModel.slope).

For every week, the volume model is fitted on games strictly before that week's first kickoff, then predicts each
team's targetable passes and designed rushes in that week GIVEN the actual final margin (the sim draws the margin;
here we hold it fixed to isolate the script response). Compared: league slope only (k = off) vs team slopes at
several shrinkage values k. Development: 2025 wk5-18 (k chosen here). Evaluation: 2026 wk4-12 (looked at once).

    python research/script_slope_2026-11-30/backtest.py --out research/script_slope_2026-11-30/results.json
"""
import argparse, json, time
import numpy as np, pandas as pd
from scipy.stats import nbinom
from engines.spatial import data as D
from engines.spatial.fit import fit_volume, team_game_volumes, volume_mean

import os
FORM = os.environ.get("SCRIPT_FORM_TEST", "linear")
KS = [None, 1500.0, 3000.0, 6000.0, 12000.0, 24000.0] if FORM == "linear" else [None, 6000.0, 24000.0]


def weeks(season, a, b):
    g = D.games()
    return [(season, w, g[(g.season == season) & (g.week == w)].game_date.min()) for w in range(a, b + 1)
            if len(g[(g.season == season) & (g.week == w)])]


def run(blocks):
    allv = team_game_volumes("2027-01-01")
    rows = []
    for season, wk, cutoff in blocks:
        nxt = allv[(allv.game_date >= cutoff)]
        g = D.games(); ids = set(g[(g.season == season) & (g.week == wk)].game_id)
        act = nxt[nxt.game_id.isin(ids)]
        for k in KS:
            vm = fit_volume(cutoff, script_k={} if k is None else {"pass": k, "rush": k}, script_form=FORM)
            for r in act.rename(columns={"pass": "n_pass", "rush": "n_rush"}).itertuples(index=False):
                for col in ("pass", "rush"):
                    mu = float(volume_mean(vm, col, r.posteam, r.defteam, r.margin))
                    size = vm.size[col]
                    y = getattr(r, "n_" + col)
                    rows.append(dict(season=season, week=wk, game_id=r.game_id, team=r.posteam, col=col, k=str(k),
                                     margin=r.margin, y=y, mu=mu,
                                     logs=float(-nbinom.logpmf(y, size, size / (size + mu))),
                                     u=vm.slope.get(col, {}).get(r.posteam, 0.0)))
        print(season, wk, flush=True)
    return pd.DataFrame(rows)


def summarize(d):
    out = {}
    for (col, k), x in d.groupby(["col", "k"]):
        big = x[x.margin.abs() >= 8]
        out.setdefault(col, {})[k] = {"n": int(len(x)), "neg_log_score": round(float(x.logs.mean()), 4),
                                      "mae": round(float((x.y - x.mu).abs().mean()), 3),
                                      "mae_margin_8plus": round(float((big.y - big.mu).abs().mean()), 3),
                                      "bias_leading_8plus": round(float((x[x.margin >= 8].mu - x[x.margin >= 8].y).mean()), 2),
                                      "bias_trailing_8plus": round(float((x[x.margin <= -8].mu - x[x.margin <= -8].y).mean()), 2)}
    # paired bootstrap by game vs league-only
    rng = np.random.default_rng(3)
    for col in out:
        base = d[(d.col == col) & (d.k == "None")].set_index(["game_id", "team"]).logs
        for k in out[col]:
            if k == "None":
                continue
            diff = (d[(d.col == col) & (d.k == k)].set_index(["game_id", "team"]).logs - base)
            gsum = diff.groupby(level=0).sum(); gcnt = diff.groupby(level=0).size()
            bs = []
            gi = gsum.index.values
            for _ in range(1000):
                s = rng.choice(gi, len(gi))
                bs.append(gsum.loc[s].sum() / gcnt.loc[s].sum())
            out[col][k]["log_score_diff_vs_league_ci90"] = [round(float(v), 4) for v in np.quantile(bs, [.05, .95])]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out"); a = ap.parse_args()
    t0 = time.time()
    dev = run(weeks(2025, 5, 18)); ev = run(weeks(2026, 4, 12))
    dev.to_parquet(a.out.replace(".json", "_dev.parquet")); ev.to_parquet(a.out.replace(".json", "_eval.parquet"))
    doc = {"development_2025_wk5_18": summarize(dev), "evaluation_2026_wk4_12": summarize(ev),
           "seconds": round(time.time() - t0, 1)}
    json.dump(doc, open(a.out, "w"), indent=1)
    print(json.dumps(doc, indent=1))
