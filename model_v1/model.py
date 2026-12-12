"""Model v1: market-anchored linear model for game margin and total, turned into probabilities with the key-number pmf.

margin = b0 + b1*spread_line + sum(b_k * feature_k)      (target: home margin)
total  = c0 + c1*total_line  + sum(c_k * feature_k)      (target: total points)
Coefficients are ridge-shrunk toward "the market is right" (b1 = 1, others 0) on standardised features, so a feature
moves the number only as far as earlier seasons justify. The INDEPENDENT variant drops the current line and is
reported only to show how far ratings alone are from the market.
Probabilities: betmath key-number ratio pmf centred on the predicted mean, multipliers from training games only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from betmath import devig, ev_with_push
from betmath.keynumbers import SIDE_SD, TOTAL_SD, _ratio_pmf, key_multipliers, side_probs, total_probs

SIDE_F = ["score_diff", "epa_diff", "mkt_diff", "qb_epa_diff", "qb_change_diff", "rest_diff"]
TOTAL_F = ["pts_sum", "epa_sum", "pace_sum", "mkt_total_rating", "qb_epa_sum", "wind_out", "cold", "dome"]
LAM = 200.0


class Linear:
    def __init__(self, anchor: str | None, feats: list[str], target: str, lam: float = LAM):
        self.anchor, self.feats, self.target, self.lam = anchor, feats, target, lam

    def _X(self, d):
        Z = (d[self.feats].to_numpy(float) - self.mu) / self.sd
        cols = [np.ones(len(d))] + ([d[self.anchor].to_numpy(float)] if self.anchor else []) + [Z]
        return np.column_stack(cols)

    def fit(self, d: pd.DataFrame):
        d = d.dropna(subset=self.feats + [self.target] + ([self.anchor] if self.anchor else []))
        self.mu, self.sd = d[self.feats].mean().to_numpy(), d[self.feats].std().replace(0, 1).to_numpy()
        X, y = self._X(d), d[self.target].to_numpy(float)
        k = X.shape[1]
        prior = np.zeros(k)
        pen = np.full(k, self.lam)
        pen[0] = 1e-6
        if self.anchor:
            prior[1], pen[1] = 1.0, self.lam * 50     # strong pull toward taking the line at face value
        self.b = np.linalg.solve(X.T @ X + np.diag(pen), X.T @ y + pen * prior)
        self.resid_sd = float(np.std(y - X @ self.b))
        self.n = len(d)
        return self

    def predict(self, d: pd.DataFrame) -> np.ndarray:
        d = d.copy()
        d[self.feats] = d[self.feats].fillna(pd.Series(self.mu, index=self.feats))
        return self._X(d) @ self.b

    def coefs(self) -> dict:
        names = ["const"] + ([self.anchor] if self.anchor else []) + [f"{f} (per sd)" for f in self.feats]
        return {n: round(float(v), 4) for n, v in zip(names, self.b)}


def pmf_multipliers(train: pd.DataFrame):
    t = train.dropna(subset=["spread_line", "result", "total_line", "total"])
    pairs = list(zip(t.spread_line, t.result.astype(int))) + list(zip(-t.spread_line, -t.result.astype(int)))
    side = key_multipliers(pairs, SIDE_SD, -70, 70, 5.0)
    tot = key_multipliers(list(zip(t.total_line, t.total.astype(int))), TOTAL_SD, 0, 120, 5.0)
    return side, tot


def probs(mu_margin: float, mu_total: float, row, mult) -> dict:
    """Model probabilities for every bet on the game at the row's lines (home side / over), with pushes."""
    pm = _ratio_pmf(mu_margin, mult[0], SIDE_SD, -70, 70)["pmf"]
    pt = _ratio_pmf(mu_total, mult[1], TOTAL_SD, 0, 120)["pmf"]
    cover = side_probs(pm, -row.spread_line)
    over = total_probs(pt, row.total_line, "over")
    win = sum(p for m, p in pm.items() if m > 0)
    tie = pm.get(0, 0.0)
    return {"p_home_win": win / (1 - tie), "p_home_cover": cover["win"], "p_side_push": cover["push"],
            "p_over": over["win"], "p_total_push": over["push"]}


def market_probs(row) -> dict:
    out = {}
    if pd.notna(row.home_moneyline) and pd.notna(row.away_moneyline):
        out["mkt_home_win"] = devig([row.home_moneyline, row.away_moneyline])[0]
    if pd.notna(row.home_spread_odds) and pd.notna(row.away_spread_odds):
        out["mkt_home_cover_dec"] = devig([row.home_spread_odds, row.away_spread_odds])[0]
    if pd.notna(row.over_odds) and pd.notna(row.under_odds):
        out["mkt_over_dec"] = devig([row.over_odds, row.under_odds])[0]
    return out


def candidate_bets(r) -> list[dict]:
    """Every side of every market with our EV at the listed price."""
    c = []
    if pd.notna(r.get("home_spread_odds")):
        lose_h = 1 - r.p_home_cover - r.p_side_push
        c += [{"market": "spread", "side": "home", "line": -r.spread_line, "american": r.home_spread_odds,
               "p_win": r.p_home_cover, "p_push": r.p_side_push},
              {"market": "spread", "side": "away", "line": r.spread_line, "american": r.away_spread_odds,
               "p_win": lose_h, "p_push": r.p_side_push}]
    if pd.notna(r.get("over_odds")):
        c += [{"market": "total", "side": "over", "line": r.total_line, "american": r.over_odds, "p_win": r.p_over,
               "p_push": r.p_total_push},
              {"market": "total", "side": "under", "line": r.total_line, "american": r.under_odds,
               "p_win": 1 - r.p_over - r.p_total_push, "p_push": r.p_total_push}]
    if pd.notna(r.get("home_moneyline")):
        c += [{"market": "moneyline", "side": "home", "line": np.nan, "american": r.home_moneyline, "p_win": r.p_home_win, "p_push": 0.0},
              {"market": "moneyline", "side": "away", "line": np.nan, "american": r.away_moneyline, "p_win": 1 - r.p_home_win, "p_push": 0.0}]
    for x in c:
        x["ev"] = ev_with_push(min(max(x["p_win"], 1e-6), 1 - 1e-6), x["p_push"], x["american"])
    return c


def grade(market: str, side: str, line: float, r) -> str | None:
    if pd.isna(r.result):
        return None
    if market == "moneyline":
        if r.result == 0:
            return "push"
        return "win" if (r.result > 0) == (side == "home") else "lose"
    if market == "spread":
        m = r.result if side == "home" else -r.result
        v = m + line
    else:
        v = (r.total - line) if side == "over" else (line - r.total)
    return "win" if v > 0 else "push" if v == 0 else "lose"
