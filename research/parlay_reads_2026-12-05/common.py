"""Shared helpers: walk-forward engine chances (sim_v7 mc grid + spatial), names, odds math."""
import json, math, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from engines.board_feed import p_ge                       # noqa: E402,F401
from engines.spatial import data as SD                    # noqa: E402
from dashboard.bestbet import _norm                       # noqa: E402

GRID = np.linspace(0, 1, 101)

def dec(a): return 1 + (a / 100 if a > 0 else 100 / -a)
def be(a): return 1 / dec(a)
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def expit(x): return 1 / (1 + np.exp(-x))

class Engines:
    """Walk-forward engine rows (every input before that week's first kickoff)."""
    def __init__(self, seasons=(2025, 2026)):
        parts = []
        if 2025 in seasons: parts.append(pd.read_parquet(ROOT / "runs/simv7_wf/bt25.parquet").assign(season=2025))
        if 2026 in seasons: parts.append(pd.read_parquet(ROOT / "runs/simv7_wf/bt26_fresh.parquet"))
        B = pd.concat(parts)
        self.B = B[B.market.isin(["rec_yds", "rush_yds", "targets", "rush_att"])].set_index(["game_id", "player_id", "market"]).sort_index()
        S = pd.read_parquet(ROOT / "runs/spatial_wf/rows_hinge.parquet")
        self.SP = {}
        for r in S.to_dict("records"):
            for mk, pre, kind in (("rec_yds", "rec_yds", "recv"), ("rush_yds", "rush_yds", "rush")):
                if r["kind"] != kind: continue
                ex = {float(c.split("_")[-1]) + 0.5: r[c] for c in r if c.startswith(f"{pre}_pover_") and r[c] == r[c]}
                self.SP[(r["game_id"], r["player_id"], mk)] = ({"p10": r[f"{pre}_p10"], "p50": r[f"{pre}_p50"], "p90": r[f"{pre}_p90"]}, ex)
        self._q = {}

    def q(self, gid, pid, mk):
        k = (gid, pid, mk)
        if k not in self._q:
            try: self._q[k] = np.asarray(json.loads(self.B.loc[k, "mc_q"]), float)
            except KeyError: self._q[k] = None
        return self._q[k]

    def team(self, gid, pid, mk):
        try: return str(self.B.loc[(gid, pid, mk), "team"])
        except KeyError: return None

    def actual(self, gid, pid, mk):
        try: return float(self.B.loc[(gid, pid, mk), "actual"])
        except KeyError: return None

    def p_mc(self, gid, pid, mk, t):
        """P(stat >= t) from the sim_v7 mc quantile grid."""
        q = self.q(gid, pid, mk)
        if q is None: return None
        grid = np.linspace(0, 1, len(q))
        return float(1 - np.interp(t - 1e-9, q, grid, left=0, right=1))

    def p_sp(self, gid, pid, mk, t):
        v = self.SP.get((gid, pid, mk))
        return None if v is None else float(p_ge(v[0], t, v[1]))

    def med(self, gid, pid, mk):
        q = self.q(gid, pid, mk)
        m = None if q is None else float(np.interp(.5, np.linspace(0, 1, len(q)), q))
        v = self.SP.get((gid, pid, mk))
        s = None if v is None else float(v[0]["p50"])
        xs = [x for x in (m, s) if x is not None]
        return float(np.mean(xs)) if xs else None

    def p_model(self, gid, pid, mk, t):
        xs = [x for x in (self.p_mc(gid, pid, mk, t), self.p_sp(gid, pid, mk, t)) if x is not None]
        return float(np.mean(xs)) if xs else None

def name2id():
    m = {}
    for pid, nm in SD.player_names().items(): m.setdefault(_norm(nm), pid)
    return m


# ---------------------------------------------------------------- read model + correlation (fitted in backtest.py)
# Residual (given-the-engine) correlations of normal scores, rec/rush yards, 2025 wk10-18 + 2026 wk4-12 (corr_table in results.json).
RHO = {"same_player": 0.10, "same_rec_yds_rec_yds": 0.0, "same_rec_yds_rush_yds": -0.04, "same_rush_yds_rush_yds": 0.03,
       "opp_rec_yds_rec_yds": 0.02, "opp_rec_yds_rush_yds": -0.02, "opp_rush_yds_rush_yds": -0.10}

def rel(a, b):
    """a, b: dicts with game_id, team, player_id, mk."""
    if a["game_id"] != b["game_id"]: return None
    if a["player_id"] == b["player_id"]: return "same_player"
    return ("same" if a["team"] == b["team"] else "opp") + "_" + "_".join(sorted([a["mk"], b["mk"]]))

def joint_prob(legs, ps):
    """P(every leg hits) under a Gaussian copula with RHO for same-game pairs, independence across games."""
    from scipy.stats import norm, multivariate_normal
    k = len(legs)
    R = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            r = rel(legs[i], legs[j])
            R[i, j] = R[j, i] = 0.0 if r is None else RHO.get(r, 0.0)
    if np.allclose(R, np.eye(k)): return float(np.prod(ps))
    x = norm.ppf(np.clip(ps, 1e-6, 1 - 1e-6))
    return float(multivariate_normal(mean=np.zeros(k), cov=R).cdf(x))

def gap_rel(med, line):
    return float(np.clip((med - line) / max(line, 10.0), -1, 1))

def tag(g, p_line20=None):
    """Action: STEP_UP (alt over above FanDuel's line), AGREE (FanDuel has it), FADE (no over). p_line20 unused (tested, dropped)."""
    if g >= 0.15: return "STEP_UP"
    if g <= -0.15: return "FADE"
    return "AGREE"
