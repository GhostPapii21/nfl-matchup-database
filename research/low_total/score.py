"""Score the runs of `model_test`: where does the model still miss, and do simple fixes help? (H39, H43, H44)

    python -m research.low_total.score with.pkl without.pkl

Fixes are set beforehand, not fitted here: the rain cuts used by hand on December 24, and +9% carries and rushing yards
at a total of 37 or less (the 2018 to 2022 effect after allowing for the total and the spread). Intervals resample games.
"""
import sys
import numpy as np, pandas as pd
from research.low_total.team_test import table

RAIN = {"pass_yds": .87, "rec_yds": .87, "receptions": .90, "targets": .96, "pass_att": .96}
LOW = {"carries": 1.09, "rush_yds": 1.09}
RNG = np.random.default_rng(1)


def boot(d, num, den, n=2000):
    s = d.groupby("game_id")[[num, den]].sum().to_numpy(float)
    b = s[RNG.integers(0, len(s), (n, len(s)))].sum(1)
    return 100 * (s[:, 0].sum() / s[:, 1].sum() - 1), *(100 * (np.quantile(b[:, 0] / b[:, 1], [.025, .975]) - 1))


def show(name, d, num, den):
    print(f"    {name:34s} games {d.game_id.nunique():3d} rows {len(d):5d}  {'%+.1f%% (%+.1f to %+.1f)' % boot(d, num, den)}")


def main(a, b):
    w, o = pd.read_pickle(a), pd.read_pickle(b)
    rain = table().drop_duplicates("game_id").set_index("game_id").rain
    w = w.merge(o[["game_id", "player_id", "market", "mean", "q50"]], on=["game_id", "player_id", "market"], suffixes=("", "_no"))
    w["rain"] = w.game_id.map(rain)
    w = w.dropna(subset=["rain"]); w["rain"] = w.rain.astype(bool)
    w["low"] = w.total <= 37
    print("2024 to 2026, each team's seventh game on; low-total games", w[w.low].game_id.nunique(), "rain games", w[w.rain].game_id.nunique())
    fr = w.market.map(RAIN).fillna(1).where(w.rain, 1); fl = w.market.map(LOW).fillna(1).where(w.low, 1)
    w["e"], w["e_no"] = (w.actual - w.q50).abs(), (w.actual - w.q50_no).abs()
    w["e_rain"], w["e_low"] = (w.actual - w.q50 * fr).abs(), (w.actual - w.q50 * fl).abs()
    for m in ("pass_att", "pass_yds", "targets", "receptions", "rec_yds", "carries", "rush_yds"):
        d = w[w.market == m]; print(m)
        print("  actual against the forecast average (plus means we were too low)")
        for n, z in (("total over 40", d[d.total > 40]), ("total 37 or less, model sees total", d[d.low]), ("rain, model sees total", d[d.rain]), ("rain, total over 37", d[d.rain & ~d.low])):
            show(n, z, "actual", "mean")
        show("total 37 or less, total hidden", d[d.low], "actual", "mean_no")
        print("  average miss (minus is better)")
        show("seeing the total, low games", d[d.low], "e", "e_no"); show("seeing the total, all games", d, "e", "e_no")
        if m in RAIN: show("hand rain cut, rain games", d[d.rain], "e_rain", "e")
        if m in LOW: show("+9% at 37 or less", d[d.low], "e_low", "e")
    for y in (2024, 2025, 2026):
        for m in ("pass_yds", "receptions", "rec_yds", "carries", "rush_yds"):
            d = w[(w.market == m) & (w.season == y)]
            print(y, m); show("low, bias", d[d.low], "actual", "mean"); show("rain, bias", d[d.rain], "actual", "mean")
            if m in RAIN: show("hand rain cut, rain games", d[d.rain], "e_rain", "e")
            if m in LOW: show("+9% at 37 or less", d[d.low], "e_low", "e")
            show("seeing the total, all games", d, "e", "e_no")


if __name__ == "__main__":
    main(*sys.argv[1:3])
