"""Dev-only calibrator selection, then one held-out evaluation on 2026 Weeks 10-15 at approved books.

    python -m calibration.v732_walkforward select     # dev only: walk-forward family choice -> SELECTION.json, calibrators.json
    python -m calibration.v732_walkforward evaluate   # held-out weeks -> RESULTS.json
    python -m calibration.v732_walkforward check      # refit and re-score; fails if either file differs

Research only. Reads committed inputs, writes only under calibration/outputs/v732, and never touches a readiness flag.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from . import v732_calibrators as C
from . import v732_edge as X

OUT = Path(__file__).resolve().parent / "outputs" / "v732"
DEV25 = Path(os.environ.get("V732_DEV25", "/workspace/data_vault/V732_CALIBRATION_INPUTS/props_2025_dev.csv.gz"))
PREREG_SHA = "c8ede63c68df4aeff1c478b2b594935fcd02360237c54805e261ae56d53abdaa"
PROPS = ("rec_yds", "receptions", "rush_yds")
GAMES = ("spread", "h1_winner")
ALT = "alt_rush_yds"
FAMILIES = C.ProbabilityCalibrator.FAMILIES + ("spread",)
Q = [f"q{k:02d}" for k in range(100)]
SCOPES = {"props": PROPS, "rec_yds": ("rec_yds",), "receptions": ("receptions",), "rush_yds": ("rush_yds",),
          ALT: (ALT,), "spread": ("spread",), "h1_winner": ("h1_winner",)}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_prereg() -> None:
    if sha(OUT / "PREREGISTRATION.md") != PREREG_SHA:
        raise RuntimeError("PREREGISTRATION.md changed after it was fixed")


def held_out(d):
    return (d.season == 2026) & (d.week >= 10)


def have_dev25() -> bool:
    return DEV25.exists()


def load_inputs(root: Path = OUT / "inputs"):
    """Committed inputs, plus the purchased 2025 FanDuel closers when this machine holds them (never committed)."""
    p, a, g = (pd.read_csv(root / f"{n}.csv.gz") for n in ("props", "alt_rush", "games"))
    dist = pd.read_csv(root / "dist.csv.gz")
    if have_dev25():
        p = pd.concat([pd.read_csv(DEV25), p], ignore_index=True)
    d = pd.concat([p, a, g], ignore_index=True)
    # The replay carries no quarterback-scramble input, so MC and Bias have no QB rushing forecast (AMENDMENTS.md #1).
    d = d[~((d.role == "QB") & d.mk.isin(("rush_yds", ALT)))].copy()
    d["ens"] = d[["mc", "gr", "bias"]].mean(axis=1)
    d = d[d.y.notna()].reset_index(drop=True)          # exact pushes are refunds
    d["w"] = 1 / d.groupby(X.KEY).gid.transform("size")   # one vote per player-market, however many books quote it
    key = dist.set_index(X.KEY).index
    if key.has_duplicates:
        raise ValueError("duplicate forecast distributions")
    want = pd.MultiIndex.from_arrays([d.gid, d.pid, d.mk.replace({ALT: "rush_yds"})])
    d["dist_row"] = key.get_indexer(want)              # -1 for game markets
    if (d.dist_row[~d.mk.isin(GAMES)] < 0).any():
        raise ValueError("a priced player has no forecast distribution")
    return d, dist


def fit_market(d, dist, mk, families=FAMILIES) -> dict:
    """d and dist must already hold only the rows allowed for this fit."""
    t, out = d[d.mk == mk], {}
    for f in families:
        if f != "spread":
            out[f] = C.ProbabilityCalibrator(f).fit(t.ens, t.y, t.season, t.week, t.w)
        elif mk not in GAMES:
            b = "rush_yds" if mk == ALT else mk
            s = dist[(dist.mk == b) & dist.relevant]
            out[f] = C.SpreadCalibrator(b).fit(s[Q].values, s.med, s.actual, s.season, s.week)
    return out


def predict(cal, t, dist):
    if isinstance(cal, C.SpreadCalibrator):
        r = dist.iloc[t.dist_row.values]
        return cal.p_over(r[Q].values, r.med.values, t.line.values)
    return cal.predict(t.ens)


def select() -> dict:
    check_prereg()
    if not have_dev25():
        raise SystemExit(f"fitting needs the 2025 FanDuel closers at {DEV25} (or set V732_DEV25); see v732_build/README.md")
    d, dist = load_inputs()
    d, dist = d[~held_out(d)], dist[~held_out(dist)].reset_index(drop=True)
    d, dist = load_dev_index(d, dist)
    parts = []
    for w in range(3, 10):
        early = lambda t: (t.season < 2026) | (t.week < w)     # noqa: E731
        test = d[(d.season == 2026) & (d.week == w) & d.mk.isin(PROPS)]
        for mk, t in test.groupby("mk"):
            fits = fit_market(d[early(d)], dist[early(dist)], mk)
            parts.append(t.assign(**{f"p_{f}": predict(c, t, dist) for f, c in fits.items()}))
    v = pd.concat(parts)
    table = {f: {"log_loss": float(np.average(X.log_loss(v[f"p_{f}"], v.y), weights=v.w)),
                 "brier": float(np.average(X.brier(v[f"p_{f}"], v.y), weights=v.w))} for f in FAMILIES}
    primary = min(FAMILIES, key=lambda f: table[f]["log_loss"])
    game_primary = min((f for f in FAMILIES if f != "spread"), key=lambda f: table[f]["log_loss"])
    fits = {f"{mk}|{f}": c for mk in (*PROPS, ALT, *GAMES) for f, c in fit_market(d, dist, mk).items()}
    C.save(OUT / "calibrators.json", fits, inputs_sha256={p.name: sha(p) for p in (*sorted((OUT / "inputs").glob("*.gz")), DEV25)})
    cv = d[d.mk.isin((*PROPS, ALT))].drop_duplicates(X.KEY).groupby("mk").share_cv.median().round(6).to_dict()
    res = {"dev_walk_forward": table, "player_markets": int(v.drop_duplicates(X.KEY).shape[0]), "games": int(v.gid.nunique()),
           "primary": primary, "game_market_primary": game_primary, "share_cv_max": cv,
           "calibrators_sha256": sha(OUT / "calibrators.json"), "prereg_sha256": PREREG_SHA}
    (OUT / "SELECTION.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    return res


def load_dev_index(d, dist):
    """Re-point dist_row after held-out rows are removed, so dev code cannot reach a held-out distribution."""
    key = dist.set_index(X.KEY).index
    d = d.copy()
    d["dist_row"] = key.get_indexer(pd.MultiIndex.from_arrays([d.gid, d.pid, d.mk.replace({ALT: "rush_yds"})]))
    return d, dist


def _score(t, col, ref=None):
    r = {}
    for name, fn in (("brier", X.brier), ("log_loss", X.log_loss)):
        v = fn(t[col], t.y)
        r[name] = float(np.average(v, weights=t.w))
        if ref:
            b = X.game_bootstrap(v - fn(t[ref], t.y), t.gid, t.w)
            r[f"{name}_minus_{ref}"] = {k: b[k] for k in ("mean", "ci90", "ci95")}
    return r


def distribution_table(dist, fits) -> dict:
    out = {}
    for mk in PROPS:
        t = dist[held_out(dist) & (dist.mk == mk) & dist.relevant]
        c, a = fits[f"{mk}|spread"], t.actual.values
        q0, q1 = t[Q].values, c.quantiles(t[Q].values, t.med)
        v = {"mae": (np.abs(t.med.values - a), np.abs(c.median(t.med) - a)),
             "crps": (C.crps_quantiles(q0, a), C.crps_quantiles(q1, a)),
             "winkler80": tuple(X.winkler80(q[:, 10], q[:, 89], a) for q in (q0, q1)),
             "coverage80": tuple(((q[:, 10] <= a) & (a <= q[:, 89])).astype(float) for q in (q0, q1))}
        out[mk] = {"n": len(t), "games": int(t.gid.nunique()), "params": c.params, "bias_before": float((t.med - a).mean()),
                   "bias_after": float((c.median(t.med) - a).mean())}
        for k, (b, f) in v.items():
            ci = X.game_bootstrap(f - b, t.gid)
            out[mk][k] = {"before": float(b.mean()), "after": float(f.mean()), "ci90": ci["ci90"], "ci95": ci["ci95"]}
    return out


def blend_diagnostic(d) -> dict:
    """Does the model hold information the no-vig price does not? Dev fit, held-out score. Diagnostic only."""
    from scipy.optimize import minimize
    out = {}
    for mk in (*PROPS, "props"):
        t = d[d.mk.isin(PROPS if mk == "props" else (mk,))]
        dev, te = t[~held_out(t)], t[held_out(t)]
        f = lambda z: (C.logit(z.fair), C.logit(z.ens) - C.logit(z.fair))       # noqa: E731
        zb, zd = f(dev)
        r = minimize(lambda k: C._nll(k[0] + k[1] * zb + k[2] * zd, dev.y.values, dev.w.values), [0., 1., 0.], method="BFGS")
        tb, td = f(te)
        u = te.assign(blend=C.expit(r.x[0] + r.x[1] * tb + r.x[2] * td))
        o = minimize(lambda k: C._nll(k[0] + k[1] * tb + k[2] * td, te.y.values, te.w.values), [0., 1., 0.], method="BFGS")
        out[mk] = {"dev_model_weight": float(r.x[2]), "held_out_refit_model_weight": float(o.x[2]),
                   "held_out": _score(u, "blend", "fair")}
    return out


def grid(rows, prob, cv) -> dict:
    """{scope|filter: grade}. BH and Bonferroni run over every cell with enough bets."""
    res = {}
    for scope, mks in SCOPES.items():
        b = X.pick_bets(rows[rows.mk.isin(mks)], prob)
        for f in X.FILTERS:
            if (mks[0] in GAMES and f in ("STABLE", "AGREE_STABLE_FLOOR3", "AGREE_UNDER")) or (scope == ALT and f == "AGREE_UNDER"):
                continue
            res[f"{scope}|{f}"] = X.grade(X.apply_filter(b, f, cv))
    ok = [k for k, r in res.items() if r["n"] >= X.MIN_BETS and np.isfinite(r["p_one_sided"])]
    for k, a in zip(ok, X.benjamini_hochberg([res[k]["p_one_sided"] for k in ok])):
        res[k].update(bh=float(a), bonferroni=min(1.0, res[k]["p_one_sided"] * len(ok)))
    for k, r in res.items():
        r["verdict"] = X.verdict(r, primary=(k == "props|FLOOR3" and prob == "p_primary"))
    return {"cells_tested": len(ok), "cells": res}


def stress(rows, cv) -> dict:
    """Critique tests on the primary cell and the best-looking cells."""
    out = {}
    for key in ("props|ALL", "props|FLOOR3", "props|AGREE", "props|AGREE_UNDER", "rush_yds|AGREE_UNDER", "rec_yds|AGREE_UNDER",
                "receptions|AGREE_UNDER", "rush_yds|STABLE", "h1_winner|ALL", "h1_winner|FLOOR3", "spread|ALL", "spread|FLOOR3",
                f"{ALT}|FLOOR3"):
        scope, f = key.split("|")
        b = X.apply_filter(X.pick_bets(rows[rows.mk.isin(SCOPES[scope])], "p_primary"), f, cv)
        if len(b) < 10:
            out[key] = {"n": len(b)}
            continue
        d = b.win - b.be
        order = d.groupby(b.gid).sum().sort_values(ascending=False).index
        se, _ = X.cluster_test(d, b.gid)
        g = b.gid.nunique()
        out[key] = {"n": len(b), "edge": float(d.mean()), "weeks_10_12": X.grade(b[b.week <= 12]).get("edge"),
                    "weeks_13_15": X.grade(b[b.week >= 13]).get("edge"), "n_10_12": int((b.week <= 12).sum()),
                    "without_best_game": float(d[b.gid != order[0]].mean()), "without_best_two": float(d[~b.gid.isin(order[:2])].mean()),
                    "min_detectable_edge_80pct_power": float((stats.t.ppf(.95, g - 1) + stats.t.ppf(.8, g - 1)) * se),
                    "slip_1pt": float(d.mean() - .01), "slip_2pt": float(d.mean() - .02),
                    "flat_price": {str(o): float(b.win.mean() - X.implied(o)) for o in (-110, -115, -120)}
                    if scope != ALT and scope != "h1_winner" else None}
    return out


def early_entry(rows, fits, primary, cv) -> dict:
    """Bet the first quote inside 72 hours, then compare with the last quote at the same book (closing line value)."""
    e = rows[rows.e_line.notna() & rows.mk.isin(PROPS)].copy()
    e["close_line"], e["close_fair"] = e.line, e.fair
    e["line"], e["po"], e["pu"] = e.e_line, e.e_po, e.e_pu
    e["mc"], e["gr"] = e.e_mc, e.e_gr
    e["ens"] = e[["e_mc", "e_gr", "e_bias"]].mean(axis=1)
    e["y"] = np.where(e.actual > e.line, 1., np.where(e.actual < e.line, 0., np.nan))
    e = e[e.y.notna()]
    e["p_primary"] = np.nan
    for mk, t in e.groupby("mk"):
        e.loc[t.index, "p_primary"] = fits[f"{mk}|{primary}"].predict(t.ens)
    b, out = X.pick_bets(e, "p_primary"), {}
    for f in ("ALL", "FLOOR3", "AGREE_UNDER"):
        s = X.apply_filter(b, f, cv)
        if not len(s):
            out[f] = {"n": 0}
            continue
        sign = np.where(s.side == "over", 1, -1)
        same = s.line == s.close_line
        fair_e = s.po / (s.po + s.pu)
        out[f] = X.grade(s) | {"line_moved_our_way": float((sign * (s.close_line - s.line) > 0).mean()),
                               "line_moved_against": float((sign * (s.close_line - s.line) < 0).mean()),
                               "same_line_fair_prob_change": float((sign * (s.close_fair - fair_e))[same].mean()),
                               "same_line_n": int(same.sum())}
    return out


def locked_benchmark(root: Path = OUT.parents[2]) -> dict:
    """Possession-engine snapshots locked before kickoff: Platt fitted on its 2026 Weeks 4-9 backtest, scored on the locks."""
    b = pd.read_csv(root / "calibration/outputs/backtest_after_wp12_n2000_per_game.csv")
    b = b[b.status == "OK"]
    close = pd.read_csv(sorted((root / "data/historical/nflverse").glob("games_2026_pulled_*.csv"))[-1]).set_index("game_id")
    b = b.assign(close_home_spread=-b.game_id.map(close.spread_line), close_total=b.game_id.map(close.total_line))
    C.assert_dev(np.full(len(b), 2026), b.week)
    dev = {"moneyline": (b.p_home_win, b.act_margin),
           "spread": (stats.norm.sf((-b.close_home_spread - b.sim_margin) / b.sim_margin_sd), b.act_margin + b.close_home_spread),
           "total": (stats.norm.sf((b.close_total - b.sim_total) / b.sim_total_sd), b.act_total - b.close_total)}
    ev = json.loads((root / "evaluation/EVALUATION.json").read_text())
    rows = []
    for g in ev["games"]:
        if g["status"] != "SCORED":
            continue
        s = json.loads((root / g["lock"] / "SCORE.json").read_text())
        for v in s.get("vs_market") or []:
            if v["book"] in X.BOOKS and v.get("brier_model") is not None and v.get("brier_book") is not None and v["result"] in (0, 1):
                y = float(v["result"])      # invert the recorded Brier scores: p = y -/+ sqrt(brier), the exact scored probability
                p, k = (abs(y - np.sqrt(v[c])) for c in ("brier_model", "brier_book"))
                rows.append({"gid": g["game_id"], "mk": v["market"], "p": min(max(p, 0), 1), "book": k, "y": y})
    t = pd.DataFrame(rows)
    fitted = {}
    for mk, (p, m) in dev.items():
        k = (np.asarray(m) != 0) & np.isfinite(np.asarray(p, float)) & np.isfinite(np.asarray(m, float))
        # The locks quote one side (away, or Over); fitting both sides of a team market keeps the map side-neutral.
        p, y, wk = np.asarray(p)[k], (np.asarray(m)[k] > 0).astype(float), b.week.values[k]
        if mk != "total":
            p, y, wk = np.r_[p, 1 - p], np.r_[y, 1 - y], np.r_[wk, wk]
        fitted[mk] = C.ProbabilityCalibrator("platt").fit(p, y, np.full(len(p), 2026), wk)
        t.loc[t.mk == mk, "cal"] = fitted[mk].predict(t.p[t.mk == mk])
    t["w"] = 1 / t.groupby("gid").gid.transform("size")
    out = {"recorded_all_books": {k: float(np.mean([g["metrics"][k] for g in ev["games"] if g["status"] == "SCORED"
                                                    and g["metrics"].get("brier_book_mean_lines") is not None]))
                                  for k in ("brier_model_mean_lines", "brier_book_mean_lines")},
           "dev_games": len(b), "params": {k: c.params for k, c in fitted.items()}, "approved_books": {}}
    for mk in ("all", "moneyline", "spread", "total"):
        u = t if mk == "all" else t[t.mk == mk].assign(w=lambda z: 1 / z.groupby("gid").gid.transform("size"))
        out["approved_books"][mk] = {"games": int(u.gid.nunique()), **{c: _score(u, c, "book") for c in ("p", "cal")},
                                     "book": _score(u, "book"), "cal_vs_p": _score(u, "cal", "p")["brier_minus_p"]}
    return out


def evaluate() -> dict:
    check_prereg()
    sel = json.loads((OUT / "SELECTION.json").read_text())
    if sha(OUT / "calibrators.json") != sel["calibrators_sha256"]:
        raise RuntimeError("calibrators.json is not the selected artifact")
    fits = C.load(OUT / "calibrators.json", C.ENGINE)
    d, dist = load_inputs()
    d["fair"] = d.po / (d.po + d.pu)
    te = d[held_out(d)].copy()
    for f in FAMILIES:
        te[f"p_{f}"] = np.nan
        for mk, t in te.groupby("mk"):
            if f"{mk}|{f}" in fits:
                te.loc[t.index, f"p_{f}"] = predict(fits[f"{mk}|{f}"], t, dist)
    te["p_primary"] = np.where(te.mk.isin(GAMES), te[f"p_{sel['game_market_primary']}"], te[f"p_{sel['primary']}"])
    prob = {}
    for scope, mks in SCOPES.items():
        t = te[te.mk.isin(mks)]
        cols = [c for c in ("fair", "mc", "gr", *(f"p_{f}" for f in FAMILIES)) if t[c].notna().all()]
        t = t.assign(coin=.5)
        prob[scope] = {"player_markets": int(t.drop_duplicates(X.KEY).shape[0]), "games": int(t.gid.nunique()),
                       "weeks": sorted(map(int, t.week.unique())), "book_lines": len(t), "over_rate": float(np.average(t.y, weights=t.w)),
                       "scores": {c: {**_score(t, c, "p_raw"), **({} if "fair" not in cols else
                                      {k: v for k, v in _score(t, c, "fair").items() if "minus" in k})} for c in (*cols, "coin")}}
        if "fair" in cols:
            prob[scope]["primary_vs_fair_by_window"] = {n: _score(s, "p_primary", "fair")["brier_minus_fair"]["mean"]
                                                        for n, s in (("10-12", t[t.week <= 12]), ("13-15", t[t.week >= 13])) if len(s)}
    rows = te[(te.mk != ALT) | te.po.between(.2, .8)]
    res = {"schema": "v732-results/1", "engine": C.ENGINE, "research_only": True, "projection_ready": False,
           "prereg_sha256": PREREG_SHA, "selection": sel, "probability": prob, "distribution": distribution_table(dist, fits),
           "blend_diagnostic": blend_diagnostic(d) if have_dev25() else None, "locked_benchmark": locked_benchmark(), "filters_primary": grid(rows, "p_primary", sel["share_cv_max"]),
           "filters_raw": grid(rows, "p_raw", sel["share_cv_max"]),
           "primary_test_by_family": {f: X.grade(X.apply_filter(X.pick_bets(rows[rows.mk.isin(PROPS)], f"p_{f}"), "FLOOR3",
                                                             sel["share_cv_max"])) for f in FAMILIES},
           "stress": stress(rows, sel["share_cv_max"]),
           "early_entry": early_entry(te, fits, sel["primary"] if sel["primary"] != "spread" else sel["game_market_primary"], sel["share_cv_max"])}
    (OUT / "RESULTS.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    return res


def check() -> None:
    before = {n: json.loads((OUT / n).read_text()) for n in ("SELECTION.json", "calibrators.json", "RESULTS.json")}
    full = have_dev25()
    if full:
        select()
    evaluate()
    for n, b in before.items():
        a = json.loads((OUT / n).read_text())
        if n == "RESULTS.json" and not full:           # the one section that needs the uncommitted 2025 rows
            (OUT / n).write_text(json.dumps(b, indent=1, sort_keys=True) + "\n")
            a, b = ({k: v for k, v in x.items() if k != "blend_diagnostic"} for x in (a, b))
        if not _close(a, b):
            raise SystemExit(f"{n} does not reproduce")
    print("reproduced" if full else "held-out results reproduced; refit and blend diagnostic skipped (no 2025 FanDuel closers here)")


def _close(a, b) -> bool:
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(map(_close, a, b))
    if isinstance(a, float) and isinstance(b, (int, float)):
        return bool(np.isclose(a, b, rtol=1e-6, atol=1e-6, equal_nan=True))
    return a == b


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("select", "evaluate", "check"))
    {"select": lambda: print(json.dumps(select(), indent=1)), "evaluate": evaluate, "check": check}[ap.parse_args().step]()
