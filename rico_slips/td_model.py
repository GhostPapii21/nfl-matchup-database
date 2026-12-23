"""Simple, walk-forward touchdown model for anytime / 2+ / first-half TD legs (research only).

Book TD prices are not saved anywhere in this repo, and sim_v7 TD markets fail their calibration gate, so this is a
plain usage-based estimate:
  lambda = (carries/g * rush TD rate + targets/g * rec TD rate), rates shrunk toward the league rate for that
  opportunity type (prior weight M opportunities), usage = mean of the player's last N games.
  P(anytime) = 1 - exp(-lambda); P(2+) = 1 - exp(-lambda)(1 + lambda); P(1st-half TD) = 1 - exp(-H * lambda).
Validated on 2024 (weeks 5-18, using only earlier weeks) by `python -m rico_slips.td_model --validate`.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from engines.input_manifest import registered

ROOT = Path(__file__).resolve().parents[1]
NV = ROOT / "data/historical/nflverse"
PBP_2026 = ROOT / registered("pbp_2026")
COLS = ["game_id", "week", "qtr", "posteam", "rusher_player_id", "receiver_player_id", "td_player_id",
        "touchdown", "rush_attempt", "pass_attempt", "season_type"]
M_PRIOR = 60.0     # opportunities of prior weight
N_LAST = 6         # usage window (games)


def player_games(pbp: pd.DataFrame) -> pd.DataFrame:
    pbp = pbp[pbp.season_type == "REG"] if "season_type" in pbp else pbp
    car = pbp[pbp.rush_attempt == 1].groupby(["game_id", "week", "rusher_player_id"]).size().rename("carries")
    tgt = pbp[(pbp.pass_attempt == 1) & pbp.receiver_player_id.notna()].groupby(
        ["game_id", "week", "receiver_player_id"]).size().rename("targets")
    car.index.names = tgt.index.names = ["game_id", "week", "pid"]
    g = pd.concat([car, tgt], axis=1).fillna(0)
    td = pbp[(pbp.touchdown == 1) & pbp.td_player_id.notna()]
    rush_td = td[td.td_player_id == td.rusher_player_id].groupby(["game_id", "week", "td_player_id"]).size()
    rec_td = td[td.td_player_id == td.receiver_player_id].groupby(["game_id", "week", "td_player_id"]).size()
    h1 = td[td.qtr <= 2].groupby(["game_id", "week", "td_player_id"]).size()
    for s, n in ((rush_td, "rush_td"), (rec_td, "rec_td"), (h1, "td_1h")):
        s.index.names = ["game_id", "week", "pid"]
        g[n] = s
    g = g.fillna(0).reset_index()
    g["td"] = g.rush_td + g.rec_td
    return g


def rates_before(g: pd.DataFrame, week: int) -> dict:
    h = g[g.week < week]
    return dict(rush=h.rush_td.sum() / max(h.carries.sum(), 1), rec=h.rec_td.sum() / max(h.targets.sum(), 1),
                h1=h.td_1h.sum() / max(h.td.sum(), 1))


def lam_for(g: pd.DataFrame, pid: str, week: int, lg: dict) -> float | None:
    h = g[(g.pid == pid) & (g.week < week)].sort_values("week")
    if len(h) < 2:
        return None
    last = h.tail(N_LAST)
    cr = (h.rush_td.sum() + M_PRIOR * lg["rush"]) / (h.carries.sum() + M_PRIOR)
    tr = (h.rec_td.sum() + M_PRIOR * lg["rec"]) / (h.targets.sum() + M_PRIOR)
    return float(last.carries.mean() * cr + last.targets.mean() * tr)


CAL_PATH = Path(__file__).resolve().parent / "data" / "td_calibration.json"


def _cal() -> tuple[float, float]:
    if CAL_PATH.exists():
        c = json.loads(CAL_PATH.read_text())
        return c["a"], c["b"]
    return 0.0, 1.0


def probs(lam: float, h1: float, cal: tuple[float, float] | None = None) -> dict:
    a, b = cal if cal is not None else _cal()
    lam = max(a + b * lam, 1e-4)
    return dict(lam=lam, p_anytime=1 - math.exp(-lam), p_2plus=1 - math.exp(-lam) * (1 + lam),
                p_1h=1 - math.exp(-h1 * lam))


def raw_rows(pbp_path: Path) -> pd.DataFrame:
    g = player_games(pd.read_parquet(pbp_path, columns=COLS))
    rows = []
    for w in range(5, 19):
        lg = rates_before(g, w)
        cur = g[(g.week == w) & ((g.carries + g.targets) >= 3)]
        for r in cur.itertuples():
            lam = lam_for(g, r.pid, w, lg)
            if lam is not None:
                rows.append(dict(week=w, lam_raw=lam, h1r=lg["h1"], any=int(r.td >= 1), two=int(r.td >= 2), h1=int(r.td_1h >= 1)))
    return pd.DataFrame(rows)


def _ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_cal(df: pd.DataFrame) -> tuple[float, float]:
    best = None
    for a in np.arange(0.0, 0.31, 0.01):
        for b in np.arange(0.3, 1.21, 0.02):
            lam = np.maximum(a + b * df.lam_raw, 1e-4)
            ll = _ll(df["any"], 1 - np.exp(-lam)) + _ll(df.two, 1 - np.exp(-lam) * (1 + lam)) + _ll(df.h1, 1 - np.exp(-df.h1r * lam))
            if best is None or ll < best[0]:
                best = (ll, float(a), float(b))
    return best[1], best[2]


def score(df: pd.DataFrame, cal: tuple[float, float]) -> dict:
    df = df.copy()
    for k, v in pd.DataFrame([probs(l, h, cal) for l, h in zip(df.lam_raw, df.h1r)]).items():
        df[k] = v.values
    out = {"n": len(df)}
    for p, y in (("p_anytime", "any"), ("p_2plus", "two"), ("p_1h", "h1")):
        b = pd.cut(df[p], [0, .1, .2, .3, .4, .5, .6, 1])
        cal_t = df.groupby(b, observed=True).agg(n=(y, "size"), pred=(p, "mean"), hit=(y, "mean")).round(3)
        base = df[y].mean()
        out[p] = {"log_loss": round(_ll(df[y], df[p]), 4), "log_loss_flat_rate": round(_ll(df[y], np.full(len(df), base)), 4),
                  "calibration": [dict(bucket=str(r[p]), n=int(r.n), pred=float(r.pred), hit=float(r.hit)) for _, r in cal_t.reset_index().iterrows()]}
    return out


def validate_and_fit(train: Path, test: Path) -> dict:
    tr, te = raw_rows(train), raw_rows(test)
    cal = fit_cal(tr)
    res = {"fit_on": train.name, "scored_on": test.name, "a": cal[0], "b": cal[1],
           "train": score(tr, cal), "test_out_of_sample": score(te, cal), "test_uncalibrated": score(te, (0.0, 1.0))}
    CAL_PATH.write_text(json.dumps({"a": cal[0], "b": cal[1], "fit_on": train.name}, indent=1))
    return res


def validate(pbp_path: Path) -> dict:
    g = player_games(pd.read_parquet(pbp_path, columns=COLS))
    rows = []
    for w in range(5, 19):
        lg = rates_before(g, w)
        cur = g[(g.week == w) & ((g.carries + g.targets) >= 3)]
        for r in cur.itertuples():
            lam = lam_for(g, r.pid, w, lg)
            if lam is None:
                continue
            p = probs(lam, lg["h1"])
            rows.append(dict(week=w, **p, any=int(r.td >= 1), two=int(r.td >= 2), h1=int(r.td_1h >= 1)))
    df = pd.DataFrame(rows)
    out = {"n": len(df)}
    for p, y in (("p_anytime", "any"), ("p_2plus", "two"), ("p_1h", "h1")):
        b = pd.cut(df[p], [0, .1, .2, .3, .4, .5, .6, 1])
        cal = df.groupby(b, observed=True).agg(n=(y, "size"), pred=(p, "mean"), hit=(y, "mean")).round(3)
        eps = 1e-6
        ll = -np.mean(df[y] * np.log(df[p] + eps) + (1 - df[y]) * np.log(1 - df[p] + eps))
        base = df[y].mean()
        ll0 = -np.mean(df[y] * np.log(base) + (1 - df[y]) * np.log(1 - base))
        out[p] = {"log_loss": round(float(ll), 4), "log_loss_flat_rate": round(float(ll0), 4),
                  "calibration": cal.reset_index().astype({p: str}).to_dict("records")}
    return out


def predict_2026(week: int, pbp_path: Path = PBP_2026) -> pd.DataFrame:
    g = player_games(pd.read_parquet(pbp_path, columns=COLS))
    lg = rates_before(g, week)
    ros = pd.read_parquet(NV / "ros_2026.parquet", columns=["gsis_id", "full_name", "team", "position"]).drop_duplicates("gsis_id")
    out = []
    for pid in g[g.week >= week - 4].pid.unique():
        lam = lam_for(g, pid, week, lg)
        if lam is None:
            continue
        out.append(dict(pid=pid, **probs(lam, lg["h1"])))
    df = pd.DataFrame(out).merge(ros, left_on="pid", right_on="gsis_id", how="left")
    return df.drop(columns="gsis_id").sort_values("lam", ascending=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--test-pbp", default="/tmp/nv/pbp_2025.parquet")
    ap.add_argument("--week", type=int, default=13)
    a = ap.parse_args()
    if a.validate:
        res = validate_and_fit(NV / "play_by_play_2024.parquet", Path(a.test_pbp))
        (Path(__file__).resolve().parent / "data" / "td_validation.json").write_text(json.dumps(res, indent=1))
        print(json.dumps({k: (v if not isinstance(v, dict) else {m: (x if not isinstance(x, dict) else {kk: x[kk] for kk in ("log_loss", "log_loss_flat_rate")}) for m, x in v.items()}) for k, v in res.items()}, indent=1))
    else:
        print(predict_2026(a.week).head(30).to_string())
