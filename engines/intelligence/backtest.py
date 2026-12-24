"""Walk-forward test of the analyst forecast and of each intelligence stage it uses.

    python -m engines.intelligence.backtest run      # forecasts and scores -> validation.json, BACKTEST.md

Every forecast is fitted on earlier weeks only. Settings were chosen on 2025; 2026 weeks 4 to 15 are held out.
A stage earns VALIDATED only if removing it makes the error (CRPS) worse in both seasons, and the 2026 interval, which
resamples whole games, excludes zero. Only VALIDATED stages may change a live number.

Known simplifications: the spread and total are closing numbers, the starting quarterback and who played are taken as
known (they are, about 90 minutes before kickoff). The comparison forecast (sim_v7.3.2) had the same information.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import history as H, model as M

HERE = Path(__file__).resolve().parent
OUT = H.ROOT / "research/intelligence_pipeline"
SIM = H.ROOT / "calibration/outputs/v732/inputs/dist.csv.gz"
DEV, TEST = (2025, range(5, 19)), (2026, range(4, 16))
MK = {"rec_yds": "rec_yds", "receptions": "receptions", "rush_yds": "rush_yds", "targets": "targets", "carries": "rush_att", "pass_yds": "pass_yds", "pass_att": "pass_att", "rush_rec_yds": "rush_rec_yds"}
BARS = {"targets": (4, 6, 8), "receptions": (3, 5, 6), "rec_yds": (25, 50, 75), "carries": (8, 12, 16), "rush_yds": (25, 50, 75), "rush_rec_yds": (40, 60, 90), "pass_att": (28, 33, 38), "pass_yds": (200, 240, 280)}
Q = np.arange(1, 100) / 100
VARIANTS = {"full": M.COMPONENTS, **{f"no_{c}": tuple(x for x in M.COMPONENTS if x != c) for c in M.COMPONENTS}}
LIVE = ("opportunity",)                      # what the pipeline applies; it is scored as its own forecast, not assumed
VARIANTS |= {"live": LIVE, "none": ()}


def crps_q(q, y):
    """CRPS from 99 quantiles (twice the mean pinball loss)."""
    e = y[:, None] - q
    return 2 * np.maximum(Q * e, (Q - 1) * e).mean(1)


def actives(root=H.ROOT):
    """{(game, team): players with an offensive snap}, by GSIS id."""
    base, out = Path(root) / H.NFLVERSE, {}
    pins = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]
    ids = pd.concat([pd.read_parquet(base / "ros_2025.parquet", columns=["pfr_id", "gsis_id"]), pd.read_parquet(Path(root) / pins["roster_2026"]["path"], columns=["pfr_id", "gsis_id"])]).dropna().drop_duplicates("pfr_id")
    m = dict(zip(ids.pfr_id, ids.gsis_id))
    for f in (base / "snaps_2025.parquet", Path(root) / pins["snaps_2026"]["path"]):
        d = pd.read_parquet(f)
        d = d[(d.offense_snaps > 0) & d.position.isin(["QB", "RB", "FB", "HB", "WR", "TE"])]
        for (g, t), x in d.groupby(["game_id", "team"]):
            out[(g, t)] = [m[i] for i in x.pfr_player_id if i in m]
    return out


def _week(job):
    season, week, variants, n = job
    return forecasts(H.load(), ((season, [week]),), variants, n)


def parallel(blocks=(DEV, TEST), variants=VARIANTS, n=3000, jobs=None):
    """One process per week; every draw is seeded by game, so the split does not change a number."""
    from concurrent.futures import ProcessPoolExecutor
    H.load()                                     # loaded once, then shared by the forked workers
    todo = [(s, w, variants, n) for s, weeks in blocks for w in weeks]
    with ProcessPoolExecutor(jobs or max(1, min(6, (os.cpu_count() or 2)))) as ex:
        return pd.concat(ex.map(_week, todo), ignore_index=True)


def forecasts(hist, blocks=(DEV, TEST), variants=VARIANTS, n=3000, keep=None):
    act, rows = actives(), []
    for season, weeks in blocks:
        for week in weeks:
            now = hist.teams[(hist.teams.season == season) & (hist.teams.week == week)]
            truth = hist.players[(hist.players.season == season) & (hist.players.week == week)].set_index(["game_id", "player_id"])
            for v, use in variants.items():
                f = M.Forecaster(hist, season, week, use)
                for g, two in now.groupby("game_id"):
                    if len(two) != 2:
                        continue
                    h, a = two[two.home].iloc[0], two[~two.home].iloc[0]
                    who = {t: act.get((g, t)) for t in (h.team, a.team)}
                    if not all(who.values()):
                        continue
                    qbs = {}
                    for t in who:
                        x = truth.loc[g]
                        x = x[(x.team == t) & (x.pass_att > 0)]
                        qbs[t] = x.pass_att.idxmax() if len(x) else None
                    d = f.draw(g, h.team, a.team, h.spread, h.total, coaches={h.team: h.coach, a.team: a.coach}, actives=who, qbs=qbs, wet=h.wet, wind=h.wind, n=n)
                    if keep is not None and v == "full":
                        keep(season, week, g, d)
                    for t, x in d["teams"].items():
                        for pid, p in x["players"].items():
                            y = truth.loc[(g, pid)] if (g, pid) in truth.index else None
                            for m, arr in M.markets_of(p).items():
                                if m in ("pass_att", "pass_yds") and pid != qbs[t] or (m not in ("pass_att", "pass_yds", "carries", "rush_yds") and p["pos"] == "QB"):
                                    continue
                                cuts = {v: slice(None)}
                                if v == "full":      # the same forecast inside each script, for the resilience check
                                    cuts |= {"full|lead_8": x["margin"] >= 8, "full|within_7": np.abs(x["margin"]) < 8, "full|trail_8": x["margin"] <= -8}
                                for name, k in cuts.items():
                                    z = arr[k]
                                    if len(z) >= 60:
                                        rows.append((name, season, week, g, t, pid, p["name"], p["pos"], m, 0.0 if y is None else float(y[m]), float(z.mean()), *np.quantile(z, Q), *[float((z >= b).mean()) for b in BARS[m]]))
    q = [f"q{int(round(100 * x)):02d}" for x in Q]
    return pd.DataFrame(rows, columns=["variant", "season", "week", "game_id", "team", "player_id", "name", "pos", "market", "actual", "mean", *q, "b0", "b1", "b2"])


def relevant(d):
    """Players with a real role before the game, by the full model's own mean, so every variant is scored on the same rows."""
    cut = {"targets": 2.5, "receptions": 1.7, "rec_yds": 15, "carries": 4, "rush_yds": 15, "rush_rec_yds": 25, "pass_att": 15, "pass_yds": 100}
    full = d[d.variant == "full"]
    keep = full[full["mean"] >= full.market.map(cut)][["game_id", "player_id", "market"]]
    return d.merge(keep, on=["game_id", "player_id", "market"])


def score_rows(d):
    qc = [c for c in d if len(c) == 3 and c[0] == "q" and c[1:].isdigit()]
    q, y = d[qc].to_numpy(float), d.actual.to_numpy(float)
    out = d[["season", "week", "game_id", "player_id", "pos", "market"]].copy()
    if "variant" in d:
        out["variant"] = d.variant.values
    out["mae"], out["bias"], out["crps"] = np.abs(y - q[:, 49]), d["mean"].to_numpy() - y, crps_q(q, y)
    out["in80"] = (y >= q[:, 9]) & (y <= q[:, 89])
    bars = np.array([BARS[m] for m in d.market], float)
    out["brier"] = ((d[["b0", "b1", "b2"]].to_numpy(float) - (y[:, None] >= bars)) ** 2).mean(1)
    return out


def live_check(s):
    """The exact combination the pipeline uses, against using none of the parts, on the same rows."""
    a, b = (s[s.variant == v].set_index(["game_id", "player_id", "market"]) for v in ("live", "none"))
    b = b.reindex(a.index)
    d = (b.crps - a.crps) / a.index.get_level_values("market").map(SCALE)
    out = {str(y): interval(d[k], a[k].index.get_level_values(0)) for y in (2025, 2026) for k in [(a.season == y).to_numpy()]}
    return {"components": list(LIVE), "relative_crps_gain_over_none": out, "accuracy_2026": accuracy(a[a.season == 2026].reset_index()), "status": "VALIDATED" if out["2025"][0] > 0 and out["2026"][1] > 0 else "NOT_PROVEN"}


def accuracy(x):
    return {m: {"rows": len(z), **{c: round(float(z[c].mean()), 4) for c in ("mae", "bias", "crps", "brier")}, "coverage_p10_p90": round(float(z.in80.mean()), 4)} for m, z in x.groupby("market")}


def interval(diff, games, n=2000, seed=7):
    """Mean and 95% interval, resampling whole games."""
    g = pd.DataFrame({"d": np.asarray(diff, float), "g": np.asarray(games)}).groupby("g").d.agg(["sum", "count"]).to_numpy(float)
    i = np.random.default_rng(seed).integers(0, len(g), (n, len(g)))
    b = g[i, 0].sum(1) / g[i, 1].sum(1)
    return [round(float(x), 4) for x in (g[:, 0].sum() / g[:, 1].sum(), *np.quantile(b, [.025, .975]))]


SCALE = {"targets": 1.3, "receptions": 1.0, "rec_yds": 14.0, "carries": 2.5, "rush_yds": 14.0, "rush_rec_yds": 17.0, "pass_att": 5.0, "pass_yds": 45.0}      # typical CRPS per market, so markets weigh alike


def ablation(s):
    full = s[s.variant == "full"].set_index(["game_id", "player_id", "market"])
    out = {}
    for c in M.COMPONENTS:
        x = s[s.variant == f"no_{c}"].set_index(["game_id", "player_id", "market"]).reindex(full.index)
        d = (x.crps - full.crps) / full.index.get_level_values("market").map(SCALE)
        r = {}
        for season in (2025, 2026):
            k = (full.season == season).to_numpy()
            r[str(season)] = {"rows": int(k.sum()), "games": int(full[k].index.get_level_values(0).nunique()), "relative_crps_cost_of_removal": interval(d[k], full[k].index.get_level_values(0)),
                              "by_market": {m: interval((x.crps - full.crps)[k & (full.index.get_level_values("market") == m)], full[k & (full.index.get_level_values("market") == m)].index.get_level_values(0)) for m in M.MARKETS}}
        dev, test = r["2025"]["relative_crps_cost_of_removal"], r["2026"]["relative_crps_cost_of_removal"]
        r["verdict"] = "VALIDATED" if dev[0] > 0 and test[1] > 0 else "HURTS" if test[2] < 0 else "NOT_PROVEN"
        out[c] = r
    return out


# --- against the existing simulator, same players and games -----------------------------------------------------

def against_simulator(d, which="live"):
    """The live forecast against sim_v7.3.2's archived walk-forward replay, on shared rows."""
    b = pd.read_csv(SIM)
    b = b.assign(market=b.mk.map({v: k for k, v in MK.items()})).copy()
    b = b.dropna(subset=["market"]).rename(columns={"gid": "game_id", "pid": "player_id"})
    k = ["game_id", "player_id", "market"]
    x = d[d.variant == which].merge(b[k + ["actual", *[f"q{i:02d}" for i in range(100)]]], on=k, suffixes=("", "_sim"))
    x = x[(x.actual - x.actual_sim).abs() < .5]
    if not len(x):
        return {}
    y, q = x.actual.to_numpy(float), x[[f"q{i:02d}" for i in range(1, 100)]].to_numpy(float)
    qs = x[[f"q{i:02d}_sim" for i in range(1, 100)]].to_numpy(float)
    x = x[["season", "market", "game_id"]].assign(dc=crps_q(q, y) - crps_q(qs, y), dm=np.abs(y - q[:, 49]) - np.abs(y - qs[:, 49]))
    out = {}
    for (season, m), z in x.groupby(["season", "market"]):
        out.setdefault(str(season), {})[m] = {"rows": len(z), "crps_change": interval(z.dc, z.game_id), "mae_change": interval(z.dm, z.game_id)}
    return out


# --- priced decisions: approved-book closing quotes ---------------------------------------------------------------

def p_over(q, line):
    """Chance of finishing above `line`, from 99 quantiles; half of any exact tie counts."""
    return float((q > line).mean() + .5 * (q == line).mean())


def quotes():
    p = pd.read_csv(H.ROOT / "calibration/outputs/v732/inputs/props.csv.gz")
    p["market"] = p.mk.map({v: k for k, v in MK.items()})
    return p.dropna(subset=["market", "po", "pu", "line"]).drop_duplicates(["gid", "pid", "market", "book"], keep="last")


def candidates(d, q):
    """One row per player-market: the best side and price for each forecast that can be scored. po/pu are quoted break-evens."""
    qc = [f"q{i:02d}" for i in range(1, 100)]
    k = ["game_id", "player_id", "market"]
    q = q.rename(columns={"gid": "game_id", "pid": "player_id"})[k + ["season", "week", "book", "line", "po", "pu", "actual", "mc", "gr"]]
    rows = []
    look = {v: x.set_index(k)[qc] for v, x in d.groupby("variant")}
    info = d[d.variant == "full"].set_index(k)[["team", "name", "pos"]]
    for r in q.itertuples(index=False):
        key = (r.game_id, r.player_id, r.market)
        if key not in info.index or r.actual == r.line:
            continue
        ps = {v: p_over(x.loc[key].to_numpy(float), r.line) for v, x in look.items() if key in x.index}
        rows.append(dict(zip(k, key)) | dict(info.loc[key]) | dict(season=r.season, week=r.week, book=r.book, line=r.line, be_over=r.po, be_under=r.pu, over=r.actual > r.line, sim=r.mc) | ps)
    return pd.DataFrame(rows)


def pick(c, col, floor=.03):
    """The best side and book per player-market for one forecast, kept when it clears the price by `floor`."""
    c = c.dropna(subset=[col, "be_over", "be_under"])
    o, u = c[col] - c.be_over, (1 - c[col]) - c.be_under
    c = c.assign(side=np.where(o >= u, "over", "under"), edge=np.maximum(o, u), be=np.where(o >= u, c.be_over, c.be_under))
    c = c.assign(won=(c.side == "over") == c.over, p=np.where(c.side == "over", c[col], 1 - c[col]))
    c = c.sort_values("edge", ascending=False).drop_duplicates(["game_id", "player_id", "market"])
    return c[c.edge >= floor]


def resilient(b):
    """Still at or above the break-even price in at least two of the three scripts."""
    o = b.side == "over"
    ok = sum(np.where(o, b[f"full|{s}"].fillna(0), 1 - b[f"full|{s}"].fillna(1)) >= b.be for s in ("lead_8", "within_7", "trail_8"))
    return b[ok >= 2]


def unexposed(b):
    """One pick per player, and one per team opportunity pool (passing volume or carries) and direction."""
    pool = np.where(b.market.isin(["carries", "rush_yds"]), "carries", "targets")
    b = b.assign(pool=pool).sort_values("edge", ascending=False).drop_duplicates(["game_id", "player_id"])
    return b.drop_duplicates(["game_id", "team", "pool", "side"])


DIMS = ("simulation_agreement", "scenario_resilience", "game_script_compatibility", "coaching_compatibility", "matchup_efficiency", "price_quality")


def readings(b):
    """The decision dimensions that can be measured on past picks, each from the pick's own side."""
    o = np.where(b.side == "over", 1.0, -1.0)
    side = lambda c: np.where(o > 0, b[c], 1 - b[c])
    scripts = np.stack([np.where(b[f"full|{s}"].notna(), side(f"full|{s}"), b.p) for s in ("lead_8", "within_7", "trail_8")])
    return pd.DataFrame({"simulation_agreement": 1 - 2 * (b.sim - b.full).abs(), "scenario_resilience": (scripts >= b.be.to_numpy()).mean(0), "game_script_compatibility": 1 - 2 * (scripts.max(0) - scripts.min(0)),
                         "coaching_compatibility": o * (b.full - b.no_coaching), "matchup_efficiency": o * (b.full - b.no_matchup), "price_quality": b.edge}, index=b.index).fillna(0.0)


def _logit(x, y, off, lam=20.0):
    w = np.zeros(x.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-(off + x @ w)))
        w += np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x + lam * np.eye(len(w)), x.T @ (y - p) - lam * w)
    return w


def decision_weights(c):
    """Weights learned on 2026 weeks 4-9 and tested on weeks 10-15, against the price alone. Promoted only if they win."""
    b = pick(c[c.season == 2026].dropna(subset=["sim", "no_coaching", "no_matchup"]), "full", floor=0.0)
    tr, te = b[b.week < 10], b[b.week >= 10]
    xa, xb = readings(tr), readings(te)
    mu, sd = xa.mean(), xa.std().replace(0, 1)
    za, zb = ((xa - mu) / sd), ((xb - mu) / sd)
    lo = lambda d: np.log(d.be / (1 - d.be)).to_numpy()
    ll = lambda off, y: np.logaddexp(0, -np.where(y, off, -off))
    base = ll(lo(te), te.won.to_numpy())
    def test(cols):
        w = _logit(np.column_stack([np.ones(len(za)), za[cols]]), tr.won.to_numpy(float), lo(tr))
        return w, interval(ll(lo(te) + np.column_stack([np.ones(len(zb)), zb[cols]]) @ w, te.won.to_numpy()) - base, te.game_id)
    w, full = test(list(DIMS))
    const = test([])[1]
    each = {k: test([k])[1] for k in DIMS}
    return {"version": "decision-weights/1", "train": "2026 weeks 4-9", "test": "2026 weeks 10-15", "train_picks": len(tr), "test_picks": len(te), "fitted": dict(zip(("intercept", *DIMS), np.round(w, 3).tolist())),
            "log_loss_change_vs_price": full, "intercept_only_vs_price": const, "each_dimension_alone_vs_price": each, "status": "VALIDATED" if full[2] < 0 else "NOT_PROMOTED",
            "not_testable_on_past_picks": ["opportunity_sufficiency", "opportunity_stability", "production_requirement_realism", "historical_supporting_evidence", "historical_counterevidence", "probability_calibration", "data_completeness", "portfolio_exposure", "shared_failure_mechanisms"]}


def shared_failure(c):
    """Do two overs that share an assumption really lose together more than unrelated ones? 2026 weeks 4-15."""
    c = c[c.season == 2026].drop_duplicates(["game_id", "player_id", "market"])
    lost = c.assign(lost=~c.over, pool=np.where(c.market.isin(["carries", "rush_yds"]), "carries", "targets"))
    rate = lost.groupby("market").lost.mean()
    out = {}
    p = lost.merge(lost, on="game_id", suffixes=("", "2"))
    p = p[(p.player_id + p.market) < (p.player_id2 + p.market2)]
    kinds = {"same player": p.player_id == p.player_id2, "same team, same opportunity pool, different players": (p.team == p.team2) & (p.pool == p.pool2) & (p.player_id != p.player_id2),
             "same team, different pool": (p.team == p.team2) & (p.pool != p.pool2) & (p.player_id != p.player_id2), "opposing teams": p.team != p.team2}
    for k, m in kinds.items():
        z = p[m]
        out[k] = {"pairs": len(z), "both_lost_minus_independent": interval((z.lost & z.lost2) - z.market.map(rate) * z.market2.map(rate), z.game_id)}
    return out


def gate_quality(full):
    """What the gates let through and what they turned away. A good gate turns away picks that do worse against the price."""
    kept = unexposed(resilient(full))
    gone = full[~full.index.isin(kept.index)]
    pool = lambda b: b.assign(pool=np.where(b.market.isin(["carries", "rush_yds"]), "carries", "targets")).groupby(["game_id", "team", "pool"]).size()
    over = lambda b: b.won.astype(float) - b.be
    n = lambda b: {"picks": len(b), "won_minus_break_even": interval(over(b), b.game_id)}
    return {"accepted": n(kept), "turned_away": n(gone), "accepted_and_lost": round(float(1 - kept.won.mean()), 4), "turned_away_and_won": round(float(gone.won.mean()), 4),
            "most_picks_on_one_team_and_pool": {"before": int(pool(full).max()), "after": int(pool(kept).max())}, "mean_picks_on_one_team_and_pool": {"before": round(float(pool(full).mean()), 2), "after": round(float(pool(kept).mean()), 2)}}


def stability(x, full):
    """Share of picks that stay the same pick when one component is removed."""
    key = lambda b: set(zip(b.game_id, b.player_id, b.market, b.side))
    a = key(full)
    return {k: round(len(a & key(pick(x, f"no_{k}"))) / max(len(a), 1), 3) for k in ("script", "coaching", "opportunity", "matchup", "personnel", "weather")}


def existing_slip_rule(x):
    """The current slip generator's leg rules that can be replayed: overs only, 70% or better, one leg per player."""
    b = pick(x, "sim", floor=-9)
    b = b[(b.side == "over") & (b.p >= .7)]
    return b.sort_values("p", ascending=False).drop_duplicates(["game_id", "player_id"])


def summary(b):
    if not len(b):
        return {"picks": 0}
    profit = np.where(b.won, 1 / b.be - 1, -1.0)
    return {"picks": int(len(b)), "games": int(b.game_id.nunique()), "hit_rate": round(float(b.won.mean()), 4), "break_even": round(float(b.be.mean()), 4), "mean_probability": round(float(b.p.mean()), 4),
            "brier": round(float(((b.p - b.won) ** 2).mean()), 4), "roi": interval(profit, b.game_id)}


def decisions(d):
    c = candidates(d, quotes())
    out = {"rows": len(c), "decision_weights": decision_weights(c), "shared_failure": shared_failure(c)}
    for label, k in (("2026_w04_09", c.week < 10), ("2026_w10_15", c.week >= 10)):
        x, r = c[(c.season == 2026) & k], {}
        r["existing_model"] = summary(pick(x, "sim"))
        r["existing_slip_generator_rules"] = summary(existing_slip_rule(x))
        full = pick(x, "full")
        r["new_forecast"] = summary(full)
        r["live_forecast"] = summary(pick(x, "live"))
        for comp in ("script", "coaching", "opportunity", "matchup", "personnel", "weather"):
            r[f"new_forecast_without_{comp}"] = summary(pick(x, f"no_{comp}"))
        r["new_forecast_resilience_only"] = summary(resilient(full))
        r["new_forecast_exposure_only"] = summary(unexposed(full))
        r["new_pipeline_all_gates"] = summary(unexposed(resilient(full)))
        r["gate_quality"], r["pick_stability_without"] = gate_quality(full), stability(x, full)
        for name, col in (("existing_model", "sim"), ("new_forecast", "full"), ("live_forecast", "live")):
            z = x.dropna(subset=[col]).drop_duplicates(["game_id", "player_id", "market"])
            fair = z.be_over / (z.be_over + z.be_under)
            r[f"brier_all_lines_{name}"] = {"rows": len(z), "model": round(float(((z[col] - z.over) ** 2).mean()), 4), "market": round(float(((fair - z.over) ** 2).mean()), 4),
                                            "model_minus_market": interval((z[col] - z.over) ** 2 - (fair - z.over) ** 2, z.game_id)}
        out[label] = r
    return out


# --- report -----------------------------------------------------------------------------------------------------

def code_hash():
    """The verdicts belong to this exact model and history code."""
    import hashlib
    return hashlib.sha256(b"".join((HERE / f).read_bytes() for f in ("history.py", "model.py"))).hexdigest()


def report(d):
    s = score_rows(relevant(d))
    full = s[s.variant == "full"]
    acc = {str(y): {m: {"rows": len(z), **{c: round(float(z[c].mean()), 4) for c in ("mae", "bias", "crps", "brier")}, "coverage_p10_p90": round(float(z.in80.mean()), 4)} for m, z in x.groupby("market")} for y, x in full.groupby("season")}
    ab = ablation(s[~s.variant.str.contains(r"\|") & ~s.variant.isin(["live", "none"])])
    return {"schema": "ghost6-intelligence-validation/1", "model": M.VERSION, "model_code_sha256": code_hash(), "development": "2025 weeks 5-18", "held_out": "2026 weeks 4-15",
            "assumptions": ["closing spread and total", "starting quarterback and active players known"], "rule": "VALIDATED: removal raises error in 2025, and in 2026 with a 95% interval above zero",
            "components": {c: ab[c]["verdict"] for c in ab}, "live": live_check(s), "accuracy": acc, "ablation": ab, "against_simulator": against_simulator(d), **_dec(d),
            "inputs": {f: _sha(H.ROOT / f) for f in H.pbp_files().values()}, "projection_ready": False}


def markdown(v):
    """BACKTEST.md, written from validation.json so the two cannot disagree."""
    iv = lambda t, k=1, d=1: f"{t[0] * k:+.{d}f} [{t[1] * k:.{d}f}, {t[2] * k:.{d}f}]"
    out = ["# Backtest of the intelligence chain", "", "Written by `python -m engines.intelligence.backtest run`. Do not edit by hand.", "",
           f"Developed on {v['development']}. Scored on {v['held_out']}. Each week is forecast from earlier weeks only.", "Assumed known: " + " and ".join(v["assumptions"]) + ". Brackets are 95% intervals, resampled by game.", "",
           "## Which parts improve the forecast", "", "| Part | Verdict | Extra error when removed, 2025 | 2026 |", "|---|---|---|---|"]
    for k, a in v["ablation"].items():
        out.append(f"| {k} | {a['verdict']} | {_rel(a, '2025')} | {_rel(a, '2026')} |")
    out += ["", "Only a VALIDATED part may change a number. The others are shown as context.", "", f"**The live forecast** uses only {', '.join(v['live']['components'])}. Scored as its own forecast, its error is {_iv(v['live']['relative_crps_gain_over_none']['2025'])} lower than with no parts in 2025 and {_iv(v['live']['relative_crps_gain_over_none']['2026'])} lower in 2026: {v['live']['status']}.", "", "## Accuracy of the live forecast on unseen 2026 games", "", "| Market | Forecasts | Average miss | Bias | Inside the 8-in-10 range |", "|---|---|---|---|---|"]
    for m, a in v["live"]["accuracy_2026"].items():
        out.append(f"| {m} | {a['rows']} | {a['mae']:.2f} | {a['bias']:+.2f} | {a['coverage_p10_p90']:.0%} |")
    out += ["", "## Decisions at real closing prices", "", "Return per $1 at the best closing price of the approved books, with a 3-point edge required.", "", "| Method | Weeks 4-9 picks | Return % | Weeks 10-15 picks | Return % |", "|---|---|---|---|---|"]
    a, b = v["decisions"]["2026_w04_09"], v["decisions"]["2026_w10_15"]
    for k in [k for k in a if isinstance(a[k], dict) and "roi" in a[k]]:
        out.append(f"| {k.replace('_', ' ')} | {a[k]['picks']} | {iv(a[k]['roi'], 100)} | {b[k].get('picks')} | {iv(b[k]['roi'], 100) if 'roi' in b[k] else 'none'} |")
    out += ["", "## Chance estimates against the market", "", "Brier score, model minus market. Above zero means worse than the market.", ""]
    for lab, r in (("Weeks 4-9", a), ("Weeks 10-15", b)):
        out.append(f"- {lab}: existing {iv(r['brier_all_lines_existing_model']['model_minus_market'], 1, 4)}, all parts {iv(r['brier_all_lines_new_forecast']['model_minus_market'], 1, 4)}, live {iv(r['brier_all_lines_live_forecast']['model_minus_market'], 1, 4)}")
    out += ["", "## Do the gates help", "", "| Weeks | Accepted: won minus break-even, points | Turned away: won minus break-even, points | Average picks on one team and pool, before and after |", "|---|---|---|---|"]
    for lab, r in (("4-9", a), ("10-15", b)):
        g = r["gate_quality"]
        out.append(f"| {lab} | {iv(g['accepted']['won_minus_break_even'], 100)} | {iv(g['turned_away']['won_minus_break_even'], 100)} | {g['mean_picks_on_one_team_and_pool']['before']} to {g['mean_picks_on_one_team_and_pool']['after']} |")
    out += ["", "Share of picks that stay the same when a part is removed (weeks 10-15): " + ", ".join(f"{k} {x:.0%}" for k, x in b["pick_stability_without"].items()) + ".", "", "## Do shared assumptions fail together", "", "How much more often two overs both lose than if they were unrelated, in points.", ""]
    out += [f"- {k}: {iv(x['both_lost_minus_independent'], 100)} ({x['pairs']:,} pairs)" for k, x in v["shared_failure"].items()]
    w = v["decision_weights"]
    out += ["", "## Decision weights", "", f"Fitted on {w['train']}, tested on {w['test']}. Log loss against the price alone: {iv(w['log_loss_change_vs_price'], 1, 4)}. Status: {w['status']}.", "The decision score keeps equal weights and is labelled a research baseline.",
            "Not testable on past picks: " + ", ".join(x.replace("_", " ") for x in w["not_testable_on_past_picks"]) + "."]
    return "\n".join(out) + "\n"


def _iv(r):
    return f"{r[0] * 100:.2f}% [{r[1] * 100:.2f}, {r[2] * 100:.2f}]"


def _rel(a, year):
    r = a[year]["relative_crps_cost_of_removal"]
    return f"{r[0] * 100:+.2f}% [{r[1] * 100:.2f}, {r[2] * 100:.2f}]"


def _dec(d):
    x = decisions(d)
    return {"decision_weights": x.pop("decision_weights"), "shared_failure": x.pop("shared_failure"), "decisions": x}


def _sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--rows", help="keep or reuse the scored forecasts (parquet)")
    a = ap.parse_args(argv)
    if a.rows and Path(a.rows).is_file():
        d = pd.read_parquet(a.rows)
        more = {k: v for k, v in VARIANTS.items() if k not in set(d.variant)}
        if more:                                 # same seeds, so added variants line up with the stored ones
            d = pd.concat([d, parallel(variants=more, n=a.n)], ignore_index=True)
            d.to_parquet(a.rows)
    else:
        d = parallel(n=a.n)
        if a.rows:
            d.to_parquet(a.rows)
    OUT.mkdir(parents=True, exist_ok=True)
    doc = report(d) | {"draws": a.n}
    (OUT / "validation.json").write_text(json.dumps(doc, indent=1) + "\n")
    (OUT / "BACKTEST.md").write_text(markdown(doc))
    print(json.dumps(doc["components"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
