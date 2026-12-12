"""Round-3 pregame player tiers (PREREGISTRATION_R3.md). OPT-IN research code; no player names anywhere.

Every number comes from plays strictly before the cutoff week (common.window). The window for a player is his last 8
team-games with >= 1 touch (target or carry) for his latest team. Missing or thin evidence gives tier "U" (pooled
parameters), never a silent Tier 3.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import common as CM

WR_TIERS = ("1A", "1B", "2", "3", "U")
RB_TIERS = ("1A", "1B", "2", "3", "U")
EXPL_RUN = 12
K_EXP = 80
MIN_G, MIN_T, MIN_C = 3, 12, 20


def receiver_tier(s: float | None, adot: float | None, pos: str | None, games: int, targets: float) -> str:
    """Precedence exactly as preregistered (first match wins)."""
    if s is None or adot is None or pos is None or not np.isfinite(s) or not np.isfinite(adot) or games < MIN_G or targets < MIN_T:
        return "U"
    if s >= 0.24 and adot < 12.5:
        return "1A"
    if s >= 0.18 and adot >= 12.5:
        return "1B"
    if 0.16 <= s < 0.24 or (pos == "TE" and s >= 0.15):
        return "2"
    return "3"


def rb_tier(c: float | None, e: float | None, tshare: float | None, games: int, carries: float) -> str:
    if c is None or e is None or tshare is None or not all(np.isfinite(x) for x in (c, e, tshare)) or games < MIN_G or carries < MIN_C:
        return "U"
    if c >= 0.55 and (e >= 0.11 or tshare >= 0.10):
        return "1A"
    if c >= 0.55:
        return "1B"
    if c >= 0.38:
        return "2"
    return "3"


def _designed(P: pd.DataFrame) -> pd.DataFrame:
    return P[(P.rush_attempt == 1) & P.rusher_player_id.notna() & (P.qb_scramble.fillna(0) == 0) & (P.qb_kneel.fillna(0) == 0)]


def _targets(P: pd.DataFrame) -> pd.DataFrame:
    return P[(P.pass_attempt == 1) & P.receiver_player_id.notna() & (P.sack != 1)]


class TierState:
    """Point-in-time usage windows and tiers for one (season, week) cutoff."""

    def __init__(self, pbp: pd.DataFrame, season: int, week: int, prior_w: float = 0.5):
        P = CM.window(pbp, season, week, prior_w)
        self.season, self.week = season, week
        pos = CM.positions()
        T, C = _targets(P), _designed(P)
        key = ["season", "week", "game_id", "posteam"]
        touch = pd.concat([
            T[key + ["receiver_player_id", "air_yards"]].rename(columns={"receiver_player_id": "pid"}).assign(t=1, c=0, e=0, ay=lambda d: d.air_yards.fillna(0.0), ay_n=lambda d: d.air_yards.notna().astype(int)),
            C[key + ["rusher_player_id", "yards_gained"]].rename(columns={"rusher_player_id": "pid"}).assign(t=0, c=1, e=lambda d: (d.yards_gained > EXPL_RUN).astype(int), ay=0.0, ay_n=0),
        ])
        pg = touch.groupby(key + ["pid"])[["t", "c", "e", "ay", "ay_n"]].sum().reset_index()
        tt = T.groupby(key).size().rename("tt")
        tc = C.groupby(key).size().rename("tc")
        pg = pg.join(tt, on=key).join(tc, on=key).fillna({"tt": 0, "tc": 0}).sort_values(["season", "week"])
        last_team = pg.groupby("pid").posteam.last()
        pg = pg[pg.posteam.values == last_team.reindex(pg.pid).values]
        l8 = pg.groupby("pid").tail(8).groupby("pid").agg(g=("t", "size"), t=("t", "sum"), c=("c", "sum"), e=("e", "sum"),
                                                         ay=("ay", "sum"), ay_n=("ay_n", "sum"), tt=("tt", "sum"), tc=("tc", "sum"))
        l8["team"] = last_team.reindex(l8.index)
        l8["pos"] = [("RB" if pos.get(p) == "FB" else pos.get(p)) for p in l8.index]
        l8["tshare"] = (l8.t + 0.5) / (l8.tt + 5)
        l8["cshare"] = (l8.c + 0.5) / (l8.tc + 5)
        # league explosive-run rate (all non-QB designed carries in the window, weighted) = the global lagged prior
        nonqb = C[C.rusher_player_id.map(pos) != "QB"]
        self.lg_pexp = float(np.average(nonqb.yards_gained > EXPL_RUN, weights=nonqb.wt)) if len(nonqb) else 0.08
        l8["pexp_global"] = (l8.e + K_EXP * self.lg_pexp) / (l8.c + K_EXP)
        # aDOT shrunk k=30 to the position mean (round-1 definition, unweighted inside the 8-game window)
        adot_pos = {p: float(T[T.receiver_player_id.map(pos).replace({"FB": "RB"}) == p].air_yards.dropna().mean())
                    if ((T.receiver_player_id.map(pos).replace({"FB": "RB"}) == p) & T.air_yards.notna()).any() else 8.0 for p in ("WR", "TE", "RB")}
        self.adot_pos = adot_pos
        l8["adot"] = [(r.ay + 30 * adot_pos.get(r.pos, 8.0)) / (r.ay_n + 30) if r.pos in adot_pos and r.ay_n > 0 else np.nan for r in l8.itertuples()]
        l8["wtier"] = [receiver_tier(r.tshare, r.adot, r.pos if r.pos in ("WR", "TE", "RB") else None, int(r.g), float(r.t))
                       for r in l8.itertuples()]
        l8["rtier"] = [rb_tier(r.cshare, r.pexp_global, r.tshare, int(r.g), float(r.c)) if r.pos == "RB" else "U"
                       for r in l8.itertuples()]
        # tier explosive priors, estimated only after tiers are assigned (pooled raw rates of the tier's backs)
        backs = l8[l8.pos == "RB"]
        self.tier_pexp = {}
        for t in RB_TIERS:
            b = backs[backs.rtier == t]
            n = float(b.c.sum())
            self.tier_pexp[t] = float((b.e.sum() + K_EXP * self.lg_pexp) / (n + K_EXP)) if t != "U" else self.lg_pexp
        backs = backs.assign(pexp_tier=[(r.e + K_EXP * self.tier_pexp[r.rtier]) / (r.c + K_EXP) for r in backs.itertuples()])
        self.pexp_tier = backs.pexp_tier.to_dict()
        self.T = l8

    def wtier(self, pid) -> str:
        return self.T.wtier.get(pid, "U") if pid in self.T.index else "U"

    def rtier(self, pid) -> str:
        return self.T.rtier.get(pid, "U") if pid in self.T.index else "U"

    def tshare(self, pid, default=0.03) -> float:
        return float(self.T.tshare[pid]) if pid in self.T.index else default

    def cshare(self, pid, default=0.03) -> float:
        return float(self.T.cshare[pid]) if pid in self.T.index else default

    def pexp(self, pid) -> float:
        return float(self.pexp_tier.get(pid, self.lg_pexp))

    def features(self, pid) -> dict:
        """Every pregame tier input for one player (used by the leakage audit)."""
        if pid not in self.T.index:
            return {"pid": pid, "wtier": "U", "rtier": "U"}
        r = self.T.loc[pid]
        return {"pid": pid, **{k: (float(r[k]) if isinstance(r[k], (int, float, np.floating, np.integer)) else r[k])
                               for k in ("g", "t", "c", "e", "tt", "tc", "tshare", "cshare", "pexp_global", "adot", "wtier", "rtier", "team")},
                "pexp_tier": self.pexp(pid)}
