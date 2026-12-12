"""Which FanDuel alt rungs and TD markets are taxed hardest? 2026 wk6-13 ladders, last pre-kick snapshot.

python research/breakout_triggers_2026-12-07/ladder_pricing.py --data /tmp/bt --out /tmp/bt/out

For every alt over rung we know the price and (from the pbp) the result. Rungs are grouped by distance from the
player's main line. "Tax" = price-implied probability minus actual hit rate: positive means the rung is overpriced
(bad for the bettor). Anytime TD (wk13 only on FanDuel) is graded the same way from the pbp's TD scorer.
Nothing here uses a model: it maps where slip legs are cheap or expensive.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import MKT, glob, norm  # noqa: E402
from markets import payout, wilson  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    r = pd.read_parquet(f"{a.out}/rows.parquet")
    r = r[r.season == 2026][["game_id", "market", "player", "line", "actual", "pos", "week"]]
    q = pd.read_csv(f"{a.data}/quotes_props.csv.gz")
    q = q[(q.book == "fanduel") & q.pregame & (q.season == 2026)]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    alt = q[q.alt & (q.selection == "over") & q.market.isin(MKT)]
    alt = alt.sort_values("snapshot_utc").groupby(["game_id", "market", "player", "line"]).tail(1)
    d = alt.merge(r.rename(columns={"line": "main"}), on=["game_id", "market", "player"], how="inner")
    d["off"] = d.line - d.main
    rec = d.market == "player_receptions"
    d["bucket"] = np.where(rec, pd.cut(d.off, [-99, -1.5, -.5, .5, 1.5, 99], labels=["-2 or less", "-1", "main", "+1", "+2 or more"]).astype(str),
                           pd.cut(d.off, [-999, -25, -15, -5, 5, 15, 25, 45, 999],
                                  labels=["-25 or less", "-15..-25", "-5..-15", "main±5", "+5..+15", "+15..+25", "+25..+45", "+45 or more"]).astype(str))
    d["hit"] = (d.actual > d.line).astype(int)
    d["implied"] = 1 / (1 + payout(d.american))
    d["ret"] = np.where(d.hit == 1, payout(d.american), -1.0)
    out = []
    for (m, b), g in d.groupby(["market", "bucket"]):
        lo, hi = wilson(g.hit.sum(), len(g))
        out.append({"market": m.replace("player_", ""), "rung": b, "n": len(g), "games": g.game_id.nunique(),
                    "implied": g.implied.mean(), "hit": g.hit.mean(), "hit_lo": lo, "hit_hi": hi,
                    "tax_pts": 100 * (g.implied.mean() - g.hit.mean()), "roi": g.ret.mean()})
    t = pd.DataFrame(out)
    # anytime TD (FanDuel, wk13 games with a pbp log)
    td = q[(q.market == "player_anytime_td") & ~q.alt & (q.line.fillna(.5) <= .5)]
    td = td.sort_values("snapshot_utc").groupby(["game_id", "player"]).tail(1)
    pg = pd.read_parquet(f"{a.out}/player_games.parquet")
    pg = pg[pg.season == 2026]
    pg["tds"] = pg.rec_td + pg.rush_td
    pg["nkey"] = pg.name.map(norm)
    td["nkey"] = td.player.map(norm)
    td = td.merge(pg[["game_id", "nkey", "tds", "pos"]], on=["game_id", "nkey"], how="inner")
    td["hit"] = (td.tds >= 1).astype(int)
    td["implied"] = 1 / (1 + payout(td.american))
    td["ret"] = np.where(td.hit == 1, payout(td.american), -1.0)
    for (pos), g in td.groupby("pos"):
        lo, hi = wilson(g.hit.sum(), len(g))
        t.loc[len(t)] = {"market": "anytime_td", "rung": pos, "n": len(g), "games": g.game_id.nunique(), "implied": g.implied.mean(),
                         "hit": g.hit.mean(), "hit_lo": lo, "hit_hi": hi, "tax_pts": 100 * (g.implied.mean() - g.hit.mean()),
                         "roi": g.ret.mean()}
    t.to_csv(f"{a.out}/ladder_pricing.csv", index=False)
    td.to_csv(f"{a.out}/anytime_td_wk13.csv", index=False)
    pd.set_option("display.width", 200)
    print(t.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
