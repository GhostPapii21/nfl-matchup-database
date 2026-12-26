"""Checks prompted by the first half of HOU at PHI, week 16 2026 (H39 to H42 in HYPOTHESES.md).

    python -m research.live.halftime_checks

Regular season 2023 to 2026 week 15. Every average uses earlier games of the same season only.
The questions were chosen after seeing that half, so the answers are leads to test on later weeks.
"""
import numpy as np, pandas as pd
from engines.intelligence import history as H


def rep(name, s):
    print(f"{name}: n {len(s)}, mean {s.mean():.2f} +/- {1.96 * s.std() / np.sqrt(len(s)):.2f}")


def prior(g, f=lambda s: s.shift().expanding().mean()):
    return g.transform(f)


def main():
    p = H.load().plays
    p = p[(p.season_type == "REG") & ~((p.season == 2026) & (p.week >= 16))]
    a = p[(p.pass_attempt == 1) & (p.sack != 1) & p.posteam.notna()]
    a = a.assign(h1=(a.qtr <= 2) * a.yards_gained, h2=(a.qtr > 2) * a.yards_gained, t1=(a.qtr <= 2) * 1)
    k = ["season", "week", "game_id", "posteam", "defteam"]
    agg = dict(n=("yards_gained", "size"), y=("yards_gained", "sum"), h1=("h1", "sum"), h2=("h2", "sum"), t1=("t1", "sum"))

    t = a.groupby(k).agg(**agg).reset_index().sort_values(["posteam", "season", "week"])
    g = t.groupby(["posteam", "season"])
    t["games"], t["avg_y"], t["avg_n"] = g.cumcount(), prior(g.y), prior(g.n)
    cum = lambda s: s.shift().expanding().sum()
    t["ypa"] = prior(g.y, cum) / prior(g.n, cum)
    t["last2"] = (g.y.shift(1) + g.y.shift(2)) / (g.n.shift(1) + g.n.shift(2))
    t = t[t.games >= 6].merge(pd.read_parquet("pregame/.cache/games.parquet")[["game_id", "total_line"]], on="game_id")
    t["dy"], t["dn"] = t.y - t.avg_y, t.n - t.avg_n
    for lo, hi in ((0, 37), (37, 41), (41, 46), (46, 99)):
        z = t[(t.total_line > lo) & (t.total_line <= hi)]
        rep(f"H39 total {lo}-{hi}, pass yards against own average", z.dy); rep("    attempts", z.dn)
    rep("H41 last two games 5.5 or less a throw, season 6.5 or more, pass yards", t[(t.last2 <= 5.5) & (t.ypa >= 6.5)].dy)
    print("H42 team with 60 or fewer first-half pass yards: second half", round(t[t.h1 <= 60].h2.mean(), 1), "all", round(t.h2.mean(), 1))

    r = a[a.receiver_player_id.notna()]
    w = r.groupby(k + ["receiver_player_id"]).agg(**agg).reset_index().sort_values(["receiver_player_id", "season", "week"])
    g = w.groupby(["receiver_player_id", "season"])
    w["games"], w["avg_y"], w["avg_n"], w["avg_h2"] = g.cumcount(), prior(g.y), prior(g.n), prior(g.h2)
    d = w.groupby(["season", "week", "defteam"]).y.sum().reset_index().sort_values(["defteam", "season", "week"])
    d["allowed"] = prior(d.groupby(["defteam", "season"]).y)
    d["rank"] = d.groupby(["season", "week"]).allowed.rank(pct=True)
    lead = w[(w.avg_y >= 50) & (w.avg_n >= 6.5) & (w.games >= 5)].merge(d[["season", "week", "defteam", "rank"]], on=["season", "week", "defteam"])
    for n, x in (("all", lead), ("worst fifth", lead[lead["rank"] > .8]), ("best fifth", lead[lead["rank"] <= .2])):
        rep(f"H40 lead receiver, pass defense {n}, yards against own average", x.y - x.avg_y)
        print(f"    under 20 yards {(x.y < 20).mean():.3f}, 80 or more {(x.y >= 80).mean():.3f}")
    x = lead[lead.h1 <= 10]
    print(f"H42 lead receiver with 10 or fewer at half: n {len(x)}, second half {x.h2.mean():.1f} (median {x.h2.median():.0f}), "
          f"own usual {x.avg_h2.mean():.1f}, 25 or more {(x.h2 >= 25).mean():.2f}")


if __name__ == "__main__":
    main()
