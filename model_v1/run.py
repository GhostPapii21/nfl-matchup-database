"""Walk-forward backtest of model v1: python -m model_v1.run

Folds = NFL weeks. For each week, the side and total models are refit on every game that kicked off before that
week's first kickoff (from 2015 week 4, when ratings have data), the key-number pmf multipliers come from the same
training games, and features come from data/model_v1/features/game_features.csv (week-level cutoff).
Splits: 2017-2020 = validation (the EV threshold is chosen here and only here), 2021-2025 = hold-out,
2026 = live season scored against the de-vigged Pinnacle close where we saved one.
Market baseline 2015-2025 = nflverse closing consensus line and prices (not a sharp book; stated in every report).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from betmath import devig
from betmath.keynumbers import SIDE_SD, _ratio_pmf, side_probs
from model_v1.model import (SIDE_F, TOTAL_F, Linear, candidate_bets, grade, market_probs, pmf_multipliers, probs)
from wf_backtest import metrics as M
from wf_backtest.harness import evaluate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "model_v1/out"
THRESHOLDS = [0.01, 0.02, 0.03, 0.04, 0.05, 0.075]
VALID, HOLDOUT, LIVE = range(2017, 2021), range(2021, 2026), [2026]
VERSION = "v1.0"


def load() -> pd.DataFrame:
    f = pd.read_csv(ROOT / "data/model_v1/features/game_features.csv")
    for c in ("kickoff_utc", "feature_asof_utc", "cutoff_utc"):
        f[c] = pd.to_datetime(f[c], utc=True)
    f["wk"] = f.season * 100 + f.week
    return f[(f.season > 2015) | (f.week >= 4)].sort_values("kickoff_utc").reset_index(drop=True)


def walk_forward(f: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    out, coefs, mult, mult_season = [], {}, None, None
    models = {}
    for wk, test in f[f.season >= 2017].groupby("wk", sort=True):
        cut = test.cutoff_utc.min()
        train = f[(f.kickoff_utc < cut) & f.result.notna()]
        season = int(test.season.iloc[0])
        if mult_season != season:
            mult, mult_season = pmf_multipliers(train), season
        side = Linear("spread_line", SIDE_F, "result").fit(train)
        tot = Linear("total_line", TOTAL_F, "total").fit(train)
        side_i = Linear(None, SIDE_F + ["home_flag"], "result").fit(train.assign(home_flag=1.0))
        t = test.dropna(subset=["spread_line", "total_line"]).copy()
        if not len(t):
            continue
        t["mu_margin"], t["mu_total"] = side.predict(t), tot.predict(t)
        t["mu_margin_independent"] = side_i.predict(t.assign(home_flag=1.0))
        P = [probs(a, b, r, mult) for a, b, r in zip(t.mu_margin, t.mu_total, t.itertuples())]
        Q = [market_probs(r) for r in t.itertuples()]
        t = pd.concat([t.reset_index(drop=True), pd.DataFrame(P), pd.DataFrame(Q)], axis=1)
        t["train_max_kickoff_utc"], t["train_rows"] = train.kickoff_utc.max(), len(train)
        out.append(t)
        models[int(wk)] = side
        coefs[int(wk)] = {"side": side.coefs(), "total": tot.coefs(), "side_resid_sd": side.resid_sd, "n": side.n}
    return pd.concat(out, ignore_index=True), coefs, models


def prob_rows(p: pd.DataFrame, market: str) -> pd.DataFrame:
    """One row per game for probability scoring (decisive outcomes only)."""
    if market == "moneyline":
        d = p[p.result != 0].assign(y=lambda x: (x.result > 0).astype(float), p_model=lambda x: x.p_home_win,
                                     p_market=lambda x: x.mkt_home_win)
    elif market == "spread":
        v = p.result - p.spread_line
        d = p[v != 0].assign(y=(v[v != 0] > 0).astype(float),
                             p_model=lambda x: x.p_home_cover / (1 - x.p_side_push), p_market=lambda x: x.mkt_home_cover_dec)
    else:
        v = p.total - p.total_line
        d = p[v != 0].assign(y=(v[v != 0] > 0).astype(float),
                             p_model=lambda x: x.p_over / (1 - x.p_total_push), p_market=lambda x: x.mkt_over_dec)
    d = d.dropna(subset=["result"]).assign(bet_utc=lambda x: x.kickoff_utc - pd.Timedelta(minutes=5))
    return d[["game_id", "season", "kickoff_utc", "bet_utc", "feature_asof_utc", "train_max_kickoff_utc", "y", "p_model", "p_market"]]


def bets(p: pd.DataFrame, thr: float) -> pd.DataFrame:
    rows = []
    for r in p.itertuples():
        rs = pd.Series(r._asdict())
        for c in candidate_bets(rs):
            if c["ev"] >= thr:
                rows.append({"game_id": r.game_id, "season": r.season, "week": r.week, "kickoff_utc": r.kickoff_utc,
                             "bet_utc": r.kickoff_utc - pd.Timedelta(minutes=5), "feature_asof_utc": r.feature_asof_utc,
                             "train_max_kickoff_utc": r.train_max_kickoff_utc, **c, "p_model": c["p_win"],
                             "result": grade(c["market"], c["side"], c["line"], r)})
    return pd.DataFrame(rows)


def choose_threshold(p: pd.DataFrame) -> tuple[float, list]:
    table = []
    for thr in THRESHOLDS:
        b = bets(p, thr).dropna(subset=["result"])
        if not len(b):
            continue
        prof = [M.profit_per_unit(x, a) for x, a in zip(b.result, b.american)]
        ci = M.roi_ci(prof, b.game_id.to_numpy())
        table.append({"ev_threshold": thr, "bets": len(b), "roi": ci["roi"], "lo": ci["lo"], "hi": ci["hi"]})
    ok = [t for t in table if t["bets"] >= 100 and t["roi"] > 0]   # a threshold must at least make money in validation
    best = max(ok, key=lambda t: t["roi"]) if ok else None
    return (best["ev_threshold"] if best else None), table


def pinnacle_2026(p: pd.DataFrame) -> pd.DataFrame:
    """Score 2026 against the de-vigged Pinnacle close at Pinnacle's own line."""
    c = pd.read_csv(ROOT / "data/odds_history/features/game_lines_open_close.csv")
    c = c[(c.book == "pinnacle") & c.close_final.astype(bool)]
    rows = []
    mult = pmf_multipliers(p[p.season < 2026])
    for r in p[p.season == 2026].dropna(subset=["result"]).itertuples():
        for x in c[c.game_id == r.game_id].itertuples():
            if x.market == "moneyline":
                if r.result == 0:
                    continue
                rows.append({"game_id": r.game_id, "market": "moneyline", "y": float(r.result > 0), "p_model": r.p_home_win,
                             "p_market": x.close_novig_a})
            elif x.market == "spread":
                pm = _ratio_pmf(r.mu_margin, mult[0], SIDE_SD, -70, 70)["pmf"]
                s = side_probs(pm, x.close_line_a)
                v = r.result + x.close_line_a
                if v == 0 or s["win"] + s["lose"] == 0:
                    continue
                rows.append({"game_id": r.game_id, "market": "spread", "y": float(v > 0),
                             "p_model": s["win"] / (s["win"] + s["lose"]), "p_market": x.close_novig_a})
    return pd.DataFrame(rows)


def open_line_test(p: pd.DataFrame, models: dict, thr: float = 0.02) -> tuple[dict, pd.DataFrame]:
    """2026 CLV test: apply the model at Pinnacle's OPENING spread (the anchor is the open line, not the close), bet the
    side with EV >= thr at the open price, and grade CLV against the de-vigged Pinnacle close. Also: does the model's
    disagreement with the open predict which way the line moves?"""
    from betmath import clv
    c = pd.read_csv(ROOT / "data/odds_history/features/game_lines_open_close.csv")
    c = c[(c.book == "pinnacle") & (c.market == "spread") & c.close_final.astype(bool) & (c.n_snapshots >= 2)]
    mult = pmf_multipliers(p[p.season < 2026])
    rows = []
    for r in p[p.season == 2026].itertuples():
        x = c[c.game_id == r.game_id]
        if not len(x):
            continue
        x = x.iloc[0]
        if pd.isna(x.open_line_a) or x.open_utc >= x.close_utc:
            continue
        d = p[p.game_id == r.game_id].copy()
        d["spread_line"] = -x.open_line_a
        mu = float(models[int(r.wk)].predict(d)[0])
        pm = _ratio_pmf(mu, mult[0], SIDE_SD, -70, 70)["pmf"]
        o = side_probs(pm, x.open_line_a)
        # close fair prob at the OPEN line: market pmf centred on the close, calibrated to the close no-vig price
        from betmath.keynumbers import calibrate_to_market
        try:
            cpm = calibrate_to_market(_ratio_pmf(-x.close_line_a, mult[0], SIDE_SD, -70, 70)["pmf"], x.close_line_a,
                                      x.close_novig_a)["pmf"]
        except ValueError:
            continue
        cs = side_probs(cpm, x.open_line_a)
        for side, line, price, pw, push, pcw in (
                ("home", x.open_line_a, x.open_price_a, o["win"], o["push"], cs["win"]),
                ("away", -x.open_line_a, x.open_price_b, o["lose"], o["push"], cs["lose"])):
            from betmath import ev_with_push
            ev = ev_with_push(pw, push, price)
            k = clv(price, pcw, cs["push"])
            rows.append({"game_id": r.game_id, "side": side, "open_line": line, "open_price": price,
                         "mu_model": mu, "open_mu": -x.open_line_a, "close_mu": -x.close_line_a,
                         "ev": ev, "clv_prob_points": k["prob_points"], "clv_pct": k["pct"], "beat_close": k["beat_close"],
                         "open_utc": x.open_utc, "close_utc": x.close_utc})
    d = pd.DataFrame(rows)
    if not len(d):
        return {"n_games": 0}, d
    g = d[d.side == "home"]
    lean, move = g.mu_model - g.open_mu, g.close_mu - g.open_mu
    b = d[d.ev >= thr]
    return {"n_games": int(len(g)), "corr_model_lean_vs_line_move": round(float(np.corrcoef(lean, move)[0, 1]), 3)
            if len(g) > 2 else None, "mean_abs_move_pts": round(float(move.abs().mean()), 2),
            "share_moves_toward_model": round(float(((np.sign(lean) == np.sign(move)) & (move != 0)).sum() / max((move != 0).sum(), 1)), 3),
            "games_line_moved": int((move != 0).sum()),
            "bets_ev_ge_thr": int(len(b)), "bet_clv_prob_points": round(float(b.clv_prob_points.mean()), 4) if len(b) else None,
            "bet_beat_close": round(float(b.beat_close.mean()), 3) if len(b) else None}, d


def summarize(name: str, rows: pd.DataFrame) -> dict:
    m = rows.dropna(subset=["p_market", "p_model", "y"])
    rep = evaluate(name, m, None, None)
    p = rep["probability"]
    return {"n": p["n_with_market"], "ll_model": round(p["log_loss_model_same_rows"], 4), "ll_market": round(p["log_loss_market"], 4),
            "ll_diff": round(p["log_loss_diff_model_minus_market"], 4), "ll_diff_ci": [round(v, 4) for v in p["log_loss_diff_ci"]],
            "brier_model": round(p["brier_model_same_rows"], 4), "brier_market": round(p["brier_market"], 4)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f = load()
    p, coefs, models = walk_forward(f)
    p.to_csv(OUT / "predictions.csv.gz", index=False)
    res = {"version": VERSION, "side_features": SIDE_F, "total_features": TOTAL_F, "probability": {}}
    for split, seasons in (("validation_2017_2020", VALID), ("holdout_2021_2025", HOLDOUT), ("live_2026_nflverse_line", LIVE)):
        s = p[p.season.isin(list(seasons))]
        for mk in ("spread", "total", "moneyline"):
            res["probability"][f"{split}:{mk}"] = summarize(f"{split} {mk}", prob_rows(s, mk))
    pin = pinnacle_2026(p)
    for mk, g in pin.groupby("market"):
        res["probability"][f"live_2026_pinnacle_close:{mk}"] = summarize(f"2026 vs pinnacle {mk}", g)
    thr, table = choose_threshold(p[p.season.isin(list(VALID))])
    res["threshold_search_validation"] = table
    res["ev_threshold"] = thr
    ind = p[p.season.isin(list(HOLDOUT))].dropna(subset=["result"])
    res["independent_vs_market_mae"] = {"independent_model": round(float((ind.result - ind.mu_margin_independent).abs().mean()), 3),
                                        "market_line": round(float((ind.result - ind.spread_line).abs().mean()), 3),
                                        "anchored_model": round(float((ind.result - ind.mu_margin).abs().mean()), 3)}
    res["last_fold_coefficients"] = coefs[max(coefs)]
    res["open_line_clv_2026"], od = open_line_test(p, models)
    od.to_csv(OUT / "open_line_clv_2026.csv", index=False)
    for split, seasons in (("holdout_2021_2025", HOLDOUT), ("live_2026", LIVE)):
        s = p[p.season.isin(list(seasons))]
        b = bets(s, thr if thr is not None else 0.02)
        notes = [f"Model {VERSION}: market-anchored ridge on {', '.join(SIDE_F)} (side) and {', '.join(TOTAL_F)} (total).",
                 f"EV threshold {thr:.1%} chosen on 2017-2020 validation only." if thr else "No threshold passed validation; 2% shown.",
                 "Bets are at the nflverse closing consensus price, so CLV is zero by construction; ROI is the test here.",
                 "Market for probability scores = nflverse de-vigged closing consensus (not Pinnacle)."]
        rep = evaluate(f"Model v1 {split}", prob_rows(s, "spread").dropna(subset=["p_market"]), b, OUT, notes=notes)
        res[f"bets_{split}"] = {k: rep["bets"].get(k) for k in ("bets", "graded", "roi", "roi_ci", "end_bankroll", "max_drawdown", "sample_note")}
        if len(b):
            g = b.dropna(subset=["result"]).assign(profit=lambda x: [M.profit_per_unit(r, a) for r, a in zip(x.result, x.american)])
            res[f"bets_{split}"]["by_market"] = {m: {"n": len(x), "roi": round(float(x.profit.mean()), 4)} for m, x in g.groupby("market")}
            b.to_csv(OUT / f"bets_{split}.csv", index=False)
    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "last_fold_coefficients"}, indent=1, default=str))
    print(json.dumps(res["last_fold_coefficients"], indent=1))


if __name__ == "__main__":
    main()
