"""Walk-forward test of the free zone and lane maps. Research only.

Shrinkage is tuned on 2025 weeks 5-18 and then frozen. 2026 weeks 5-15 are scored once,
each week using earlier weeks only. Range widening for week t is learned from 2025 and
from 2026 weeks before t. Negative results are written out the same way as positive ones.

    python -m tools.dual_board_evidence_backtest
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools import dual_board_evidence as E

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "research/dual_boards/evidence/backtest_2026_w5_15.json"
GRID = (10, 25, 50, 100, 200, 400, 800, 1600)
EFF_GRID = (10, 25, 50, 100, 200, 400, 800)
MIN_ATTEMPTS = 10
FLAT = {"share": 1.0, "efficiency": 1.0}
SIDES = {"pass": ("qb_pass", "defense_pass"), "rush": ("offense_rush", "defense_rush")}


def load(season):
    if season == 2025:
        pbp = pd.read_parquet(REPO / E.NFLVERSE / "pbp_2025.parquet")
    else:
        pbp, _ = E.pick_snapshot(REPO, "pbp_2026_w1_*_pulled_*", 16, E.utc("2026-12-23T21:00:00Z"))
    return E.attempts(pbp[pbp.season_type.eq("REG")])


def tables(x, by, keys, ycol):
    known = x[x.cell.ne("UNK")]
    g = known.assign(y=known[ycol].fillna(0)).groupby([by, "cell"]).y.agg(["size", "sum"])
    n = g["size"].unstack(fill_value=0).reindex(columns=keys, fill_value=0)
    y = g["sum"].unstack(fill_value=0).reindex(columns=keys, fill_value=0)
    return {i: (n.loc[i].to_numpy(float), y.loc[i].to_numpy(float)) for i in n.index}


def rows(plays, kind, weeks):
    """One row per game and side: prior counts, league table, and what then happened."""
    keys = E.ZONES[:-1] if kind == "pass" else E.RUSH_LANES[:-1]
    ycol = "passing_yards" if kind == "pass" else "rushing_yards"
    off = "passer_player_id" if kind == "pass" else "posteam"
    empty = (np.zeros(len(keys)), np.zeros(len(keys)))
    out = []
    for w in weeks:
        past, now = plays[plays.week.lt(w)], plays[plays.week.eq(w)]
        lg, o, d = E.league_table(past, kind), tables(past, off, keys, ycol), tables(past, "defteam", keys, ycol)
        for (gid, team, dteam), x in now.groupby(["game_id", "posteam", "defteam"]):
            if kind == "pass":
                who = x.passer_player_id.value_counts().index[0]
                x = x[x.passer_player_id.eq(who)]
                if len(x) < MIN_ATTEMPTS:
                    continue
            else:
                who = team
            seen = tables(x.assign(one=1), "one", keys, ycol).get(1)
            if seen is None:
                continue
            out.append({"week": w, "game": gid, "off": o.get(who, empty), "def": d.get(dteam, empty), "lg": lg,
                        "n": seen[0], "y": seen[1], "total": len(x), "yards": float(x[ycol].sum()),
                        "comp": float(x.complete_pass.eq(1).sum()) if kind == "pass" else None})
    return out


def shares(r, ko, kd):
    lg = r["lg"]["share"]
    o = (r["off"][0] + ko * lg) / (r["off"][0].sum() + ko)
    d = (r["def"][0] + kd * lg) / (r["def"][0].sum() + kd)
    both = o * d / lg
    raw = (r["off"][0] + 1) / (r["off"][0].sum() + len(lg))
    return {"league": lg, "raw_offense": raw, "offense": o, "defense": d, "offense_x_defense": both / both.sum()}


def loss(r, p):
    return -float(r["n"] @ np.log(p))


def tune(data, kind):
    def total(pick, ko=100, kd=100):
        return sum(loss(r, shares(r, ko, kd)[pick]) for r in data)
    ko = min(GRID, key=lambda k: total("offense", ko=k))
    kd = min(GRID, key=lambda k: total("defense", kd=k))

    def sse(k):
        s = 0.0
        for r in data:
            m = r["lg"]["mean"]
            e = (r["off"][1] + k * m) / (r["off"][0] + k)
            hit = r["n"] > 0
            s += float((r["n"][hit] * (r["y"][hit] / r["n"][hit] - e[hit]) ** 2).sum())
        return s
    a, b = SIDES[kind]
    return {a: ko, b: kd, kind + "_efficiency": min(EFF_GRID, key=sse)}


def boot(num, den, games, reps=2000, seed=20261223):
    """Mean difference per play with a 95% range from resampling whole games."""
    d = pd.DataFrame({"g": games, "a": num, "b": den}).groupby("g").sum().to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(d), (reps, len(d)))
    s = d[idx].sum(1)
    lo, hi = np.quantile(s[:, 0] / s[:, 1], [.025, .975])
    return {"delta": round(float(d[:, 0].sum() / d[:, 1].sum()), 5), "ci95": [round(float(lo), 5), round(float(hi), 5)],
            "better_than_baseline": bool(hi < 0), "games": len(d)}


def score_shares(data, k, kind):
    a, b = SIDES[kind]
    names = ("league", "raw_offense", "offense", "defense", "offense_x_defense")
    n = np.array([r["n"].sum() for r in data])
    l = {m: np.array([loss(r, shares(r, k[a], k[b])[m]) for r in data]) for m in names}
    g = [r["game"] for r in data]
    return {"plays": int(n.sum()), "log_loss_per_play": {m: round(float(v.sum() / n.sum()), 5) for m, v in l.items()},
            "vs_league": {m: boot(l[m] - l["league"], n, g) for m in names[1:]}}


def tune_mean(data):
    def err(k):
        s = 0.0
        for r in data:
            m = r["lg"]["share"] @ r["lg"]["mean"]
            s += r["total"] * (r["yards"] / r["total"] - (r["off"][1].sum() + k * m) / (r["off"][0].sum() + k)) ** 2
        return s
    return min(GRID, key=err)


def score_yards(data, k, kind, k_mean):
    """Can the map predict yards per play better than one shrunk average? Unknown-zone plays count in the result."""
    a, b = SIDES[kind]
    ke = k[kind + "_efficiency"]
    pred = {m: [] for m in ("league", "offense_average", "offense_plus_defense", "zone_matchup")}
    for r in data:
        lg = r["lg"]
        m = lg["share"] @ lg["mean"]
        # The league mean is per known-zone play for every method, so all share one offset.
        o = (r["off"][1].sum() + k_mean * m) / (r["off"][0].sum() + k_mean)
        d = (r["def"][1].sum() + k_mean * m) / (r["def"][0].sum() + k_mean)
        eo = (r["off"][1] + ke * lg["mean"]) / (r["off"][0] + ke)
        ed = (r["def"][1] + ke * lg["mean"]) / (r["def"][0] + ke)
        pred["league"].append(m)
        pred["offense_average"].append(o)
        pred["offense_plus_defense"].append(o + d - m)
        pred["zone_matchup"].append(float(shares(r, k[a], k[b])["offense_x_defense"] @ (eo + ed - lg["mean"])))
    known = np.array([r["n"].sum() for r in data])
    y = np.array([r["y"].sum() for r in data]) / known
    g = [r["game"] for r in data]
    se = {m: known * (np.array(p) - y) ** 2 for m, p in pred.items()}
    return {"rmse": {m: round(float(np.sqrt(s.sum() / known.sum())), 4) for m, s in se.items()},
            "zone_matchup_vs_offense_average": boot(se["zone_matchup"] - se["offense_average"], known, g),
            "zone_matchup_vs_offense_plus_defense": boot(se["zone_matchup"] - se["offense_plus_defense"], known, g),
            "zone_matchup_vs_league": boot(se["zone_matchup"] - se["league"], known, g),
            "offense_average_vs_league": boot(se["offense_average"] - se["league"], known, g)}


def residuals(data, k, kind):
    """Standardised misses of each next-game share and zone average, before any widening."""
    a, b = SIDES[kind]
    out = []
    for r in data:
        for role, side in ((a, "off"), (b, "def")):
            c, y = r[side]
            e = E.estimate(c, y, r["lg"], k[role], k[kind + "_efficiency"], FLAT)
            obs, n = r["n"] / r["n"].sum(), r["n"]
            for i in range(len(n)):
                out.append((r["week"], r["game"], E.bucket(int(c.sum())), "share", abs(obs[i] - e["share"][i]) / e["sd_share"][i], e["sd_share"][i]))
                if n[i] > 0:
                    out.append((r["week"], r["game"], E.bucket(int(c.sum())), "efficiency", abs(y_i(r, i) - e["eff"][i]) / e["sd_eff"][i], e["sd_eff"][i]))
    return pd.DataFrame(out, columns=["week", "game", "bucket", "metric", "z", "sd"])


def y_i(r, i):
    return r["y"][i] / r["n"][i]


def factors(res, floor=200):
    """Widening per sample-size bucket. Never below 1, and never below a larger-sample bucket."""
    out, labels = {}, [b[2] for b in E.QB_BUCKETS]
    for m in ("share", "efficiency"):
        x, last = res[res.metric.eq(m)], 1.0
        pooled = max(1.0, float(x.z.quantile(.8)) / E.Z80)
        for lab in reversed(labels):
            z = x[x.bucket.eq(lab)].z
            last = max(last, float(z.quantile(.8)) / E.Z80 if len(z) >= floor else pooled)
            out.setdefault(lab, {})[m] = round(last, 4)
    return {lab: out[lab] for lab in labels}


def score_ranges(res25, res26):
    kept = []
    for w in sorted(res26.week.unique()):
        f = factors(pd.concat([res25, res26[res26.week.lt(w)]]))
        x = res26[res26.week.eq(w)].copy()
        x["f"] = [f[b][m] for b, m in zip(x.bucket, x.metric)]
        kept.append(x)
    x = pd.concat(kept)
    x["naive"], x["wide"] = x.z.le(E.Z80), x.z.le(E.Z80 * x.f)
    cols = lambda g: {"checks": len(g), "naive_coverage": round(float(g.naive.mean()), 4), "widened_coverage": round(float(g.wide.mean()), 4),
                      "mean_half_width_naive": round(float((g.sd * E.Z80).mean()), 4), "mean_half_width_widened": round(float((g.sd * g.f * E.Z80).mean()), 4)}
    return {m: {"all": cols(d), "by_prior_sample": {b: cols(g) for b, g in d.groupby("bucket")}} for m, d in x.groupby("metric")}


def revisions():
    """How often do later data corrections change a map built at the time?"""
    out = {}
    final, _ = E.pick_snapshot(REPO, "pbp_2026_w1_*_pulled_*", 16, E.utc("2026-12-23T21:00:00Z"))
    for side in sorted((REPO / E.NFLVERSE).glob("pbp_2026_w1_*_pulled_*.provenance.json")):
        p = json.loads(side.read_bytes())
        top = max(p["weeks_present"])
        if top >= 15 or "pulled_utc" not in p:
            continue
        old = pd.read_parquet(REPO / p["file"])
        cells = changed = moved = 0
        for x, y, unit in zip(E.attempts(old), E.attempts(final[final.week.le(top)]), ("attempts", "carries")):
            fn = E.pass_cells if unit == "attempts" else E.rush_cells
            for t in sorted(set(x.defteam)):
                a, b = fn(x[x.defteam.eq(t)]), fn(y[y.defteam.eq(t)])
                for z in a:
                    cells += 1
                    changed += (a[z][unit], a[z]["yards"]) != (b[z][unit], b[z]["yards"])
                    moved += abs(a[z][unit] - b[z][unit])
        out[Path(p["file"]).name] = {"through_week": top, "defense_cells": cells, "cells_changed": changed, "plays_moved": moved}
    return out


def starters():
    """Depth-chart QB1 at kickoff against the passer who actually threw first."""
    d = pd.read_csv(REPO / E.NFLVERSE / "derived_pit/depth_qb1_snapshots_2025_2026.csv")
    d = d[d.season.eq(2026)].assign(at=lambda x: pd.to_datetime(x.dt, utc=True)).sort_values("at")
    pbp, _ = E.pick_snapshot(REPO, "pbp_2026_w1_*_pulled_*", 16, E.utc("2026-12-23T21:00:00Z"))
    p, _ = E.attempts(pbp)
    p = p.assign(kick=pd.to_datetime(p.start_time, format="%m/%d/%y, %H:%M:%S").dt.tz_localize(E.ET).dt.tz_convert("UTC"))
    p = p[p.kick.le(d["at"].max() + pd.Timedelta(days=2))].sort_values("play_id")
    n, wrong = 0, []
    for (gid, team), x in p.groupby(["game_id", "posteam"]):
        s = d[d.team.eq(team) & d["at"].lt(x.kick.iloc[0])]
        if s.empty:
            continue
        n += 1
        if s.iloc[-1].gsis_id != x.passer_player_id.iloc[0]:
            wrong.append([gid, team, s.iloc[-1].player_name, x.passer_player_name.iloc[0]])
    return {"team_games": n, "wrong": len(wrong), "accuracy": round(1 - len(wrong) / n, 4), "misses": wrong,
            "note": "Label is the first official passer, which can differ from the starter on trick plays or early injury."}


def main():
    train, test = load(2025), load(2026)
    result = {"schema": "ghost6-free-evidence-backtest/1", "tuned_on": "2025 weeks 5-18", "tested_on": "2026 weeks 5-15",
              "projection_ready": False, "production_weight": 0}
    cal = {"schema": "ghost6-free-evidence-calibration/1", "shrink": {}, "widening": {},
           "tuned_on": "shrinkage: 2025 weeks 5-18; widening: 2025 weeks 5-18 plus 2026 weeks 5-15",
           "use_from_week": 16, "target_coverage": .8,
           "note": "Widening is measured on games scored without routes or pressure, so it includes their absence but does not isolate it."}
    for i, kind in enumerate(("pass", "rush")):
        a, b = rows(train[i], kind, range(5, 19)), rows(test[i], kind, range(5, 16))
        k, km = tune(a, kind), tune_mean(a)
        ra, rb = residuals(a, k, kind), residuals(b, k, kind)
        cal["shrink"] |= k
        cal["widening"][kind] = factors(pd.concat([ra, rb]))
        result[kind] = {"team_games": len(b), "games": len({r["game"] for r in b}), "shrink_k": k, "average_k": km,
                        "where_plays_go": score_shares(b, k, kind), "yards_per_play": score_yards(b, k, kind, km),
                        "ranges_80pct": score_ranges(ra, rb)}
    result["data_revisions"], result["depth_chart_qb1"] = revisions(), starters()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    E.CALIBRATION.write_text(json.dumps(cal, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
