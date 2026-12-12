"""Shared helpers: point-in-time windows, shrinkage, bootstrap, scoring."""
import json, os
from pathlib import Path
import numpy as np, pandas as pd

OUT = Path(os.environ.get("RB_AUDIT_OUT", "/tmp/rb_audit"))
HERE = Path(__file__).resolve().parent
LANES = ["LE", "LT", "LG", "M", "RG", "RT", "RE"]
GROUP = {"LE": "edge", "RE": "edge", "LT": "tackle", "RT": "tackle", "LG": "inside", "M": "inside", "RG": "inside"}
DEV = [202500 + w for w in range(10, 19)]   # tune / select here only
EVAL = [202600 + w for w in range(4, 13)]    # frozen evaluation (looked at once per frozen spec)
BUCKETS = [-99, 0, 1, 4, 7, 10, 15, 20, 40]  # lower edges: <0, 0, 1-3, 4-6, 7-9, 10-14, 15-19, 20-39, 40+
BNAMES = ["neg", "zero", "1-3", "4-6", "7-9", "10-14", "15-19", "20-39", "40+"]


def load():
    c = pd.read_parquet(OUT / "carries.parquet"); g = pd.read_parquet(OUT / "rb_games.parquet"); t = pd.read_parquet(OUT / "team_games.parquet")
    c = c[c.is_rb & c.lane.notna()].copy()
    c["bucket"] = np.searchsorted(BUCKETS, c.yards.values, side="right") - 1
    return c, g, t


def window_games(g, T, n=13, key="player_id"):
    """Last n verified appearances (incl. zero-carry) strictly before time index T."""
    p = g[g.t < T].sort_values("t")
    p = p.groupby(key, group_keys=False).tail(n)
    return p


def def_window(tg, T, n=13):
    p = tg[tg.t < T].sort_values("t")
    return p.groupby("defteam", group_keys=False).tail(n)[["defteam", "game_id"]]


def boot(gid, a, b=None, B=2000, seed=7):
    """Mean(a-b) with a 90% game-clustered paired bootstrap interval."""
    a = np.asarray(a, float); b = np.zeros_like(a) if b is None else np.asarray(b, float)
    d = pd.DataFrame({"g": np.asarray(gid), "d": a - b}).groupby("g").d.agg(["sum", "size"])
    S, C = d["sum"].values, d["size"].values
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(S), (B, len(S)))
    st = S[idx].sum(1) / C[idx].sum(1)
    return {"mean": round(float(S.sum() / C.sum()), 5), "lo90": round(float(np.percentile(st, 5)), 5),
            "hi90": round(float(np.percentile(st, 95)), 5), "n": int(C.sum()), "games": int(len(S))}


def mom_tau2(means, ns, sigma2):
    """Method-of-moments between-unit variance of true means; k = sigma2/tau2."""
    means, ns = np.asarray(means, float), np.asarray(ns, float)
    w = ns / ns.sum(); m = (w * means).sum()
    v = (w * (means - m) ** 2).sum()
    noise = sigma2 * (w / ns).sum()
    tau2 = max(v - noise, 0.0)
    return {"tau2": tau2, "sigma2": sigma2, "k": (sigma2 / tau2) if tau2 > 0 else float("inf"), "units": int(len(ns))}


def dump(name, obj):
    json.dump(obj, open(HERE / name, "w"), indent=1, default=lambda x: float(x) if isinstance(x, (np.floating, np.integer)) else str(x))
