"""Equation V, round 2 (t560u Priority 5). OPT-IN only (NFL_EQ_V2=1); nothing imports it by default.

Workload given active, per usage share s (snap, target, carry):
    delta = logit(s_return) - logit(s_pre)
          = beta0 + u_inj_type + u_practice + beta1*log(1 + games_missed) + beta2*I(game_back == 2) + eps
ridge on the u_* dummies only; predictive law logit(s) ~ N(logit(s_pre) + delta_hat, sigma_res^2).
inj_type from report_primary_injury (return week's report, else the latest report during the absence).
practice: the nflverse file has ONE practice status per player-week, so the Wed/Thu/Fri trajectory is UNAVAILABLE;
the labelled substitute is the final practice status (FP / LP / DNP / NL). Medical availability (part A) is unchanged
from round 1 (eq_v.fit_availability) and kept separate.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import common as CM
from . import eq_v as V

INJ_GROUPS = {
    "soft_tissue": {"Hamstring", "Groin", "Calf", "Quadricep", "Thigh", "Oblique", "Pectoral", "Abdomen"},
    "structural_joint": {"Ankle", "Knee", "Shoulder", "Foot", "Toe", "Hip", "Achilles", "Wrist", "Elbow", "Hand", "Heel",
                         "Thumb", "Finger", "Ribs", "Rib", "Back", "Neck"},
    "concussion_illness": {"Concussion", "Illness"},
}
INJ_LEVELS = ("soft_tissue", "structural_joint", "concussion_illness", "other_or_unlisted")
PRAC_LEVELS = ("FP", "LP", "DNP", "NL")
METRICS2 = ("snap", "target", "carry")
LO, HI = 0.02, 0.98


def inj_group(s) -> str:
    if not isinstance(s, str):
        return "other_or_unlisted"
    for g, names in INJ_GROUPS.items():
        if s.strip() in names:
            return g
    return "other_or_unlisted"


def logit(p):
    p = np.clip(np.asarray(p, float), LO, HI)
    return np.log(p / (1 - p))


def expit(z):
    return 1 / (1 + np.exp(-z))


def return_events2(season: int) -> pd.DataFrame:
    """Round-1 return events (game_back = 1) plus the second played game after the absence (game_back = 2, only when
    the team game right after the return is also played). Base = mean of up to 4 played games before the absence."""
    u = V._usage(season)
    tg = V._team_games(season)
    inj = V._inj(season)
    out = []
    for (pid, team), x in u.groupby(["player_id", "team"]):
        sched = tg[tg.team == team].reset_index(drop=True)
        played = set(x.game_id)
        x = x.set_index("game_id")
        hist, miss, pending, last_played_wk = [], 0, None, None
        for _, row in sched.iterrows():
            if row.game_id in played:
                if pending is not None:          # the game right after a return
                    out.append({**pending, "week": int(row.week), "game_id": row.game_id, "game_back": 2,
                                **{f"y_{m}": float(x.loc[row.game_id, m]) for m in V.METRICS if x.loc[row.game_id, m] == x.loc[row.game_id, m]}})
                    pending = None
                if miss > 0 and len(hist) >= 2:
                    base = pd.DataFrame(hist[-4:])
                    ev = {"season": season, "team": team, "player_id": pid, "missed": miss, "absence_first_wk": last_played_wk,
                          "pos": "RB" if x.loc[row.game_id, "position"] in ("RB", "FB") else "PC", "return_week": int(row.week)}
                    for m in V.METRICS:
                        ev[f"base_{m}"] = float(base[m].mean())
                    out.append({**ev, "week": int(row.week), "game_id": row.game_id, "game_back": 1,
                                **{f"y_{m}": float(x.loc[row.game_id, m]) for m in V.METRICS if x.loc[row.game_id, m] == x.loc[row.game_id, m]}})
                    pending = ev
                hist.append(x.loc[row.game_id, list(V.METRICS)].to_dict())
                miss = 0
                last_played_wk = int(row.week)
            else:
                pending = None
                if hist:
                    miss += 1
        # end of schedule
    ev = pd.DataFrame(out)
    if ev.empty:
        return ev
    ev = ev[ev.base_snap >= V.MIN_BASE["snap"]].copy()
    # practice status and injury: report for the return week (pregame), else the latest report during the absence
    i = inj.set_index(["week", "player_id"])
    pr, ij = [], []
    for r in ev.itertuples():
        key = (r.return_week, r.player_id)
        prac = i.loc[key, "prac"] if key in i.index else "NL"
        body = i.loc[key, "report_primary_injury"] if key in i.index else None
        if not isinstance(body, str):
            for w in range(r.return_week - 1, (r.absence_first_wk or 0), -1):
                if (w, r.player_id) in i.index and isinstance(i.loc[(w, r.player_id), "report_primary_injury"], str):
                    body = i.loc[(w, r.player_id), "report_primary_injury"]
                    break
        pr.append(prac if prac in PRAC_LEVELS else "NL")
        ij.append(inj_group(body))
    ev["prac"], ev["inj_type"] = pr, ij
    ev["evidence_ok"] = ev.return_week <= V.INJ_MAX_WEEK[season]
    for m in V.METRICS:
        ev[f"y_{m}"] = ev.get(f"y_{m}")
    return ev.reset_index(drop=True)


def design(ev: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Columns: intercept, log1p(missed), I(game_back==2) [unpenalized], inj dummies, practice dummies [penalized]."""
    X = [np.ones(len(ev)), np.log1p(ev.missed.values.astype(float)), (ev.game_back.values == 2).astype(float)]
    X += [(ev.inj_type.values == l).astype(float) for l in INJ_LEVELS]
    X += [(ev.prac.values == l).astype(float) for l in PRAC_LEVELS]
    pen = np.r_[np.zeros(3), np.ones(len(INJ_LEVELS) + len(PRAC_LEVELS))]
    return np.column_stack(X), pen


def metric_rows(ev: pd.DataFrame, mtr: str) -> pd.DataFrame:
    e = ev[(ev[f"base_{mtr}"] >= V.MIN_BASE[mtr]) & ev[f"y_{mtr}"].notna()].copy()
    e["delta"] = logit(e[f"y_{mtr}"]) - logit(e[f"base_{mtr}"])
    return e


def fit_ridge(e: pd.DataFrame, lam: float) -> dict:
    X, pen = design(e)
    b = np.linalg.solve(X.T @ X + lam * np.diag(pen), X.T @ e.delta.values)
    res = e.delta.values - X @ b
    return {"coef": b.tolist(), "lambda": lam, "sigma_res": float(np.sqrt(np.mean(res ** 2))), "n": int(len(e)),
            "columns": ["intercept", "log1p_missed", "game_back2"] + [f"inj:{l}" for l in INJ_LEVELS] + [f"prac:{l}" for l in PRAC_LEVELS]}


def cv_lambda(e: pd.DataFrame, grid=(0.1, 1, 3, 10, 30, 100), k=5) -> dict:
    fold = e.game_id.map(lambda g: int(pd.util.hash_pandas_object(pd.Series([g]), index=False).iloc[0] % k)).values
    out = {}
    for lam in grid:
        se = []
        for f in range(k):
            tr, te = e[fold != f], e[fold == f]
            if len(te) == 0:
                continue
            b = np.array(fit_ridge(tr, lam)["coef"])
            se.append(((te.delta.values - design(te)[0] @ b) ** 2))
        out[lam] = float(np.mean(np.concatenate(se)))
    return out


def predict(model: dict, e: pd.DataFrame, mtr: str, n: int, rng) -> np.ndarray:
    mu = logit(e[f"base_{mtr}"].values) + design(e)[0] @ np.array(model["coef"])
    return expit(mu[:, None] + model["sigma_res"] * rng.standard_normal((len(e), n)))
