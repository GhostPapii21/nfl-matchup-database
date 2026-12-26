"""Do teams throw less and run more when the game total is very low, or when it rains? (H39, H43)

    python -m research.low_total.team_test

The idea came from 2023 to 2026, so 2018 to 2022 is the fresh check. Each team is compared with its own average from
earlier games of the same season (six or more). Intervals resample whole games. The total is a closing price: it can
only inform a forecast made after prices are seen.
"""
import glob
import numpy as np, pandas as pd
from research.weather.fit_rain_effects import rain_tier

N = "data/historical/nflverse/"
COLS = ["game_id", "season", "week", "season_type", "posteam", "home_team", "roof", "wind", "weather", "pass_attempt", "sack", "rush_attempt", "qb_kneel",
        "yards_gained", "passer_player_id", "two_point_attempt", "game_seconds_remaining"]
FILES = {y: N + f"pbp_{y}.parquet" for y in (2018, 2019, 2020, 2021, 2022, 2023, 2025)} | {2024: N + "play_by_play_2024.parquet", 2026: N + "pbp_2026_w1_15_pulled_20261222T1406ET.parquet"}
OUT = ["att", "pass", "car", "rush", "ypc"]


def table():
    p = pd.concat([pd.read_parquet(f, columns=COLS) for f in FILES.values()], ignore_index=True)
    p = p[(p.season_type == "REG") & p.posteam.notna() & (p.two_point_attempt.fillna(0) != 1)]
    a = (p.pass_attempt == 1) & (p.sack != 1)
    r = (p.rush_attempt == 1) & (p.qb_kneel != 1)
    p = p.assign(att=a * 1, car=r * 1, **{"pass": p.yards_gained.fillna(0) * a, "rush": p.yards_gained.fillna(0) * r})
    k = ["game_id", "season", "week", "posteam"]
    t = p.groupby(k)[["att", "pass", "car", "rush"]].sum().reset_index()
    w = p.drop_duplicates("game_id").set_index("game_id")
    out = w.roof.isin(["outdoors", "open"])
    t["rain"] = t.game_id.map({g: bool(o) and rain_tier(x, v) in ("light", "rain", "heavy") for g, o, x, v in zip(w.index, out, w.weather, w.wind)})
    q = p[p.passer_player_id.notna()].sort_values("game_seconds_remaining", ascending=False).drop_duplicates(["game_id", "posteam"])
    t = t.merge(q[["game_id", "posteam", "passer_player_id"]], on=["game_id", "posteam"], how="left")
    g = pd.read_csv(N + "games.csv", usecols=["game_id", "total_line", "spread_line", "home_team"], low_memory=False)
    late = sorted(glob.glob(N + "games_2026_pulled_*.csv"))[-1]
    g = pd.concat([pd.read_csv(late, usecols=g.columns), g]).drop_duplicates("game_id")
    t = t.merge(g, on="game_id").dropna(subset=["total_line"])
    t["fav"] = np.where(t.posteam == t.home_team, t.spread_line, -t.spread_line)
    t = t.sort_values(["posteam", "season", "week"]).reset_index(drop=True)
    t["ypc"] = t.rush / t.car.clip(lower=1)
    b = t.groupby(["posteam", "season"])
    t["n"] = b.cumcount()
    t["newqb"] = (t.passer_player_id != b.passer_player_id.shift(1)) * 1.0
    for c in OUT + ["total_line", "fav"]:
        t["d_" + c] = t[c] - b[c].transform(lambda s: s.shift().expanding().mean())
    return t[t.n >= 6]


def ci(x, col, boot=2000):
    s = x.groupby("game_id")[col].agg(["sum", "size"]).to_numpy(float)
    i = np.random.default_rng(1).integers(0, len(s), (boot, len(s)))
    b = s[i].sum(1)
    return x[col].mean(), *np.quantile(b[:, 0] / b[:, 1], [.025, .975])


def main():
    t = table()
    for era, x in (("2018-2022 (fresh)", t[t.season <= 2022]), ("2023-2026 (where the idea came from)", t[t.season >= 2023])):
        print("\n" + era, "team games", len(x))
        for name, z in (("all", x), ("total 37 or less", x[x.total_line <= 37]), ("total 37.5 to 40", x[(x.total_line > 37) & (x.total_line <= 40)]),
                        ("rain", x[x.rain]), ("rain, total over 40", x[x.rain & (x.total_line > 40)]), ("rain, total 40 or less", x[x.rain & (x.total_line <= 40)])):
            print(f"  {name:24s} n {len(z):4d} " + " | ".join("{} {:+.1f} ({:+.1f} to {:+.1f})".format(c, *ci(z, "d_" + c)) if len(z) > 10 else c for c in OUT))
        a = np.c_[np.ones(len(x)), (x.total_line <= 37), x.d_total_line, x.fav, x.rain, x.newqb].astype(float)
        print("  together: total 37 or less | each point of total against its own average | each point favored | rain | new quarterback")
        for c in OUT[:4]:
            y = x["d_" + c].to_numpy(); inv = np.linalg.inv(a.T @ a); w = inv @ a.T @ y; e = y - a @ w
            u = pd.DataFrame(a * e[:, None]).groupby(x.game_id.to_numpy()).sum().to_numpy()
            se = np.sqrt(np.diag(inv @ (u.T @ u) @ inv))
            print(f"    {c:5s} " + " | ".join(f"{v:+.2f} +/-{1.96 * s:.2f}" for v, s in zip(w[1:], se[1:])))


if __name__ == "__main__":
    main()
