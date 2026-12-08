"""Do weather, rest, travel and a defense's takeaway history move a team's pass volume / conversion beyond the market?
And how much of an offense's (or defense's) recent form should be regressed to the mean?

Team-game table from nflverse pbp (2018, 2020, 2022, 2024, 2025, 2026 wk1-12). Everything a game's predictors use is
known before kickoff: market spread/total (pbp spread_line/total_line), rest days (games.csv), stadium weather as
recorded by nflverse (temp/wind, outdoors only; 2026 wk5+ has none), great-circle travel from home stadium, and the
team's / opponent's prior games in the same season.

Validation: leave-one-season-out. Every season is predicted from coefficients fitted on the other seasons, and
season-to-date features use only earlier games of that season. Reported: coefficient, 90% CI (game-clustered
bootstrap on all data), and out-of-sample MAE change from adding the factor to the market baseline.

    python research/mnf_audit_2026-11-30/env_backtest.py --out research/mnf_audit_2026-11-30/env_backtest.json
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PBP = {2018: "data/historical/nflverse/pbp_2018.parquet", 2020: "data/historical/nflverse/pbp_2020.parquet",
       2022: "data/historical/nflverse/pbp_2022.parquet", 2024: "data/historical/nflverse/play_by_play_2024.parquet",
       2025: "fixtures/week8/phase_walk/src/pbp25.parquet",
       2026: "data/historical/nflverse/pbp_2026_w1_12_pulled_20261130T0230Z.parquet"}
COLS = ["game_id", "season", "week", "game_date", "home_team", "away_team", "posteam", "defteam", "play_type",
        "pass_attempt", "sack", "qb_spike", "complete_pass", "receiving_yards", "interception", "fumble_lost",
        "epa", "qb_dropback", "rush_attempt", "spread_line", "total_line", "temp", "wind", "roof", "receiver_player_id"]
# home stadium lat/lon (public), used only for great-circle travel distance and time-zone shift
STAD = {"ARI": (33.53, -112.26, -7), "ATL": (33.76, -84.40, -5), "BAL": (39.28, -76.62, -5), "BUF": (42.77, -78.79, -5),
        "CAR": (35.23, -80.85, -5), "CHI": (41.86, -87.62, -6), "CIN": (39.10, -84.52, -5), "CLE": (41.51, -81.70, -5),
        "DAL": (32.75, -97.09, -6), "DEN": (39.74, -105.02, -7), "DET": (42.34, -83.05, -5), "GB": (44.50, -88.06, -6),
        "HOU": (29.68, -95.41, -6), "IND": (39.76, -86.16, -5), "JAX": (30.32, -81.64, -5), "KC": (39.05, -94.48, -6),
        "LV": (36.09, -115.18, -8), "OAK": (37.75, -122.20, -8), "LAC": (33.95, -118.34, -8), "LA": (33.95, -118.34, -8),
        "MIA": (25.96, -80.24, -5), "MIN": (44.97, -93.26, -6), "NE": (42.09, -71.26, -5), "NO": (29.95, -90.08, -6),
        "NYG": (40.81, -74.07, -5), "NYJ": (40.81, -74.07, -5), "PHI": (39.90, -75.17, -5), "PIT": (40.45, -80.02, -5),
        "SF": (37.40, -121.97, -8), "SEA": (47.60, -122.33, -8), "TB": (27.98, -82.50, -5), "TEN": (36.17, -86.77, -6),
        "WAS": (38.91, -76.86, -5)}


def miles(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (a[0], a[1], b[0], b[1]))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 3959 * 2 * np.arcsin(np.sqrt(h))


def team_games() -> pd.DataFrame:
    games = pd.read_csv(os.path.join(REPO, "data/historical/nflverse/games.csv"))
    rest = games.set_index("game_id")[["away_rest", "home_rest", "location"]]
    out = []
    for season, rel in PBP.items():
        p = pd.read_parquet(os.path.join(REPO, rel), columns=COLS)
        p = p[p.season == season] if "season" in p else p
        p = p[p.posteam.notna() & p.play_type.isin(["pass", "run"])]
        tgt = (p.pass_attempt == 1) & (p.sack != 1) & (p.qb_spike != 1)
        p = p.assign(tgt=tgt.astype(int), comp=(tgt & (p.complete_pass == 1)).astype(int),
                     ryds=np.where(tgt, p.receiving_yards.fillna(0), 0),
                     to=((p.interception == 1) | (p.fumble_lost == 1)).astype(int),
                     dbk=(p.qb_dropback == 1).astype(int), rush=(p.rush_attempt == 1).astype(int))
        g = p.groupby(["game_id", "posteam"]).agg(
            season=("season", "first"), week=("week", "first"), date=("game_date", "first"), defteam=("defteam", "first"),
            home=("home_team", "first"), away=("away_team", "first"), spread=("spread_line", "first"),
            total=("total_line", "first"), temp=("temp", "first"), wind=("wind", "first"), roof=("roof", "first"),
            targets=("tgt", "sum"), comp=("comp", "sum"), rec_yds=("ryds", "sum"), to=("to", "sum"),
            dropbacks=("dbk", "sum"), plays=("tgt", "size"), epa=("epa", "mean")).reset_index()
        out.append(g)
    t = pd.concat(out, ignore_index=True)
    t = t.join(rest, on="game_id")
    is_home = t.posteam == t.home
    t["implied"] = t.total / 2 + np.where(is_home, t.spread, -t.spread) / 2     # nflverse spread_line = home margin
    t["rest"] = np.where(is_home, t.home_rest, t.away_rest)
    t["opp_rest"] = np.where(is_home, t.away_rest, t.home_rest)
    t["rest_diff"] = t.rest - t.opp_rest
    t["short_rest"] = (t.rest <= 5).astype(int)
    t["off_bye"] = (t.rest >= 12).astype(int)
    host = np.where(is_home, t.posteam, t.home)
    t["travel_mi"] = [0.0 if (h or loc == "Neutral") else miles(STAD.get(tm, (0, 0)), STAD.get(hs, (0, 0)))
                      for tm, hs, h, loc in zip(t.posteam, host, is_home, t.location)]
    t.loc[t.location == "Neutral", "travel_mi"] = np.nan
    t["tz_east"] = [max(0, STAD.get(hs, (0, 0, 0))[2] - STAD.get(tm, (0, 0, 0))[2]) if not h else 0
                    for tm, hs, h in zip(t.posteam, host, is_home)]
    t["travel_1500"] = (t.travel_mi >= 1500).astype(float)
    outdoor = t.roof.isin(["outdoors", "open"])
    t["wind15"] = np.where(outdoor & t.wind.notna(), (t.wind >= 15).astype(float), np.where(outdoor, np.nan, 0.0))
    t["cold32"] = np.where(outdoor & t.temp.notna(), (t.temp <= 32).astype(float), np.where(outdoor, np.nan, 0.0))
    t["catch_rate"] = t.comp / t.targets.clip(lower=1)
    t = t.sort_values(["season", "date", "game_id"]).reset_index(drop=True)
    # season-to-date (strictly prior games) team offense and opponent defense
    for side, key, cols in (("off", "posteam", ["targets", "comp", "rec_yds", "to", "epa", "dropbacks"]),
                            ("def", "defteam", ["targets", "comp", "rec_yds", "to", "epa", "dropbacks"])):
        grp = t.groupby(["season", key])
        for c in cols:
            t[f"{side}_std_{c}"] = grp[c].transform(lambda s: s.shift().expanding().mean())
            t[f"{side}_l3_{c}"] = grp[c].transform(lambda s: s.shift().rolling(3, min_periods=1).mean())
            t[f"{side}_l5_{c}"] = grp[c].transform(lambda s: s.shift().rolling(5, min_periods=1).mean())
        t[f"{side}_n"] = grp.cumcount()
    return t


def ols(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def loso(t, y, base, extra):
    """Leave-one-season-out MAE: base vs base+extra, plus pooled coefficient with game-cluster bootstrap CI."""
    d = t.dropna(subset=[y] + base + extra)
    def design(df, cols):
        return np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in cols])
    err_b, err_e = [], []
    for s in sorted(d.season.unique()):
        tr, te = d[d.season != s], d[d.season == s]
        for cols, err in ((base, err_b), (base + extra, err_e)):
            b = ols(design(tr, cols), tr[y].to_numpy(float))
            err.append(np.abs(design(te, cols) @ b - te[y].to_numpy(float)))
    eb, ee = np.concatenate(err_b), np.concatenate(err_e)
    coef = ols(design(d, base + extra), d[y].to_numpy(float))
    rng = np.random.default_rng(7)
    gids = d.game_id.unique()
    idx = {g: np.flatnonzero(d.game_id.to_numpy() == g) for g in gids}
    bs = []
    for _ in range(300):
        pick = np.concatenate([idx[g] for g in rng.choice(gids, len(gids))])
        bs.append(ols(design(d.iloc[pick], base + extra), d[y].to_numpy(float)[pick]))
    bs = np.array(bs)
    k = len(base) + 1
    diff = ee - eb
    bd = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(500)]
    return {"n": int(len(d)), "outcome": y, "factors": {c: {"coef": round(float(coef[k + i]), 3),
            "ci90": [round(float(v), 3) for v in np.quantile(bs[:, k + i], [.05, .95])]} for i, c in enumerate(extra)},
            "oos_mae_base": round(float(eb.mean()), 3), "oos_mae_with": round(float(ee.mean()), 3),
            "oos_mae_change_ci90": [round(float(v), 4) for v in np.quantile(bd, [.05, .95])]}


def regression_to_mean(t):
    """How much of season-to-date / last-3 / last-5 form carries into the next game (after the market)?
    Fit y_next = a + b_mkt*implied + w * (form - league mean); w is the fraction of form that persists."""
    res = {}
    for side, c in (("off", "targets"), ("off", "epa"), ("off", "to"), ("def", "targets"), ("def", "epa"), ("def", "to")):
        y = c
        lm = t.groupby("season")[c].transform("mean")
        out = {}
        for w in ("std", "l5", "l3"):
            f = f"{side}_{w}_{c}"
            d = t[(t[f"{side}_n"] >= 3)].dropna(subset=[f, y, "implied"]).copy()
            d["dev"] = d[f] - lm.loc[d.index]
            X = np.column_stack([np.ones(len(d)), d.implied, d.dev])
            b = ols(X, d[y].to_numpy(float))
            out[w] = {"persist_fraction": round(float(b[2]), 3), "n": int(len(d))}
        res[f"{side}_{c}"] = out
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--table")
    a = ap.parse_args(argv)
    t = team_games()
    if a.table:
        t.to_parquet(a.table)
    base = ["implied", "spread_abs"]
    t["spread_abs"] = np.where(t.posteam == t.home, t.spread, -t.spread)      # + = this team favored
    base = ["implied", "spread_abs", "off_std_targets", "def_std_targets"]
    t2 = t[(t.off_n >= 3) & (t.def_n >= 3)]
    tests = {}
    for y in ("targets", "catch_rate", "rec_yds", "to"):
        tests[y] = {
            "weather_wind15_cold32": loso(t2, y, base, ["wind15", "cold32"]),
            "rest_short_bye_diff": loso(t2, y, base, ["short_rest", "off_bye", "rest_diff"]),
            "travel_miles_tz": loso(t2, y, base, ["travel_1500", "tz_east"]),
            "opp_defense_takeaways_std": loso(t2, y, base, ["def_std_to"]),
        }
    doc = {"what": "LOSO test of environment/defense factors beyond market + season-to-date volume",
           "seasons": sorted(map(int, t.season.unique())), "team_games": int(len(t)),
           "weather_rows_outdoor_with_wind": int((t.wind15.notna() & t.roof.isin(["outdoors", "open"])).sum()),
           "tests": tests, "regression_to_mean": regression_to_mean(t)}
    json.dump(doc, open(a.out, "w"), indent=1)
    print(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
