"""Pre-kickoff game features for model v1: python -m model_v1.features

Every feature for a game uses only games that kicked off before the first kickoff of that game's week (a week-level
cutoff, so a Thursday result never leaks into a Sunday game's features either way). Written to
data/model_v1/features/game_features.csv with `cutoff_utc` and `feature_asof_utc` = kickoff of the
latest game any rating used (always before `cutoff_utc`).

Ratings are exponentially-weighted ridge fits (half-life HALF_LIFE_DAYS, so last season counts about a third):
  score:   margin       = hfa + r_home - r_away
  epa:     off EPA/play = c + home + o_off - d_def        (net = o - d)
  points:  team points  = c + home + po_off + pd_def      (for totals)
  pace:    plays        = c + pp_off + pp_def
  market:  spread_line  = hfa + m_home - m_away           (what earlier closing lines said about each team)
           total_line   = c + t_home + t_away
QB: starter from nflverse schedules (known at inactives); QB EPA/dropback over the previous 2 years, shrunk to the
league mean with SHRINK_DB dropbacks; qb_change = starter differs from the team's previous game.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FEAT = ROOT / "data/model_v1/features"
HALF_LIFE_DAYS, RIDGE, SHRINK_DB, MIN_SEASON = 150.0, 2.0, 300.0, 2015


def schedule() -> pd.DataFrame:
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[g.season >= MIN_SEASON].copy()
    t = pd.to_datetime(g.gameday + " " + g.gametime.fillna("13:00")).dt.tz_localize("America/New_York")
    g["kickoff_utc"] = t.dt.tz_convert("UTC")
    g["wk"] = g.season * 100 + g.week
    g["cutoff_utc"] = g.groupby("wk").kickoff_utc.transform("min")
    return g.sort_values("kickoff_utc").reset_index(drop=True)


def _ridge(X: np.ndarray, y: np.ndarray, w: np.ndarray, n_free: int, lam: float = RIDGE) -> np.ndarray:
    """Weighted ridge; the first n_free columns (intercepts) are not penalised."""
    pen = np.full(X.shape[1], lam)
    pen[:n_free] = 1e-6
    A = (X * w[:, None]).T @ X + np.diag(pen)
    return np.linalg.solve(A, (X * w[:, None]).T @ y)


def ratings_at(cut, past: pd.DataFrame, tg: pd.DataFrame, teams: list[str]) -> dict:
    ix = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    out = {}
    if len(past) < 50:
        return out
    age = (cut - past.kickoff_utc).dt.total_seconds() / 86400
    w = 0.5 ** (age / HALF_LIFE_DAYS).to_numpy()
    h, a = past.home_team.map(ix).to_numpy(), past.away_team.map(ix).to_numpy()
    r = np.arange(len(past))

    def side_X():
        X = np.zeros((len(past), n + 1))
        X[:, 0] = 1
        X[r, 1 + h] += 1
        X[r, 1 + a] -= 1
        return X

    def sum_X():
        X = np.zeros((len(past), n + 1))
        X[:, 0] = 1
        X[r, 1 + h] += 1
        X[r, 1 + a] += 1
        return X

    out["score"] = _ridge(side_X(), past.result.to_numpy(float), w, 1)[1:]
    m = past.dropna(subset=["spread_line"])
    if len(m) == len(past):
        out["mkt"] = _ridge(side_X(), past.spread_line.to_numpy(float), w, 1)[1:]
        out["mkt_total"] = _ridge(sum_X(), past.total_line.to_numpy(float), w, 1)[1:]
    # team-game rows (offense perspective)
    t = tg[tg.game_id.isin(past.game_id)].merge(past[["game_id", "kickoff_utc", "home_team"]], on="game_id")
    if len(t):
        wt = 0.5 ** (((cut - t.kickoff_utc).dt.total_seconds() / 86400) / HALF_LIFE_DAYS).to_numpy()
        o, d = t.posteam.map(ix).to_numpy(), t.defteam.map(ix).to_numpy()
        rr = np.arange(len(t))
        X = np.zeros((len(t), 2 + 2 * n))
        X[:, 0] = 1
        X[:, 1] = (t.posteam == t.home_team).to_numpy(float)
        X[rr, 2 + o] = 1
        X[rr, 2 + n + d] = 1
        b = _ridge(X, (t.epa / t.plays).to_numpy(float), wt * t.plays.to_numpy() / 60, 2, lam=RIDGE * 25)
        out["epa_off"], out["epa_def"] = b[2:2 + n], b[2 + n:]
        b = _ridge(X, t.points.to_numpy(float), wt, 2)
        out["pts_off"], out["pts_def"] = b[2:2 + n], b[2 + n:]
        b = _ridge(X, t.plays.to_numpy(float), wt, 2)
        out["pace"] = b[2:2 + n] + b[2 + n:]
    return out


def team_points(g: pd.DataFrame) -> pd.DataFrame:
    tg = pd.read_csv(FEAT / "team_game_epa.csv")
    pts = pd.concat([g[["game_id", "home_team", "home_score"]].rename(columns={"home_team": "posteam", "home_score": "points"}),
                     g[["game_id", "away_team", "away_score"]].rename(columns={"away_team": "posteam", "away_score": "points"})])
    return tg.merge(pts, on=["game_id", "posteam"], how="inner").dropna(subset=["points"])


def qb_features(g: pd.DataFrame) -> pd.DataFrame:
    q = pd.read_csv(FEAT / "qb_game_epa.csv").merge(g[["game_id", "kickoff_utc"]], on="game_id")
    league = q.epa.sum() / q.dropbacks.sum()
    rows = []
    prev_starter: dict[str, str] = {}
    for x in g.itertuples():
        rec = {"game_id": x.game_id}
        for side in ("home", "away"):
            team, qb = getattr(x, f"{side}_team"), getattr(x, f"{side}_qb_id")
            hist = q[(q.passer_player_id == qb) & (q.kickoff_utc < x.cutoff_utc) &
                     (q.kickoff_utc >= x.cutoff_utc - pd.Timedelta(days=730))]
            db, epa = hist.dropbacks.sum(), hist.epa.sum()
            rec[f"{side}_qb_epa"] = (epa + SHRINK_DB * league) / (db + SHRINK_DB) if isinstance(qb, str) else np.nan
            rec[f"{side}_qb_db"] = db
            rec[f"{side}_qb_change"] = float(isinstance(qb, str) and team in prev_starter and prev_starter[team] != qb)
        rows.append(rec)
        if x.kickoff_utc < x.cutoff_utc + pd.Timedelta(days=6):   # record starters as games are reached
            for side in ("home", "away"):
                qb = getattr(x, f"{side}_qb_id")
                if isinstance(qb, str):
                    prev_starter[getattr(x, f"{side}_team")] = qb
    return pd.DataFrame(rows)


def build() -> pd.DataFrame:
    g = schedule()
    tg = team_points(g)
    teams = sorted(set(g.home_team) | set(g.away_team))
    ix = {t: i for i, t in enumerate(teams)}
    done = g.dropna(subset=["result"])
    rows = []
    for wk, games in g.groupby("wk", sort=True):
        cut = games.cutoff_utc.iloc[0]
        past = done[(done.kickoff_utc < cut) & (done.kickoff_utc >= cut - pd.Timedelta(days=800))]
        R = ratings_at(cut, past, tg, teams)
        for x in games.itertuples():
            h, a = ix[x.home_team], ix[x.away_team]
            rec = {"game_id": x.game_id, "cutoff_utc": cut, "feature_asof_utc": past.kickoff_utc.max(),
                   "n_past_games": len(past)}
            if R:
                rec["score_diff"] = R["score"][h] - R["score"][a]
                if "mkt" in R:
                    rec["mkt_diff"] = R["mkt"][h] - R["mkt"][a]
                    rec["mkt_total_rating"] = R["mkt_total"][h] + R["mkt_total"][a]
                if "epa_off" in R:
                    rec["epa_diff"] = (R["epa_off"][h] - R["epa_def"][h]) - (R["epa_off"][a] - R["epa_def"][a])
                    rec["epa_sum"] = R["epa_off"][h] + R["epa_def"][a] + R["epa_off"][a] + R["epa_def"][h]
                    rec["pts_sum"] = R["pts_off"][h] + R["pts_def"][a] + R["pts_off"][a] + R["pts_def"][h]
                    rec["pace_sum"] = R["pace"][h] + R["pace"][a]
            rows.append(rec)
    f = pd.DataFrame(rows)
    qb = qb_features(g)
    keep = ["game_id", "season", "week", "game_type", "kickoff_utc", "home_team", "away_team", "home_score", "away_score",
            "result", "total", "spread_line", "total_line", "home_moneyline", "away_moneyline", "home_spread_odds",
            "away_spread_odds", "over_odds", "under_odds", "home_rest", "away_rest", "div_game", "roof", "temp", "wind",
            "home_qb_id", "away_qb_id"]
    out = g[keep].merge(f, on="game_id").merge(qb, on="game_id")
    out["rest_diff"] = (out.home_rest.clip(upper=14) - out.away_rest.clip(upper=14))
    out["dome"] = out.roof.isin(["dome", "closed"]).astype(float)
    out["wind_out"] = np.where(out.dome == 1, 0.0, out.wind.fillna(0))
    out["cold"] = ((out.dome == 0) & (out.temp.fillna(60) <= 32)).astype(float)
    out["qb_epa_diff"] = out.home_qb_epa - out.away_qb_epa
    out["qb_epa_sum"] = out.home_qb_epa + out.away_qb_epa
    out["qb_change_diff"] = out.home_qb_change - out.away_qb_change
    FEAT.mkdir(parents=True, exist_ok=True)
    out.to_csv(FEAT / "game_features.csv", index=False)
    return out


if __name__ == "__main__":
    f = build()
    print(len(f), "games;", f.dropna(subset=["epa_diff"]).shape[0], "with ratings")
    print(f[["result", "spread_line", "score_diff", "mkt_diff", "epa_diff", "qb_epa_diff"]].corr().round(3))
