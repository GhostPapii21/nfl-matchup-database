"""Production mechanism profiles: competitive vs garbage-time volume, explosive dependency, YAC, red zone.

Per player, as of a date, from nflverse play-by-play only:
  competitive snaps      offense win probability (nflverse ``wp``, pre-snap) within [0.10, 0.90]
  garbage snaps          everything else (trailing or leading so heavily the game is decided)
  explosive_dependency   share of receiving yards from receptions of 20+ yards (rushing: runs of 15+)
  yac_share              yards after catch / receiving yards
  rz_target_share        player's share of the team's targets inside the opponent 20
  competitive_target_share / garbage_target_share
Not measurable from free 2026 data (stated, never filled): catchable-target rate, route compatibility,
first-read share, routes run. Those fields are returned as None with the reason.

Chronological tests (each week predicted from strictly earlier games, 2026 weeks 4..latest):
  T1  next-game target share: competitive-only trailing share vs all-snap trailing share (MAE, paired by game)
  T2  explosive dependency as a regression signal: does a high explosive share predict next-game receiving
      yards below the trailing mean? (slope of (next - trailing mean) on explosive share, bootstrap CI)

    python -m engines.coaching.mechanisms holdout --out research/ghost6_v51/mechanism_holdout.json
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from .profiles import load

WP_LO, WP_HI = 0.10, 0.90
NOT_MEASURABLE = {"catchable_target_rate": "no free charting of target catchability in 2026",
                  "route_compatibility": "no 2026 route participation", "first_read_share": "not charted in free data",
                  "routes_run": "no 2026 route participation"}


def player_games(p: pd.DataFrame) -> pd.DataFrame:
    t = p[p.is_db & p.receiver_player_id.notna() & (p.pass_attempt.fillna(0) == 1) & (p.sack.fillna(0) == 0)].copy()
    t["comp"] = t.wp.between(WP_LO, WP_HI)
    t["rz"] = t.yardline_100 <= 20
    ry = t.receiving_yards.fillna(0)
    t["ry"] = ry
    t["expl"] = np.where(ry >= 20, ry, 0)
    t["yac"] = t.yards_after_catch.fillna(0).where(t.complete_pass == 1, 0)
    team = t.groupby(["game_id", "posteam"]).agg(tm_tgt=("play_id", "size"), tm_comp=("comp", "sum"),
                                                 tm_rz=("rz", "sum"), game_date=("game_date", "first"),
                                                 season=("season", "first"), week=("week", "first"))
    pl = t.groupby(["game_id", "posteam", "receiver_player_id"]).agg(
        tgt=("play_id", "size"), tgt_comp=("comp", "sum"), tgt_rz=("rz", "sum"), rec_yds=("ry", "sum"),
        expl_yds=("expl", "sum"), yac=("yac", "sum"))
    d = pl.join(team, on=["game_id", "posteam"]).reset_index().rename(columns={"receiver_player_id": "player"})
    d["tgt_garb"] = d.tgt - d.tgt_comp
    d["tm_garb"] = d.tm_tgt - d.tm_comp
    return d


def profile(player: str, as_of: str) -> dict:
    d = player_games(load())
    d = d[(d.player == player) & (d.game_date < as_of)]
    if not len(d):
        return {"player": player, "as_of": as_of, "games": 0}
    s = d.sum(numeric_only=True)
    return {"player": player, "as_of": as_of, "games": int(len(d)), "max_data_date": str(d.game_date.max()),
            "competitive_target_share": round(float(s.tgt_comp / max(s.tm_comp, 1)), 4),
            "garbage_target_share": round(float(s.tgt_garb / max(s.tm_garb, 1)), 4) if s.tm_garb else None,
            "garbage_share_of_targets": round(float(s.tgt_garb / max(s.tgt, 1)), 4),
            "explosive_dependency": round(float(s.expl_yds / s.rec_yds), 4) if s.rec_yds > 0 else None,
            "yac_share": round(float(s.yac / s.rec_yds), 4) if s.rec_yds > 0 else None,
            "rz_target_share": round(float(s.tgt_rz / max(s.tm_rz, 1)), 4),
            "n_targets": int(s.tgt), "n_rz_targets": int(s.tgt_rz),
            "not_measurable": NOT_MEASURABLE, "status": "research_only"}


def _boot_ci(per_game: pd.Series, B=2000, seed=5):
    rng = np.random.default_rng(seed)
    v = per_game.values
    bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(B)]
    return [round(float(x), 5) for x in np.quantile(bs, [0.05, 0.95])]


def holdout(start="2026-09-24", min_prior_games=3, window=8) -> dict:
    d = player_games(load())
    d = d.sort_values("game_date")
    weeks = d[d.game_date >= start][["season", "week"]].drop_duplicates().values.tolist()
    rows = []
    for s, w in weeks:
        test = d[(d.season == s) & (d.week == w)]
        cutoff = test.game_date.min()
        prior = d[(d.game_date < cutoff) & (d.season == s)]
        # last `window` games per player in the same season, on the same team
        prior = prior.groupby(["player", "posteam"]).tail(window)
        agg = prior.groupby(["player", "posteam"]).agg(g=("game_id", "nunique"), tgt=("tgt", "sum"),
                                                        tm=("tm_tgt", "sum"), tc=("tgt_comp", "sum"),
                                                        tmc=("tm_comp", "sum"), ry=("rec_yds", "sum"),
                                                        ex=("expl_yds", "sum"))
        agg = agg[agg.g >= min_prior_games]
        te = test.set_index(["player", "posteam"])
        j = agg.join(te[["game_id", "tgt", "tm_tgt", "rec_yds"]], how="inner", rsuffix="_next")
        j["share_all"] = j.tgt / j.tm.clip(lower=1)
        j["share_comp"] = j.tc / j.tmc.clip(lower=1)
        j["share_next"] = j.tgt_next / j.tm_tgt.clip(lower=1)
        j["ry_mean"] = j.ry / j.g
        j["expl"] = (j.ex / j.ry).where(j.ry > 0)
        rows.append(j.reset_index().assign(season=s, week=w))
    r = pd.concat(rows)
    r["d_mae"] = (r.share_comp - r.share_next).abs() - (r.share_all - r.share_next).abs()
    pg = r.groupby("game_id").d_mae.mean()
    ci = _boot_ci(pg)
    out = {"start": start, "weeks": len(weeks), "n_player_games": int(len(r)),
           "T1_target_share": dict(mae_all_snaps=round(float((r.share_all - r.share_next).abs().mean()), 5),
                                   mae_competitive_only=round(float((r.share_comp - r.share_next).abs().mean()), 5),
                                   diff=round(float(r.d_mae.mean()), 5), ci90=ci,
                                   verdict="promote" if ci[1] < 0 else "not_promoted")}
    e = r.dropna(subset=["expl"])
    e = e[e.ry_mean >= 20]
    resid = e.rec_yds - e.ry_mean
    x = e.expl - e.expl.mean()
    slope = float((x * resid).sum() / (x ** 2).sum())
    rng = np.random.default_rng(9)
    games = e.game_id.unique()
    bs = []
    for _ in range(2000):
        gs = rng.choice(games, len(games))
        idx = np.concatenate([np.flatnonzero(e.game_id.values == g) for g in gs])
        xx = x.values[idx] - x.values[idx].mean()
        bs.append(float((xx * resid.values[idx]).sum() / max((xx ** 2).sum(), 1e-9)))
    lo, hi = np.quantile(bs, [0.05, 0.95])
    # partial slope controlling for the trailing mean itself (big trailing means regress anyway)
    X = np.column_stack([np.ones(len(e)), e.expl.values, e.ry_mean.values])
    beta = np.linalg.lstsq(X, resid.values, rcond=None)[0]
    bp = []
    for _ in range(1000):
        gs = rng.choice(games, len(games))
        idx = np.concatenate([np.flatnonzero(e.game_id.values == g) for g in gs])
        bp.append(float(np.linalg.lstsq(X[idx], resid.values[idx], rcond=None)[0][1]))
    plo, phi = np.quantile(bp, [0.05, 0.95])
    out["T2_explosive_regression"] = dict(n=int(len(e)), slope_yds_per_unit_share=round(slope, 3),
                                          partial_slope_given_trailing_mean=round(float(beta[1]), 3),
                                          partial_ci90=[round(plo, 3), round(phi, 3)],
                                          ci90=[round(lo, 3), round(hi, 3)],
                                          mean_residual=round(float(resid.mean()), 3),
                                          verdict="signal" if phi < 0 else "not_proven_beyond_mean_regression")
    out["status"] = "research_only" if out["T1_target_share"]["verdict"] != "promote" else "validated"
    out["not_measurable"] = NOT_MEASURABLE
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    h = sub.add_parser("holdout")
    h.add_argument("--start", default="2026-09-24")
    h.add_argument("--out")
    q = sub.add_parser("profile")
    q.add_argument("--player", required=True)
    q.add_argument("--as-of", required=True)
    a = ap.parse_args(argv)
    r = holdout(a.start) if a.cmd == "holdout" else profile(a.player, a.as_of)
    if a.cmd == "holdout" and a.out:
        json.dump(r, open(a.out, "w"), indent=1)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
