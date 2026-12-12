"""Walk-forward demo of the harness on 2024-25 FanDuel player props: python -m wf_backtest.demo_fanduel_props

Data: data/odds_history/clean/quotes_props.csv.gz (FanDuel receiving yards, receptions, rushing yards, ~14 min before
kickoff, saved Odds API bodies) and nflverse stats_player_week_2024/2025 for results and features.
Model (a deliberately simple challenger, not a production model): per market, a logistic regression on
  logit(FanDuel no-vig over prob), (trailing median - line)/max(line, 5), (trailing mean - line)/max(line, 5), thin history flag,
where the trailing stats use only the player's previous 8 games that kicked off before this game.
Walk-forward: one fold per season-week; each fold is fit only on games that kicked off before it.
Bets: whichever side has EV >= 2% at FanDuel's own price.
Caveat: there is no Pinnacle prop history for 2024-25, so the "market" here is FanDuel's own de-vigged price near
kickoff. That price is also the bet price, so CLV is zero by construction and is not reported.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from betmath import american_to_decimal, devig, implied_prob
from market_scanner.scan import norm_player
from wf_backtest.harness import evaluate
from wf_backtest.walkforward import walk_forward

STAT = {"player_receiving_yards": "receiving_yards", "player_receptions": "receptions", "player_rushing_yards": "rushing_yards"}
LOOKBACK, EV_MIN, L2 = 8, 0.02, 1.0
OUT = "wf_backtest/out"


def kickoffs() -> pd.Series:
    g = pd.read_csv("data/historical/nflverse/games.csv", usecols=["game_id", "gameday", "gametime"])
    t = pd.to_datetime(g.gameday + " " + g.gametime.fillna("13:00")).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    return pd.Series(t.values, index=g.game_id)


def paired_lines() -> pd.DataFrame:
    q = pd.read_csv("data/odds_history/clean/quotes_props.csv.gz")
    q = q[(q.season < 2026) & (q.book == "fanduel") & q.pregame & ~q.alt & q.market.isin(STAT)]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "market", "player", "line", "selection"]).tail(1)
    w = q.pivot_table(index=["game_id", "season", "week", "kickoff_utc", "market", "player", "line"], columns="selection",
                      values=["american", "snapshot_utc"], aggfunc="first")
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.dropna(subset=["american_over", "american_under"]).reset_index()
    w["bet_utc"] = pd.to_datetime(w[["snapshot_utc_over", "snapshot_utc_under"]].max(axis=1), utc=True)
    w["kickoff_utc"] = pd.to_datetime(w.kickoff_utc, utc=True)
    w["p_market"] = [devig([o, u], "multiplicative")[0] for o, u in zip(w.american_over, w.american_under)]
    # one main line per player-market-game: the one closest to a 50/50 price
    w["bal"] = (w.p_market - .5).abs()
    w = w.sort_values("bal").groupby(["game_id", "market", "player"]).head(1).drop(columns="bal")
    w["pkey"] = w.player.map(norm_player)
    return w


def player_games(ko: pd.Series) -> pd.DataFrame:
    s = pd.concat([pd.read_parquet(f"data/historical/nflverse/stats_player_week_{y}.parquet",
                                   columns=["player_display_name", "game_id", "season", "week", *STAT.values()])
                   for y in (2023, 2024, 2025) if __import__("os").path.exists(
                       f"data/historical/nflverse/stats_player_week_{y}.parquet")])
    s["pkey"] = s.player_display_name.map(norm_player)
    s["kickoff_utc"] = pd.to_datetime(s.game_id.map(ko), utc=True)
    return s.dropna(subset=["kickoff_utc"]).sort_values("kickoff_utc")


def add_features(w: pd.DataFrame, s: pd.DataFrame) -> pd.DataFrame:
    by = {k: g for k, g in s.groupby("pkey")}
    rows = []
    for r in w.itertuples():
        g = by.get(r.pkey)
        col = STAT[r.market]
        res = np.nan
        if g is not None:
            cur = g[g.game_id == r.game_id]
            res = cur[col].iloc[0] if len(cur) else np.nan
            prior = g[g.kickoff_utc < r.kickoff_utc].tail(LOOKBACK)
        else:
            prior = pd.DataFrame()
        n = len(prior)
        med = prior[col].median() if n else r.line
        mean = prior[col].mean() if n else r.line
        scale = max(r.line, 5.0)
        rows.append({"actual": res, "n_prior": n, "gap_med": (med - r.line) / scale, "gap_mean": (mean - r.line) / scale,
                     "feature_asof_utc": prior.kickoff_utc.max() if n else pd.NaT})
    f = pd.DataFrame(rows, index=w.index)
    out = pd.concat([w, f], axis=1)
    out["feature_asof_utc"] = pd.to_datetime(out.feature_asof_utc, utc=True)
    out = out.dropna(subset=["actual"])   # player did not record a stat line (inactive): voided
    out["y"] = (out.actual > out.line).astype(float)
    out["fold"] = out.season * 100 + out.week
    return out


def X(d: pd.DataFrame) -> np.ndarray:
    pm = d.p_market.clip(.02, .98)
    return np.c_[np.ones(len(d)), np.log(pm / (1 - pm)), d.gap_med.clip(-2, 2), d.gap_mean.clip(-2, 2), (d.n_prior < 3) * 1.0]


def fit_logit(x: np.ndarray, y: np.ndarray, l2: float = L2) -> np.ndarray:
    b = np.zeros(x.shape[1])
    b[1] = 1.0                      # start at "trust the market"
    prior = np.r_[0, 1, 0, 0, 0]    # shrink toward the market, not toward zero
    for _ in range(50):
        p = 1 / (1 + np.exp(-x @ b))
        g = x.T @ (p - y) + l2 * (b - prior)
        h = (x * (p * (1 - p))[:, None]).T @ x + l2 * np.eye(len(b))
        step = np.linalg.solve(h, g)
        b -= step
        if np.abs(step).max() < 1e-8:
            break
    return b


def fit(train: pd.DataFrame):
    return {m: fit_logit(X(g), g.y.to_numpy()) for m, g in train.groupby("market")}


def predict(model, test: pd.DataFrame) -> np.ndarray:
    p = np.empty(len(test))
    for m, idx in test.groupby("market").groups.items():
        loc = test.index.get_indexer(idx)
        b = model.get(m)
        p[loc] = test.loc[idx, "p_market"] if b is None else 1 / (1 + np.exp(-X(test.loc[idx]) @ b))
    return p


def bets_of(r: pd.DataFrame) -> pd.DataFrame:
    out = []
    for x in r.itertuples():
        for side, p, a, won in (("over", x.p_model, x.american_over, x.y == 1), ("under", 1 - x.p_model, x.american_under, x.y == 0)):
            ev = p * (american_to_decimal(a) - 1) - (1 - p)
            if ev >= EV_MIN:
                out.append({"game_id": x.game_id, "kickoff_utc": x.kickoff_utc, "bet_utc": x.bet_utc,
                            "feature_asof_utc": x.feature_asof_utc, "train_max_kickoff_utc": x.train_max_kickoff_utc,
                            "market": x.market, "player": x.player, "line": x.line, "side": side, "american": a,
                            "p_model": p, "ev": ev, "result": "win" if won else "lose", "season": x.season})
    return pd.DataFrame(out)


def main():
    ko = kickoffs()
    w = add_features(paired_lines(), player_games(ko))
    print(f"{len(w)} paired main lines, {w.game_id.nunique()} games; features from prior games only")
    r = walk_forward(w, fit, predict, fold_col="fold", min_train=1500)
    b = bets_of(r)
    notes = ["2024-25 FanDuel receiving yards, receptions and rushing yards, main line ~14 min before kickoff (saved Odds API bodies).",
             "Market = FanDuel's own no-vig price (multiplicative); no Pinnacle prop history exists for these seasons, so CLV "
             "cannot be measured and the market baseline is a soft book.",
             f"Model = per-market logistic on logit(market) + trailing-{LOOKBACK} median/mean gap vs line, refit every week "
             "on earlier weeks only, shrunk toward the market (L2 to coefficient 1 on the market logit).",
             f"Bets = either side with EV >= {EV_MIN:.0%} at FanDuel's price. Players with no stat line (inactive) are void."]
    rep = evaluate("FanDuel props walk-forward 2024-25", r, b, OUT, notes=notes)
    p, bt = rep["probability"], rep["bets"]
    print(f"rows={p['n']} ll model={p['log_loss_model_same_rows']:.4f} market={p['log_loss_market']:.4f} "
          f"diff={p['log_loss_diff_model_minus_market']:+.4f} ci={[round(v, 4) for v in p['log_loss_diff_ci']]}")
    print(f"bets={bt['graded']} roi={bt['roi']:+.3f} ci={[round(v, 3) for v in bt['roi_ci']]} bank={bt['end_bankroll']:.1f} "
          f"dd={bt['max_drawdown']:.3f} leak_rows={rep['leakage_rows']} leak_bets={rep['leakage_bets']}")
    for m, g in r.groupby("market"):
        from wf_backtest.metrics import log_loss
        print(f"  {m:25s} n={len(g)} ll model={log_loss(g.p_model, g.y):.4f} market={log_loss(g.p_market, g.y):.4f}")
    if len(b):
        print(b.groupby(["market", "side"]).apply(lambda g: pd.Series({"n": len(g), "win": (g.result == "win").mean(),
              "roi": np.mean([american_to_decimal(a) - 1 if x == "win" else -1 for a, x in zip(g.american, g.result)])})))
    b.to_csv(f"{OUT}/fanduel_props_wf_bets.csv", index=False)


if __name__ == "__main__":
    main()
