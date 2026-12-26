"""Where do the misses come from, and could they have been seen before kickoff? python -m research.miss_review.test

Every forecast here was made from earlier weeks only (the champion's saved walk-forward scores). A yards miss is split
into the part from chances (targets or carries) and the part from yards per chance, averaged over both orders."""
import glob

import numpy as np
import pandas as pd

from engines.intelligence import brain as B, history as H, learner as M

PAIR = {"rec_yds": "targets", "rush_yds": "carries"}
RNG = np.random.default_rng(16)


def ci(v, g, n=1000):
    """Mean and 95% interval, resampling whole games."""
    s = pd.DataFrame({"v": np.asarray(v, float), "g": np.asarray(g)}).groupby("g").v.agg(["sum", "size"]).to_numpy()
    i = RNG.integers(0, len(s), (n, len(s)))
    b = s[i, 0].sum(1) / s[i, 1].sum(1)
    return f"{s[:, 0].sum() / s[:, 1].sum():+.3f} ({np.quantile(b, .025):+.3f} to {np.quantile(b, .975):+.3f}, n={len(v)})"


def split(y, vol, yhat, volhat):
    """(chances part, yards-per-chance part) of y - yhat."""
    e, eh = np.divide(y, vol, out=np.divide(yhat, volhat), where=vol > 0), yhat / volhat
    return (vol - volhat) * (e + eh) / 2, (e - eh) * (vol + volhat) / 2


def wide(d, m):
    k = ["game_id", "player_id"]
    v = d[d.market == PAIR[m]][[*k, "actual", "mean"]].rename(columns={"actual": "vol", "mean": "volhat"})
    return d[d.market == m].merge(v, on=k)


def main():
    d = pd.read_csv(glob.glob("research/learning_state/brain/scores/*.gz")[0])
    hist, snap = H.load(), M.snaps()
    team = hist.teams.set_index(["game_id", "team"])[["tgt", "car"]]
    print("== 1. Where a yards miss comes from (walk-forward, all forecast players)")
    for m in PAIR:
        z = wide(d, m)
        for s, g in z.groupby("season"):
            a, b = split(g.actual.to_numpy(float), g.vol.to_numpy(float), g["mean"].to_numpy(float), g.volhat.to_numpy(float))
            t = a + b
            miss = np.abs(t).mean()
            knew_vol = np.abs(g.actual - g["mean"] / g.volhat * g.vol).mean()
            eff = np.where(g.vol > 0, g.actual / g.vol.clip(lower=1), g["mean"] / g.volhat)
            knew_eff = np.abs(g.actual - eff * g.volhat).mean()
            big = np.abs(t) >= np.quantile(np.abs(t), .9)
            print(m, s, f"n={len(g)} miss {miss:.1f} | if chances were known {knew_vol:.1f} | if yards per chance were known {knew_eff:.1f} | share of squared miss from chances {np.mean(a * t) / np.mean(t * t):.0%} | worst tenth {np.mean((a * t)[big]) / np.mean((t * t)[big]):.0%} | worst tenth that were overs {np.mean(t[big] > 0):.0%}")
        # is a wrong number of chances the team's total or the player's cut of it?
        c = {"rec_yds": "tgt", "rush_yds": "car"}[m]
        th = hist.teams.sort_values(["season", "week"]).assign(e=lambda x: x.groupby("team")[c].transform(lambda v: v.shift().ewm(halflife=5).mean())).set_index(["game_id", "team"]).e
        i = pd.MultiIndex.from_frame(z[["game_id", "team"]])
        T, That = team[c].reindex(i).to_numpy(float), th.reindex(i).to_numpy(float)
        ok = np.isfinite(T) & np.isfinite(That) & (That > 0)
        sh, shh = z.vol / T, z.volhat / That
        p, q = (T - That) * (sh + shh) / 2, (sh - shh) * (T + That) / 2
        t = (z.vol - z.volhat).to_numpy()
        r = (p + q).to_numpy()
        print("   wrong chances: from the team's total", f"{np.nanmean((p * r)[ok]) / np.nanmean((r * r)[ok]):.0%}", "from his share", f"{np.nanmean((q * r)[ok]) / np.nanmean((r * r)[ok]):.0%}", f"| average miss {np.abs(t).mean():.1f} chances")
    print("== 2. Breakouts: are our chances honest, and what do the model's top names do?")
    z = d[d.market.isin(PAIR) & d.breakout_chance.notna()].copy()
    z["bar"] = np.maximum(1.5 * z.usual, 60)
    z["hit"] = z.actual >= z.bar
    z["rank"] = z.groupby("game_id").breakout_chance.rank(ascending=False, method="first")
    for s, g in z.groupby("season"):
        print(s, f"all {g.hit.mean():.1%} of {len(g)}")
        for n in (1, 2, 3, 5):
            k = g[g["rank"] <= n]
            print(f"   top {n} a game: hit {k.hit.mean():.1%}, said {k.breakout_chance.mean():.1%}, n={len(k)}, catches {k.hit.sum() / g.hit.sum():.0%} of all breakouts")
        for a, b in ((0, .1), (.1, .15), (.15, .2), (.2, .3), (.3, 1)):
            k = g[(g.breakout_chance > a) & (g.breakout_chance <= b)]
            print(f"   said {a:.0%}-{b:.0%}: said {k.breakout_chance.mean():.1%} hit {k.hit.mean():.1%} n={len(k)}")
    w = pd.concat([wide(d, m).assign(m=m) for m in PAIR]).merge(z[["game_id", "player_id", "market", "hit"]], on=["game_id", "player_id", "market"])
    h = w[w.hit]
    print("   on a breakout: chances against forecast", f"{(h.vol / h.volhat).median():.2f}x", "yards per chance", f"{((h.actual / h.vol.clip(lower=1)) / (h['mean'] / h.volhat)).median():.2f}x", f"| chances were at least 1.25x: {np.mean(h.vol >= 1.25 * h.volhat):.0%}; yards per chance at least 1.25x: {np.mean(h.actual / h.vol.clip(lower=1) >= 1.25 * h['mean'] / h.volhat):.0%}; both {np.mean((h.vol >= 1.25 * h.volhat) & (h.actual / h.vol.clip(lower=1) >= 1.25 * h['mean'] / h.volhat)):.0%}")
    return d, z, hist, snap


if __name__ == "__main__":
    main()
