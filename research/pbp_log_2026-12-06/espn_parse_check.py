"""How close is the same-night ESPN play log to nflverse? Re-parse ESPN for games nflverse already has and compare
player targets, receiving yards, carries and rushing yards (players with 3+ touches/targets).

    python research/pbp_log_2026-12-06/espn_parse_check.py --weeks 11 12
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from postgame_review import pbp_log as L  # noqa: E402


def box(p):
    p = p[p.play_type.isin(["pass", "run"]) & (p.two_point_attempt.fillna(0) == 0)]
    t = p[(p.pass_attempt == 1) & (p.sack == 0) & p.receiver_player_id.notna()].copy()
    t["ry"] = t.yards_gained * t.complete_pass
    a = t.groupby("receiver_player_id").agg(tg=("play_id", "size"), ry=("ry", "sum"))
    b = p[(p.rush_attempt == 1) & p.rusher_player_id.notna()].groupby("rusher_player_id").agg(car=("play_id", "size"), uy=("yards_gained", "sum"))
    return a.join(b, how="outer").fillna(0)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--weeks", type=int, nargs="+", default=[11, 12]); ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args()
    g = L.games(); g = g[(g.season == a.season) & g.week.isin(a.weeks) & (g.game_type == "REG")]
    idmap = L._name_map(a.season); rows = []
    for r in g.itertuples():
        f = L.LOG / str(a.season) / f"wk{int(r.week):02d}" / f"{r.game_id}.nflverse.parquet"
        if not f.exists():
            continue
        js = json.loads(L._get(L.ESPN_SUMMARY.format(eid=int(r.espn))))
        e = L.parse_espn(js, r.game_id, a.season, int(r.week), r.home_team, r.away_team, idmap)
        j = box(pd.read_parquet(f)).join(box(e), rsuffix="_e", how="outer").fillna(0)
        j = j[(j.tg + j.car) >= 3]
        rows.append(dict(game=r.game_id, players=len(j), targets_exact=(j.tg == j.tg_e).mean(), targets_within1=((j.tg - j.tg_e).abs() <= 1).mean(),
                         rec_yds_exact=(j.ry == j.ry_e).mean(), rec_yds_absdiff=(j.ry - j.ry_e).abs().mean(),
                         carries_exact=(j.car == j.car_e).mean(), rush_yds_exact=(j.uy == j.uy_e).mean(), rush_yds_absdiff=(j.uy - j.uy_e).abs().mean()))
    d = pd.DataFrame(rows)
    print(f"{len(d)} games, {int(d.players.sum())} player-games"); print(d.mean(numeric_only=True).drop("players").round(3).to_string())
    return d


if __name__ == "__main__":
    main()
