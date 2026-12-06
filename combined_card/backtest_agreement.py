"""Do scanner flags win more when our player models agree with the flagged side?

  python -m combined_card.backtest_agreement [--replay market_scanner/out/replay_bets.csv]
                                             [--legs <parlay-reads legs_scored.csv>]

Joins graded scanner replay flags (rec/rush yards; receptions have no saved past engine read) to the walk-forward
mc+spatial blend P(over rung) from the parlay-reads backtest (FanDuel ladder rungs wk8-12), interpolated to the flag's
line inside the ladder range. Same AGREE/DISAGREE cutoffs as combined_card.build. ROI CIs are per-bet normal; the
agree-minus-disagree CI is a game-cluster bootstrap.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from combined_card.build import AGREE, DISAGREE
from market_scanner.scan import norm_player

ROOT = Path(__file__).resolve().parents[1]
MK = {"player_receiving_yards": "rec_yds", "player_rushing_yards": "rush_yds"}


def join(replay: pd.DataFrame, legs: pd.DataFrame) -> pd.DataFrame:
    legs = legs.copy()
    legs["pkey"] = legs.player.map(norm_player)
    grp = {k: g.drop_duplicates("rung").sort_values("rung") for k, g in legs.groupby(["game_id", "pkey", "mk"])}
    x = replay.copy()
    x["mk"] = x.market.map(MK)
    x = x.dropna(subset=["mk"])

    def pm(r):
        g = grp.get((r.game_id, r.pkey, r.mk))
        if g is None or r.line < g.rung.min() or r.line > g.rung.max():
            return np.nan
        return float(np.interp(r.line, g.rung, g.p_model))

    x["p_model_over"] = x.apply(pm, axis=1)
    x = x[x.p_model_over.notna() & x.result.isin(["win", "lose"])].copy()
    x["p_side"] = np.where(x.selection == "over", x.p_model_over, 1 - x.p_model_over)
    x["read"] = np.select([x.p_side >= AGREE, x.p_side <= DISAGREE], ["AGREE", "DISAGREE"], "NO READ")
    return x


def summary(g: pd.DataFrame) -> dict:
    n = len(g)
    roi = g.profit.mean()
    se = g.profit.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan")
    return dict(n=n, games=int(g.game_id.nunique()), win=round((g.result == "win").mean(), 3),
                roi=round(roi, 3), ci=[round(roi - 1.96 * se, 3), round(roi + 1.96 * se, 3)],
                model_p_side=round(g.p_side.mean(), 3), pinnacle_fair=round(g.p_win.mean(), 3))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", default=str(ROOT / "market_scanner" / "out" / "replay_bets.csv"))
    ap.add_argument("--legs", default="/mnt/project-files/parlay-reads-2026-12-05/legs_scored.csv")
    ap.add_argument("--out", default=str(ROOT / "combined_card" / "out" / "agreement_backtest.json"))
    a = ap.parse_args(argv)
    x = join(pd.read_csv(a.replay), pd.read_csv(a.legs))
    res = {"flags_joined": len(x), "weeks": sorted(x.game_id.str[5:7].unique().tolist()),
           "by_read": {k: summary(g) for k, g in x.groupby("read")},
           "by_read_side": {f"{k[0]} {k[1]}": summary(g) for k, g in x.groupby(["read", "selection"])}}
    rng = np.random.default_rng(0)
    games = x.game_id.unique()
    by = {g: d for g, d in x.groupby("game_id")}
    diffs = []
    for _ in range(3000):
        b = pd.concat([by[g] for g in rng.choice(games, len(games))])
        diffs.append(b[b.read == "AGREE"].profit.mean() - b[b.read == "DISAGREE"].profit.mean())
    res["agree_minus_disagree_roi"] = dict(mean=round(float(np.nanmean(diffs)), 3),
                                           ci=[round(float(v), 3) for v in np.nanpercentile(diffs, [2.5, 97.5])])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
