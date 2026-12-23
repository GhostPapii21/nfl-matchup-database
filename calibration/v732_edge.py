"""Pre-registered edge filters and whole-game inference for the v7.3.2 calibration study. Research only.

The rules are fixed in calibration/outputs/v732/PREREGISTRATION.md. Nothing here is tuned on evaluation weeks.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

BOOKS = ("fanduel", "draftkings", "pinnacle", "betmgm")
FILTERS = ("ALL", "AGREE", "STABLE", "FLOOR3", "FLOOR5", "AGREE_FLOOR3", "AGREE_STABLE_FLOOR3", "AGREE_UNDER")
KEY = ["gid", "pid", "mk"]
MIN_BETS, MIN_WEEKS = 30, 4


def implied(american):
    a = np.asarray(american, float)
    if (np.abs(a) < 100).any() or not np.isfinite(a).all():
        raise ValueError("American odds must be finite with magnitude >= 100")
    return np.where(a > 0, 100 / (np.abs(a) + 100), np.abs(a) / (np.abs(a) + 100))


def brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def log_loss(p, y):
    p, y = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3), np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def winkler80(lo, hi, y):
    lo, hi, y = (np.asarray(v, float) for v in (lo, hi, y))
    return hi - lo + 10 * np.maximum(lo - y, 0) + 10 * np.maximum(y - hi, 0)


def game_bootstrap(value, game, weight=None, draws: int = 10_000, seed: int = 732) -> dict:
    """Weighted mean with percentile intervals from resampling whole games."""
    v = np.asarray(value, float)
    w = np.ones(len(v)) if weight is None else np.asarray(weight, float)
    if len(v) == 0:
        return {"mean": None, "ci90": None, "ci95": None, "games": 0}
    _, g = np.unique(np.asarray(game), return_inverse=True)
    num, den = np.bincount(g, v * w), np.bincount(g, w)
    out = {"mean": float(num.sum() / den.sum()), "games": len(num), "ci90": None, "ci95": None}
    if len(num) >= 5:
        i = np.random.default_rng(seed).integers(0, len(num), (draws, len(num)))
        m = num[i].sum(1) / den[i].sum(1)
        out["ci90"], out["ci95"] = [[float(x) for x in np.quantile(m, q)] for q in ((.05, .95), (.025, .975))]
    return out


def cluster_test(value, game) -> tuple[float, float]:
    """(standard error, one-sided p for mean > 0), clustered by game, t with G-1 degrees of freedom."""
    v = np.asarray(value, float)
    _, g = np.unique(np.asarray(game), return_inverse=True)
    n_games = g.max() + 1 if len(v) else 0
    if n_games < 5:
        return float("nan"), float("nan")
    resid = np.bincount(g, v - v.mean())
    se = float(np.sqrt(n_games / (n_games - 1) * np.sum(resid ** 2)) / len(v))
    return se, float(stats.t.sf(v.mean() / se, n_games - 1)) if se > 0 else float("nan")


def benjamini_hochberg(p) -> np.ndarray:
    """Adjusted p-values."""
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.minimum.accumulate((p[o] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    out = np.empty(len(p))
    out[o] = np.minimum(adj, 1)
    return out


def pick_bets(rows: pd.DataFrame, prob: str) -> pd.DataFrame:
    """One bet per game, player and market: the side and approved book with the highest probability minus break-even.

    Needs po (quoted over break-even), pu (NaN when no under is offered), y (1 over, 0 under), mc, gr, share_cv.
    """
    bad = set(rows.book) - set(BOOKS)
    if bad:
        raise ValueError(f"unapproved books: {sorted(bad)}")
    over = rows.assign(side="over", p=rows[prob], be=rows.po, win=rows.y, side_mc=rows.mc, side_gr=rows.gr)
    under = rows[rows.pu.notna()]
    under = under.assign(side="under", p=1 - under[prob], be=under.pu, win=1 - under.y, side_mc=1 - under.mc, side_gr=1 - under.gr)
    b = pd.concat([over, under])
    b["edge_model"] = b.p - b.be
    b = b.sort_values(["edge_model", "book", "side", "line"], ascending=[False, True, True, True], kind="stable")
    return b.drop_duplicates(KEY).reset_index(drop=True)


def apply_filter(b: pd.DataFrame, name: str, cv_max: dict) -> pd.DataFrame:
    agree = (b.side_mc > .5) & (b.side_gr > .5)
    stable = b.share_cv <= b.mk.map(cv_max)          # missing share history is never "stable"
    f3 = b.edge_model >= .03
    rule = {"ALL": pd.Series(True, index=b.index), "AGREE": agree, "STABLE": stable, "FLOOR3": f3,
            "FLOOR5": b.edge_model >= .05, "AGREE_FLOOR3": agree & f3, "AGREE_STABLE_FLOOR3": agree & stable & f3,
            "AGREE_UNDER": agree & (b.side == "under")}
    return b[rule[name]]


def grade(b: pd.DataFrame) -> dict:
    if len(b) == 0:
        return {"n": 0, "games": 0, "weeks": 0}
    d = b.win - b.be
    roi = np.where(b.win == 1, 1 / b.be - 1, -1.0)
    ci, r = game_bootstrap(d, b.gid), game_bootstrap(roi, b.gid)
    se, p = cluster_test(d, b.gid)
    return {"n": len(b), "games": int(b.gid.nunique()), "weeks": int(b.week.nunique()), "hit": float(b.win.mean()),
            "break_even": float(b.be.mean()), "edge": ci["mean"], "ci90": ci["ci90"], "ci95": ci["ci95"],
            "roi": r["mean"], "roi_ci90": r["ci90"], "roi_ci95": r["ci95"], "se": se, "p_one_sided": p,
            "under_share": float((b.side == "under").mean())}


def verdict(r: dict, *, primary: bool = False) -> str:
    """FULL_LIVE and PILOT are evidence labels only. No flag is read or written."""
    if r["n"] < MIN_BETS or r["weeks"] < MIN_WEEKS or not r.get("ci90"):
        return "TOO_FEW_BETS"
    survives = primary or r.get("bh", 1.0) <= .10
    if r["ci95"][0] > 0:
        return "FULL_LIVE" if survives else "UNCORRECTED_ONLY"
    if r["ci90"][0] > 0:
        return "PILOT" if survives else "UNCORRECTED_ONLY"
    return "NO_EDGE"
