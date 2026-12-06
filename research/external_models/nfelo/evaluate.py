"""Independent test of the public nfelo NFL model (github.com/greerreNFL/nfelo, nfeloapp.com).

Three questions:
  1. Can we reproduce its published backtest record (56.6% ATS vs open, +184.6u since 2009)?
  2. What did its REAL, pre-kickoff projections earn (2024-2026, rebuilt from git history by extract.py)?
  3. Are its win probabilities more accurate than the de-vigged closing moneyline?

Inputs: pit.csv (extract.py), the nfelo clone (current nfelo_games.csv), our nflverse games.csv.
Writes results.json and bets_pit.csv next to this file. Research only: nothing here places a bet.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from betmath import devig  # noqa: E402
from betmath import keynumbers as kn  # noqa: E402

WIN_110 = 100 / 110
RNG = np.random.default_rng(7)


def results_table():
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[g.game_type == "REG"].dropna(subset=["result"])
    g["close_home_line"] = -g.spread_line                       # nflverse: positive spread_line = home favoured
    return g.set_index("game_id")


def settle(side_line, side_margin):
    """+1 win, 0 push, -1 loss for a side at handicap side_line whose margin is side_margin."""
    x = side_margin + side_line
    return np.sign(np.round(x, 6))


def grade(df, mkt_col, nfelo_col, price_home=None, price_away=None, min_gap=0.0):
    """Bet the side nfelo prefers vs the line in mkt_col (home handicap, betting notation) when the gap >= min_gap."""
    d = df.dropna(subset=[mkt_col, nfelo_col, "home_margin"]).copy()
    gap = d[mkt_col] - d[nfelo_col]                 # > 0: nfelo rates home better than the market -> bet home
    d = d[(gap.abs() >= max(min_gap, 1e-9))]
    gap = gap.loc[d.index]
    home = gap > 0
    d["side"] = np.where(home, "home", "away")
    d["bet_line"] = np.where(home, d[mkt_col], -d[mkt_col])
    d["side_margin"] = np.where(home, d.home_margin, -d.home_margin)
    d["outcome"] = settle(d.bet_line, d.side_margin)
    if price_home is not None:
        am = np.where(home, d[price_home], d[price_away]).astype(float)
        am = np.where(np.isnan(am), -110.0, am)
    else:
        am = np.full(len(d), -110.0)
    win_pay = np.where(am > 0, am / 100, 100 / np.abs(am))
    d["american"] = am
    d["ret"] = np.where(d.outcome > 0, win_pay, np.where(d.outcome < 0, -1.0, 0.0))
    return d


def summarize(d, label):
    n = len(d)
    if n == 0:
        return {"label": label, "n": 0}
    w, l, p = int((d.outcome > 0).sum()), int((d.outcome < 0).sum()), int((d.outcome == 0).sum())
    roi = d.ret.mean()
    se = d.ret.std(ddof=1) / math.sqrt(n)
    out = {"label": label, "n": n, "w": w, "l": l, "p": p, "win_pct": round(100 * w / max(w + l, 1), 1),
           "roi_pct": round(100 * roi, 1), "roi_ci95": [round(100 * (roi - 1.96 * se), 1), round(100 * (roi + 1.96 * se), 1)],
           "units": round(d.ret.sum(), 1)}
    if "clv_pts" in d:
        out["clv_pts_mean"] = round(d.clv_pts.mean(), 2)
        out["beat_close_pct"] = round(100 * (d.clv_pts > 0).mean(), 1)
        out["close_implied_ev_pct"] = round(100 * d.close_ev.mean(), 2)
        se2 = d.close_ev.std(ddof=1) / math.sqrt(n)
        out["close_implied_ev_ci95"] = [round(100 * (d.close_ev.mean() - 1.96 * se2), 2),
                                        round(100 * (d.close_ev.mean() + 1.96 * se2), 2)]
    return out


_pmf_cache = {}


def close_ev(row, games_by_season):
    """Expected return per $1 at -110 for the bet line, using the key-number margin distribution centred on the close."""
    fav_by = -(row.close_home_line if row.side == "home" else -row.close_home_line)
    key = (row.season, round(fav_by * 2) / 2)
    if key not in _pmf_cache:
        _pmf_cache[key] = kn.margin_pmf(key[1], games_by_season[row.season])["pmf"]
    pr = kn.side_probs(_pmf_cache[key], row.bet_line)
    return pr["win"] * WIN_110 - pr["lose"]


def add_clv(d, games_by_season):
    d = d.copy()
    close_side = np.where(d.side == "home", d.close_home_line, -d.close_home_line)
    d["clv_pts"] = d.bet_line - close_side             # + = we got more points than the close offered
    d["close_ev"] = [close_ev(r, games_by_season) for r in d.itertuples()]
    return d


def log_loss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def prob_scores(df, prob_col, label):
    d = df.dropna(subset=[prob_col, "home_moneyline", "away_moneyline", "home_margin"])
    d = d[d.home_margin != 0]
    y = (d.home_margin > 0).astype(float).values
    mkt = np.array([devig([h, a])[0] for h, a in zip(d.home_moneyline, d.away_moneyline)])
    p = d[prob_col].values
    ll_m, ll_x = log_loss(p, y), log_loss(mkt, y)
    diff = -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1))) + \
        (y * np.log(mkt) + (1 - y) * np.log(1 - mkt))
    se = diff.std(ddof=1) / math.sqrt(len(diff))
    return {"label": label, "n": len(d), "log_loss_model": round(ll_m, 4), "log_loss_market": round(ll_x, 4),
            "log_loss_diff": round(ll_m - ll_x, 4), "diff_ci95": [round(diff.mean() - 1.96 * se, 4), round(diff.mean() + 1.96 * se, 4)],
            "brier_model": round(float(np.mean((p - y) ** 2)), 4), "brier_market": round(float(np.mean((mkt - y) ** 2)), 4)}


def main(nfelo_repo):
    res = results_table()
    games_by_season = {s: kn.load_games(before=f"{s}-08-01") for s in range(2009, 2027)}
    cols = ["season", "week", "home_margin", "close_home_line", "home_spread_odds", "away_spread_odds",
            "home_moneyline", "away_moneyline"]
    R = res.rename(columns={"result": "home_margin"})[cols]
    out = {}

    # 1. Published backtest, as nfelo's current files compute it (current model re-run over 2009-2026)
    cur = pd.read_csv(Path(nfelo_repo) / "output_data/nfelo_games.csv").set_index("game_id")
    retro = cur[["nfelo_home_line_open", "nfelo_home_line_close", "home_line_open", "home_line_close",
                 "nfelo_home_probability_close"]].join(R, how="inner")
    out["retro_vs_open_all"] = summarize(grade(retro, "home_line_open", "nfelo_home_line_open"), "retro, vs open, 2009-2026")
    out["retro_vs_close_all"] = summarize(grade(retro, "home_line_close", "nfelo_home_line_close"), "retro, vs close, 2009-2026")
    for s0, s1 in [(2009, 2023), (2024, 2026)]:
        sub = retro[retro.season.between(s0, s1)]
        out[f"retro_vs_open_{s0}_{s1}"] = summarize(grade(sub, "home_line_open", "nfelo_home_line_open"), f"retro, vs open, {s0}-{s1}")
        out[f"retro_vs_close_{s0}_{s1}"] = summarize(grade(sub, "home_line_close", "nfelo_home_line_close"), f"retro, vs close, {s0}-{s1}")

    # 2. Point-in-time projections (committed before kickoff)
    pit = pd.read_csv(HERE / "pit.csv")
    pit = pit[pit.pregame].set_index("game_id").join(R, how="inner")
    pit["nfelo_line"] = pit.home_closing_line_rounded_nfelo
    out["pit_hours_before_kick"] = pit.hours_before_kick.describe().round(1).to_dict()
    pit_rows = []
    for gap in (0, 1, 2, 3):
        d = add_clv(grade(pit, "home_line_close", "nfelo_line", min_gap=gap), games_by_season)
        out[f"pit_posted_gap{gap}"] = summarize(d, f"point-in-time, line when posted, gap>={gap}")
        if gap == 0:
            pit_rows.append(d.assign(rule="posted_gap0"))
        d = grade(pit, "close_home_line", "nfelo_line", "home_spread_odds", "away_spread_odds", min_gap=gap)
        out[f"pit_close_gap{gap}"] = summarize(d, f"point-in-time, closing line + real juice, gap>={gap}")
        d = grade(pit, "home_line_open", "nfelo_line", min_gap=gap)
        out[f"pit_open_gap{gap}"] = summarize(d, f"point-in-time, OPENING line (not bettable: posted later), gap>={gap}")
    # nfelo's own EV flag at the posted line
    ev = pit.dropna(subset=["home_ev", "away_ev"])
    ev = ev[(ev.home_ev > 0) | (ev.away_ev > 0)].copy()
    ev["nfelo_line_ev"] = np.where(ev.home_ev > 0, ev.home_line_close - 0.5, ev.home_line_close + 0.5)
    d = add_clv(grade(ev, "home_line_close", "nfelo_line_ev"), games_by_season)
    out["pit_posted_nfelo_ev_flag"] = summarize(d, "point-in-time, nfelo EV>0 flag, line when posted")
    for s in (2024, 2025, 2026):
        d = add_clv(grade(pit[pit.season == s], "home_line_close", "nfelo_line"), games_by_season)
        out[f"pit_posted_gap0_{s}"] = summarize(d, f"point-in-time, line when posted, {s}")
    pd.concat(pit_rows).reset_index().to_csv(HERE / "bets_pit.csv", index=False)

    # 3. Probability accuracy vs the de-vigged closing moneyline
    out["prob_pit"] = prob_scores(pit, "home_probability_nfelo", "point-in-time 2024-2026")
    out["prob_retro_2009_2023"] = prob_scores(retro[retro.season <= 2023], "nfelo_home_probability_close", "retro 2009-2023")
    out["prob_retro_2024_2026"] = prob_scores(retro[retro.season >= 2024], "nfelo_home_probability_close", "retro 2024-2026")

    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    for k, v in out.items():
        print(k, json.dumps(v))


if __name__ == "__main__":
    main(sys.argv[1])
