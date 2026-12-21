"""Historical coaching tendency profiles, built strictly as of a date, plus their chronological holdout test.

Documented behaviour only: every profile entry is a measured rate on named plays, with its sample size, the
league baseline for the same situations and a shrunk coach effect. Nothing here infers intent; the profile has
an explicit ``speculative_intent`` field that is always empty, because play-by-play cannot show why a coach did
something. Anyone adding intent claims must put them in a separate, labelled source.

Behaviours (offense, regular season, two-point tries and penalties-no-play excluded):
  opening_drive_pass     pass share of the team's first possession (dropbacks / (dropbacks + designed runs))
  neutral_pass           downs 1-2, quarters 1-3, |score diff| <= 7, not the last 2 min of a half
  trailing_pass          trailing by 9+ (any quarter, outside the last 2 min of a half)
  leading_pass           leading by 9+ (same filter)
  second_half_neutral    neutral_pass restricted to quarter 3 (the half-time adjustment, read against Q1-2)
  fourth_go              4th and <= 4 between the opponent 30 and own 35 (yardline_100 30..65), Q1-4 not the
                         last 2 min: went for it (pass or run) vs punt / FG
  no_huddle_neutral      no-huddle share of neutral snaps
  q4_lead_sec_per_play   seconds per offensive play in Q4 while leading by 1-16 (clock management)
  rematch_neutral_delta  neutral pass rate in the second same-season meeting minus the first (documented, n shown)
  qb_change_neutral      neutral pass rate in games started by a QB other than the previous game's starter

Estimation: league baseline = situation-bucket rate as of the date; coach effect = one-step random-effect
log-odds shift sum(y - p) / (sum p(1-p) + PRIOR_W) (prior weight fixed a priori, not tuned on the holdout).

    python -m engines.coaching.profiles holdout --start 2026-09-24 --out research/ghost6_v51/coaching_holdout.json
    python -m engines.coaching.profiles profile --coach "Sean McVay" --as-of 2026-12-20
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SEASON_FILES = {
    2021: "data/historical/nflverse/pbp_2021.parquet",
    2022: "data/historical/nflverse/pbp_2022.parquet",
    2023: "data/historical/nflverse/pbp_2023.parquet",
    2024: "data/historical/nflverse/play_by_play_2024.parquet",
    2025: "data/historical/nflverse/pbp_2025.parquet",
}
COLS = ["game_id", "play_id", "season", "week", "game_date", "season_type", "posteam", "defteam", "home_team",
        "away_team", "home_coach", "away_coach", "down", "ydstogo", "yardline_100", "score_differential", "qtr",
        "half_seconds_remaining", "game_seconds_remaining", "play_type", "qb_dropback", "qb_kneel", "qb_spike",
        "rush_attempt", "qb_scramble", "two_point_attempt", "punt_attempt", "field_goal_attempt", "no_huddle",
        "fixed_drive", "passer_player_id", "wp", "receiver_player_id", "rusher_player_id", "complete_pass",
        "receiving_yards", "rushing_yards", "yards_after_catch", "air_yards", "pass_attempt", "sack"]
PRIOR_W = {"opening_drive_pass": 30.0, "neutral_pass": 60.0, "trailing_pass": 40.0, "leading_pass": 40.0,
           "second_half_neutral": 40.0, "fourth_go": 6.0, "no_huddle_neutral": 60.0}
BINARY = tuple(PRIOR_W)
WINDOW_DAYS = 1100           # ~3 seasons of history for a profile
_C: dict = {}


def latest_2026() -> str:
    fs = sorted(glob.glob(os.path.join(REPO, "data/historical/nflverse/pbp_2026_w1_*_pulled_*.parquet")),
                key=lambda f: int(os.path.basename(f).split("_w1_")[1].split("_")[0]))
    return fs[-1]


def load() -> pd.DataFrame:
    if "p" in _C:
        return _C["p"]
    fr = []
    files = dict(SEASON_FILES)
    files[2026] = os.path.relpath(latest_2026(), REPO)
    for s, rel in files.items():
        p = pd.read_parquet(os.path.join(REPO, rel), columns=COLS)
        fr.append(p[p.season_type == "REG"])
    p = pd.concat(fr, ignore_index=True)
    p["game_date"] = p.game_date.astype(str)
    p = p.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    f = lambda c: p[c].fillna(0).astype(float)  # noqa: E731
    two = f("two_point_attempt") == 1
    p["is_db"] = (f("qb_dropback") == 1) & (f("qb_spike") == 0) & ~two
    p["is_des"] = (f("rush_attempt") == 1) & (f("qb_scramble") == 0) & (f("qb_kneel") == 0) & ~two
    p["scrim"] = p.is_db | p.is_des
    p["coach"] = np.where(p.posteam == p.home_team, p.home_coach, p.away_coach)
    p["late_half"] = p.half_seconds_remaining.fillna(900) <= 120
    gsr = p.game_seconds_remaining
    p["elapsed"] = (gsr - gsr.groupby(p.game_id).shift(-1)).clip(lower=0, upper=60)
    _C["p"] = p
    return p


def _first_drive(p):
    s = p[p.scrim]
    first = s.groupby(["game_id", "posteam"]).fixed_drive.transform("min")
    return s[s.fixed_drive == first]


def behaviour_rows(p: pd.DataFrame) -> dict:
    """{behaviour: DataFrame[game_id, game_date, coach, bucket, y]} for every binary behaviour."""
    s = p[p.scrim]
    sd = s.score_differential
    neutral = s.down.isin([1, 2]) & s.qtr.between(1, 3) & (sd.abs() <= 7) & ~s.late_half
    out = {
        "opening_drive_pass": _first_drive(p).assign(bucket=lambda d: d.down.clip(1, 3).astype(str)),
        "neutral_pass": s[neutral].assign(bucket=lambda d: d.down.astype(int).astype(str)),
        "trailing_pass": s[(sd <= -9) & ~s.late_half].assign(bucket=lambda d: d.qtr.clip(1, 4).astype(str)),
        "leading_pass": s[(sd >= 9) & ~s.late_half].assign(bucket=lambda d: d.qtr.clip(1, 4).astype(str)),
        "second_half_neutral": s[neutral & (s.qtr == 3)].assign(bucket=lambda d: d.down.astype(int).astype(str)),
    }
    for k in list(out):
        out[k] = out[k].assign(y=out[k].is_db.astype(float))
    fo = p[(p.down == 4) & (p.ydstogo <= 4) & p.yardline_100.between(30, 65) & p.qtr.between(1, 4) & ~p.late_half
           & (p.scrim | (p.punt_attempt.fillna(0) == 1) | (p.field_goal_attempt.fillna(0) == 1))]
    out["fourth_go"] = fo.assign(y=fo.scrim.astype(float),
                                 bucket=fo.ydstogo.clip(1, 4).astype(int).astype(str) + "_" +
                                 (fo.yardline_100 // 10).astype(int).astype(str))
    nn = s[neutral]
    out["no_huddle_neutral"] = nn.assign(y=(nn.no_huddle.fillna(0) == 1).astype(float), bucket="all")
    return {k: v[["game_id", "game_date", "season", "week", "coach", "posteam", "bucket", "y"]]
            .assign(team_season=lambda d: d.posteam + "_" + d.season.astype(str)) for k, v in out.items()}


def _logit(x):
    x = np.clip(x, 1e-4, 1 - 1e-4)
    return np.log(x / (1 - x))


def fit_rates(rows: pd.DataFrame, cutoff: str, prior_w: float, window_days=WINDOW_DAYS, key="coach"):
    lo = str((pd.Timestamp(cutoff) - pd.Timedelta(days=window_days)).date())
    h = rows[(rows.game_date < cutoff) & (rows.game_date >= lo)]
    lg = h.groupby("bucket").y.mean()
    glob_rate = float(h.y.mean()) if len(h) else 0.5
    pb = h.bucket.map(lg).fillna(glob_rate).clip(1e-3, 1 - 1e-3)
    h = h.assign(pb=pb.values, base=_logit(pb.values))
    g = h.groupby(key).agg(n=("y", "size"), y=("y", "mean"), pb=("pb", "mean"))
    # MAP random effect per group (Newton, Gaussian prior with precision prior_w/4 on the log-odds shift)
    e = pd.Series(0.0, index=g.index)
    prec = prior_w * 0.25
    for _ in range(12):
        q = 1 / (1 + np.exp(-(h.base.values + h[key].map(e).values)))
        t = pd.DataFrame({"k": h[key].values, "r": h.y.values - q, "v": q * (1 - q)}).groupby("k").sum()
        e = e + (t.r - prec * e) / (t.v + prec)
    g["effect"] = e
    return lg.to_dict(), glob_rate, g


def predict(rows: pd.DataFrame, lg: dict, glob_rate: float, eff: pd.DataFrame, use_coach=True, key="coach"):
    pb = rows.bucket.map(lg).fillna(glob_rate).clip(1e-3, 1 - 1e-3).values
    if not use_coach:
        return pb
    e = rows[key].map(eff.effect).fillna(0.0).values
    return 1 / (1 + np.exp(-(_logit(pb) + e)))


def tempo_rows(p):
    s = p[p.scrim & (p.qtr == 4) & p.score_differential.between(1, 16) & p.elapsed.notna()]
    return s[["game_id", "game_date", "season", "week", "coach", "posteam", "elapsed"]]


def profile(coach: str, as_of: str) -> dict:
    p = load()
    p = p[p.game_date < as_of]
    rows = behaviour_rows(p)
    prof = {"coach": coach, "as_of": as_of, "max_data_date": str(p.game_date.max()), "documented": {},
            "speculative_intent": [], "intent_note": "play-by-play shows what was called, never why; not inferred"}
    for k, r in rows.items():
        lg, gr, eff = fit_rates(r, as_of, PRIOR_W[k])
        if coach in eff.index:
            e = eff.loc[coach]
            prof["documented"][k] = dict(rate=round(float(e.y), 4), league_same_situations=round(float(e.pb), 4),
                                         n=int(e.n), shrunk_logodds_effect=round(float(e.effect), 4))
        else:
            prof["documented"][k] = dict(rate=None, n=0, note="no plays in window")
    t = tempo_rows(p)
    lo = str((pd.Timestamp(as_of) - pd.Timedelta(days=WINDOW_DAYS)).date())
    t = t[t.game_date >= lo]
    tc = t[t.coach == coach]
    prof["documented"]["q4_lead_sec_per_play"] = dict(value=round(float(tc.elapsed.mean()), 2) if len(tc) else None,
                                                       league=round(float(t.elapsed.mean()), 2), n=int(len(tc)))
    nr = rows["neutral_pass"]
    nr = nr[(nr.coach == coach) & (nr.game_date >= lo)]
    if len(nr):
        gm = nr.groupby(["game_id", "posteam", "season", "game_date"]).y.agg(["mean", "size"]).reset_index()
        gm["opp"] = [g.split("_")[2] if g.split("_")[3] == t_ else g.split("_")[3]
                     for g, t_ in zip(gm.game_id, gm.posteam)]
        gm = gm.sort_values("game_date")
        gm["meeting"] = gm.groupby(["season", "opp"]).cumcount()
        pairs = gm.pivot_table(index=["season", "opp"], columns="meeting", values="mean")
        if 1 in pairs.columns:
            d = (pairs[1] - pairs[0]).dropna()
            prof["documented"]["rematch_neutral_delta"] = dict(mean=round(float(d.mean()), 4) if len(d) else None,
                                                                n_rematches=int(len(d)),
                                                                status="research_only (n too small to validate)")
    qb = p[p.is_db & p.passer_player_id.notna()].groupby(["game_id", "posteam", "game_date"]).passer_player_id \
        .agg(lambda x: x.value_counts().index[0]).reset_index().sort_values("game_date")
    qb["prev"] = qb.groupby("posteam").passer_player_id.shift()
    chg = set(qb.loc[qb.prev.notna() & (qb.prev != qb.passer_player_id), "game_id"] + "|" +
              qb.loc[qb.prev.notna() & (qb.prev != qb.passer_player_id), "posteam"])
    if len(nr):
        key = nr.game_id + "|" + nr.posteam
        a, b = nr[key.isin(chg)], nr[~key.isin(chg)]
        prof["documented"]["qb_change_neutral"] = dict(rate_new_starter=round(float(a.y.mean()), 4) if len(a) else None,
                                                        n_plays=int(len(a)), n_games=int(a.game_id.nunique()),
                                                        rate_same_starter=round(float(b.y.mean()), 4) if len(b) else None,
                                                        status="research_only")
    return prof


def _ll(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def holdout(start: str, end: str | None = None, B=2000, seed=7) -> dict:
    """Chronological test: each week's plays predicted from data strictly before that week's first game."""
    p = load()
    rows = behaviour_rows(p)
    tempo = tempo_rows(p)
    test_weeks = p[(p.game_date >= start) & ((p.game_date <= end) if end else True)][["season", "week"]] \
        .drop_duplicates().sort_values(["season", "week"]).values.tolist()
    res = {"start": start, "end": end or str(p.game_date.max()), "weeks": len(test_weeks), "behaviours": {}}
    rng = np.random.default_rng(seed)
    for k, r in rows.items():
        parts = []
        for s, w in test_weeks:
            wk = r[(r.season == s) & (r.week == w)]
            if not len(wk):
                continue
            cutoff = p[(p.season == s) & (p.week == w)].game_date.min()
            assert wk.game_date.min() >= cutoff
            lg, gr, eff = fit_rates(r, cutoff, PRIOR_W[k])
            lg2, gr2, eff2 = fit_rates(r, cutoff, PRIOR_W[k], window_days=250, key="team_season")
            parts.append(wk.assign(p_league=predict(wk, lg, gr, eff, False), p_coach=predict(wk, lg, gr, eff, True),
                                   p_team=predict(wk, lg2, gr2, eff2, True, key="team_season")))
        d = pd.concat(parts)
        d["d"] = _ll(d.y, d.p_coach) - _ll(d.y, d.p_league)
        dt = (_ll(d.y, d.p_team) - _ll(d.y, d.p_league)).groupby(d.game_id).sum()
        gsum = d.groupby("game_id").d.sum()
        n_plays = len(d)
        boots = [gsum.sample(len(gsum), replace=True, random_state=int(rng.integers(1e9))).sum() / n_plays
                 for _ in range(B)]
        lo, hi = np.quantile(boots, [0.05, 0.95])
        better = hi < 0
        bt = [dt.sample(len(dt), replace=True, random_state=int(rng.integers(1e9))).sum() / n_plays for _ in range(B)]
        tlo, thi = np.quantile(bt, [0.05, 0.95])
        res["behaviours"][k] = dict(n_plays=int(n_plays), n_games=int(gsum.size),
                                    logloss_league=round(float(_ll(d.y, d.p_league).mean()), 5),
                                    logloss_coach=round(float(_ll(d.y, d.p_coach).mean()), 5),
                                    diff_per_play=round(float(d.d.mean()), 5), ci90=[round(lo, 5), round(hi, 5)],
                                    verdict="documented_and_predictive" if better else "documented_not_predictive",
                                    team_season_challenger=dict(logloss=round(float(_ll(d.y, d.p_team).mean()), 5),
                                                                diff_per_play=round(float(dt.sum() / n_plays), 5),
                                                                ci90=[round(tlo, 5), round(thi, 5)]))
    # tempo: MSE of seconds per play, coach mean (shrunk, m=60 plays) vs league
    parts = []
    for s, w in test_weeks:
        wk = tempo[(tempo.season == s) & (tempo.week == w)]
        if not len(wk):
            continue
        cutoff = p[(p.season == s) & (p.week == w)].game_date.min()
        lo_d = str((pd.Timestamp(cutoff) - pd.Timedelta(days=WINDOW_DAYS)).date())
        h = tempo[(tempo.game_date < cutoff) & (tempo.game_date >= lo_d)]
        lgm = h.elapsed.mean()
        c = h.groupby("coach").elapsed.agg(["sum", "size"])
        cm = (c["sum"] + 60 * lgm) / (c["size"] + 60)
        parts.append(wk.assign(f_league=lgm, f_coach=wk.coach.map(cm).fillna(lgm)))
    d = pd.concat(parts)
    d["d"] = (d.elapsed - d.f_coach) ** 2 - (d.elapsed - d.f_league) ** 2
    gsum = d.groupby("game_id").d.sum()
    boots = [gsum.sample(len(gsum), replace=True, random_state=int(rng.integers(1e9))).sum() / len(d) for _ in range(B)]
    lo, hi = np.quantile(boots, [0.05, 0.95])
    res["behaviours"]["q4_lead_sec_per_play"] = dict(
        n_plays=int(len(d)), n_games=int(gsum.size), mse_league=round(float(((d.elapsed - d.f_league) ** 2).mean()), 3),
        mse_coach=round(float(((d.elapsed - d.f_coach) ** 2).mean()), 3), diff_per_play=round(float(d.d.mean()), 4),
        ci90=[round(lo, 4), round(hi, 4)], verdict="documented_and_predictive" if hi < 0 else "documented_not_predictive")
    for k in ("rematch_neutral_delta", "qb_change_neutral"):
        res["behaviours"][k] = dict(verdict="research_only", reason="profiled with n shown; too few events per coach "
                                    "to run a per-coach chronological test")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    h = sub.add_parser("holdout")
    h.add_argument("--start", default="2026-09-24")
    h.add_argument("--end")
    h.add_argument("--out")
    q = sub.add_parser("profile")
    q.add_argument("--coach", required=True)
    q.add_argument("--as-of", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "holdout":
        r = holdout(a.start, a.end)
        if a.out:
            os.makedirs(os.path.dirname(a.out), exist_ok=True)
            json.dump(r, open(a.out, "w"), indent=1)
        print(json.dumps(r, indent=1))
    elif a.cmd == "profile":
        print(json.dumps(profile(a.coach, a.as_of), indent=1))


if __name__ == "__main__":
    main()
