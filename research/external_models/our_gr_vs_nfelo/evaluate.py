"""Score OUR engine (sim_v7 gr, walk-forward) against nfelo and the market, December 2021 to now.

Market lines (open and close, with prices) come from nfelo's published nfelo_games.csv: the line history the repo
lacks before 2026. Results and closing moneylines come from nflverse games.csv.

Models scored on the same games:
  ours_raw   gr simulated margin distribution as is (no home-field term, no fitting)
  ours_cal   gr mean margin recalibrated walk-forward (OLS on games before the season starts; for Dec 2021,
             on 2021 games before 2021-12-01), turned into a distribution with betmath.keynumbers
  nfelo_pit  nfelo projection committed before kickoff (2024-2026 only, from ../nfelo/pit.csv)
  nfelo_retro nfelo's current re-run file (whole window; partly fitted on these games)
  market     closing line / de-vigged closing moneyline

Usage: python3 evaluate.py /path/to/nfelo/clone      Writes results.json.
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
import importlib.util  # noqa: E402

from betmath import devig  # noqa: E402
from betmath import keynumbers as kn  # noqa: E402

_spec = importlib.util.spec_from_file_location("nfelo_eval", HERE.parent / "nfelo" / "evaluate.py")
_nf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_nf)
add_clv, settle, summarize = _nf.add_clv, _nf.settle, _nf.summarize

START = "2021-12-01"
MARGIN_LO = -80
GAMES_BY_SEASON = {s: kn.load_games(before=f"{s}-08-01") for s in range(2021, 2027)}
_PMF = {}


def pmf_for_home_margin(mu, season):
    """Key-number margin pmf for the home side, centred on projected home margin mu."""
    k = (season, round(abs(mu) * 2) / 2)
    if k not in _PMF:
        _PMF[k] = kn.margin_pmf(k[1], GAMES_BY_SEASON[season])["pmf"]
    p = _PMF[k]
    return p if mu >= 0 else {-m: v for m, v in p.items()}


def hist_pmf(js):
    c = np.array(json.loads(js), float)
    return {i + MARGIN_LO: v for i, v in enumerate(c / c.sum()) if v > 0}


def cover(pmf, home_line):
    """Home win / push / lose at home handicap home_line (home covers when margin + line > 0)."""
    return kn.side_probs(pmf, home_line)


def load():
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[(g.game_type == "REG") & (g.season >= 2021) & g.result.notna()].set_index("game_id")
    g = g.rename(columns={"result": "home_margin"})
    nf = pd.read_csv(Path(sys.argv[1]) / "output_data/nfelo_games.csv").set_index("game_id")
    mk = nf[["home_line_open", "home_line_close", "home_line_open_price", "away_line_open_price",
             "home_line_close_price", "away_line_close_price", "nfelo_home_line_open", "nfelo_home_line_close",
             "nfelo_home_probability_close"]]
    s = pd.read_csv(HERE / "sims.csv.gz").set_index("game_id")
    s = s[s.get("error").isna()] if "error" in s else s
    d = g[["season", "week", "gameday", "home_team", "away_team", "home_margin", "total", "spread_line",
           "home_moneyline", "away_moneyline", "home_spread_odds", "away_spread_odds"]].join(mk).join(
        s[["home_pts", "away_pts", "margin_mean", "p_home_win", "margin_hist"]], how="inner")
    d["close_home_line"] = d.home_line_close.fillna(-d.spread_line)
    pit = pd.read_csv(HERE.parent / "nfelo/pit.csv")
    pit = pit[pit.pregame].set_index("game_id")[["home_closing_line_rounded_nfelo", "home_probability_nfelo"]]
    return d.join(pit.rename(columns={"home_closing_line_rounded_nfelo": "nfelo_pit_line",
                                      "home_probability_nfelo": "nfelo_pit_prob"}))


def calibrate(d):
    """Walk-forward OLS of actual home margin on simulated mean margin."""
    d = d.copy()
    d["ours_cal_mu"] = np.nan
    fits = {}
    for s in sorted(d.season.unique()):
        cut = START if s == 2021 else f"{s}-08-01"
        test = d.season == s if s > 2021 else (d.season == s) & (d.gameday >= START)
        tr = d[d.gameday < cut]
        b, a = np.polyfit(tr.margin_mean, tr.home_margin, 1)
        fits[int(s)] = {"train_games": len(tr), "intercept_hfa": round(a, 2), "slope": round(b, 3)}
        d.loc[test, "ours_cal_mu"] = a + b * d.loc[test, "margin_mean"]
    return d[d.gameday >= START].copy(), fits


def add_model_probs(d):
    d = d.copy()
    raw = [hist_pmf(h) for h in d.margin_hist]
    cal = [pmf_for_home_margin(mu, s) for mu, s in zip(d.ours_cal_mu, d.season)]
    d["ours_raw_pwin"] = [sum(v for m, v in p.items() if m > 0) + 0.5 * p.get(0, 0) for p in raw]
    d["ours_cal_pwin"] = [sum(v for m, v in p.items() if m > 0) + 0.5 * p.get(0, 0) for p in cal]
    for tag, pm in (("raw", raw), ("cal", cal)):
        for when in ("open", "close"):
            col = f"home_line_{when}" if when == "open" else "close_home_line"
            c = [cover(p, L) if pd.notna(L) else None for p, L in zip(pm, d[col])]
            d[f"ours_{tag}_hcov_{when}"] = [x["win"] if x else np.nan for x in c]
            d[f"ours_{tag}_hpush_{when}"] = [x["push"] if x else np.nan for x in c]
    d["mkt_pwin"] = [devig([h, a])[0] if pd.notna(h) and pd.notna(a) else np.nan
                     for h, a in zip(d.home_moneyline, d.away_moneyline)]
    return d


def margin_error(d):
    y = d.home_margin
    out = {}
    for name, mu in [("market_close", -d.close_home_line), ("market_open", -d.home_line_open),
                     ("ours_raw", d.margin_mean), ("ours_cal", d.ours_cal_mu),
                     ("nfelo_retro", -d.nfelo_home_line_close)]:
        m = mu.notna()
        out[name] = {"n": int(m.sum()), "mae": round(float((y[m] - mu[m]).abs().mean()), 3),
                     "rmse": round(float(np.sqrt(((y[m] - mu[m]) ** 2).mean())), 3)}
    sub = d[d.nfelo_pit_line.notna()]
    out["subset_2024_2026_pit"] = {k: round(float((sub.home_margin - v).abs().mean()), 3) for k, v in
                                   [("market_close", -sub.close_home_line), ("ours_cal", sub.ours_cal_mu),
                                    ("ours_raw", sub.margin_mean), ("nfelo_pit", -sub.nfelo_pit_line)]}
    out["subset_2024_2026_pit"]["n"] = len(sub)
    return out


def prob_scores(d, col, label):
    x = d.dropna(subset=[col, "mkt_pwin"])
    x = x[x.home_margin != 0]
    y = (x.home_margin > 0).astype(float).values
    p, m = x[col].clip(1e-6, 1 - 1e-6).values, x.mkt_pwin.values
    lp = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    lm = -(y * np.log(m) + (1 - y) * np.log(1 - m))
    diff = lp - lm
    se = diff.std(ddof=1) / math.sqrt(len(diff))
    return {"label": label, "n": len(x), "log_loss_model": round(lp.mean(), 4), "log_loss_market": round(lm.mean(), 4),
            "diff": round(diff.mean(), 4), "diff_ci95": [round(diff.mean() - 1.96 * se, 4), round(diff.mean() + 1.96 * se, 4)],
            "brier_model": round(float(np.mean((p - y) ** 2)), 4), "brier_market": round(float(np.mean((m - y) ** 2)), 4)}


def info_beyond_close(d, col):
    """Does (model margin - closing line) predict (actual margin - closing line)? Slope > 0 = information the close lacks."""
    x = d.dropna(subset=[col])
    gap = x[col] - (-x.close_home_line)
    res = x.home_margin - (-x.close_home_line)
    b, a = np.polyfit(gap, res, 1)
    r = res - (a + b * gap)
    se = math.sqrt((r ** 2).sum() / (len(x) - 2) / ((gap - gap.mean()) ** 2).sum())
    return {"n": len(x), "slope": round(b, 4), "slope_ci95": [round(b - 1.96 * se, 4), round(b + 1.96 * se, 4)],
            "corr": round(float(np.corrcoef(gap, res)[0, 1]), 4)}


def ev_bets(d, tag, when, min_ev, use_prices):
    """Bet the side whose model EV at -110 (or the posted price) is >= min_ev."""
    col = f"home_line_{when}" if when == "open" else "close_home_line"
    x = d.dropna(subset=[col, f"ours_{tag}_hcov_{when}"]).copy()
    pw, pp = x[f"ours_{tag}_hcov_{when}"], x[f"ours_{tag}_hpush_{when}"]
    pl = 1 - pw - pp
    if use_prices:
        hp = x[f"home_line_{when}_price"].fillna(-110.0)
        ap = x[f"away_line_{when}_price"].fillna(-110.0)
    else:
        hp = ap = pd.Series(-110.0, index=x.index)
    pay = lambda am: np.where(am > 0, am / 100, 100 / np.abs(am))
    ev_h, ev_a = pw * pay(hp) - pl, pl * pay(ap) - pw
    home = ev_h >= ev_a
    best = np.where(home, ev_h, ev_a)
    x = x[best >= min_ev]
    home = home[best >= min_ev]
    x["side"] = np.where(home, "home", "away")
    x["bet_line"] = np.where(home, x[col], -x[col])
    x["side_margin"] = np.where(home, x.home_margin, -x.home_margin)
    x["outcome"] = settle(x.bet_line, x.side_margin)
    am = np.where(home, hp.loc[x.index], ap.loc[x.index])
    x["ret"] = np.where(x.outcome > 0, pay(am), np.where(x.outcome < 0, -1.0, 0.0))
    return x


def gap_bets(d, model_home_line, mkt_col, gap, price_cols=None):
    x = d.dropna(subset=[model_home_line, mkt_col]).copy()
    g = x[mkt_col] - x[model_home_line]
    x = x[g.abs() >= max(gap, 1e-9)]
    g = g.loc[x.index]
    home = g > 0
    x["side"] = np.where(home, "home", "away")
    x["bet_line"] = np.where(home, x[mkt_col], -x[mkt_col])
    x["side_margin"] = np.where(home, x.home_margin, -x.home_margin)
    x["outcome"] = settle(x.bet_line, x.side_margin)
    if price_cols:
        am = np.where(home, x[price_cols[0]], x[price_cols[1]]).astype(float)
        am = np.where(np.isnan(am), -110.0, am)
    else:
        am = np.full(len(x), -110.0)
    pay = np.where(am > 0, am / 100, 100 / np.abs(am))
    x["ret"] = np.where(x.outcome > 0, pay, np.where(x.outcome < 0, -1.0, 0.0))
    return x


def main():
    d, fits = calibrate(load())
    d = add_model_probs(d)
    d["ours_cal_line"] = -d.ours_cal_mu
    d["ours_raw_line"] = -d.margin_mean
    out = {"window": f"{START} to {d.gameday.max()}", "games": len(d), "calibration_fits": fits,
           "margin_error": margin_error(d)}
    out["prob"] = {
        "ours_raw": prob_scores(d, "ours_raw_pwin", "ours raw, Dec 2021-now"),
        "ours_cal": prob_scores(d, "ours_cal_pwin", "ours calibrated, Dec 2021-now"),
        "nfelo_retro": prob_scores(d, "nfelo_home_probability_close", "nfelo re-run, Dec 2021-now"),
        "ours_cal_2024_26": prob_scores(d[d.nfelo_pit_prob.notna()], "ours_cal_pwin", "ours calibrated, 2024-26 pit subset"),
        "nfelo_pit_2024_26": prob_scores(d[d.nfelo_pit_prob.notna()], "nfelo_pit_prob", "nfelo pre-kickoff, 2024-26"),
    }
    out["info_beyond_close"] = {"ours_raw": info_beyond_close(d, "margin_mean"),
                                "ours_cal": info_beyond_close(d, "ours_cal_mu"),
                                "nfelo_retro": info_beyond_close(d.assign(x=-d.nfelo_home_line_close), "x"),
                                "nfelo_pit": info_beyond_close(d.assign(x=-d.nfelo_pit_line), "x")}
    bets = {}
    for tag in ("raw", "cal"):
        for when in ("open", "close"):
            for ev in (0.0, 0.02, 0.05):
                x = ev_bets(d, tag, when, ev, use_prices=True)
                if when == "open":
                    x = add_clv(x, GAMES_BY_SEASON)
                bets[f"ours_{tag}_{when}_ev{int(ev * 100)}"] = summarize(x, f"ours {tag}, {when} line + posted price, EV>={ev:.0%}")
    for name, line in (("ours_cal", "ours_cal_line"), ("nfelo_retro_open", "nfelo_home_line_open"),
                       ("nfelo_retro_close", "nfelo_home_line_close")):
        for when, col, pc in (("open", "home_line_open", ("home_line_open_price", "away_line_open_price")),
                              ("close", "close_home_line", ("home_line_close_price", "away_line_close_price"))):
            if name.startswith("nfelo") and not name.endswith(when):
                continue
            for gap in (1, 2, 3):
                x = gap_bets(d, line, col, gap, pc)
                if when == "open":
                    x = add_clv(x, GAMES_BY_SEASON)
                bets[f"{name}_{when}_gap{gap}"] = summarize(x, f"{name} vs {when}, gap>={gap}")
    sub = d[d.nfelo_pit_line.notna()]
    for name, line in (("ours_cal", "ours_cal_line"), ("nfelo_pit", "nfelo_pit_line")):
        for gap in (1, 2):
            x = gap_bets(sub, line, "close_home_line", gap, ("home_line_close_price", "away_line_close_price"))
            bets[f"{name}_2024_26_close_gap{gap}"] = summarize(x, f"{name} vs close 2024-26, gap>={gap}")
    out["ats"] = bets
    (HERE / "results.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
