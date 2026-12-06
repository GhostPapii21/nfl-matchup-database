"""Rough 2+ touchdown reads (rush + receiving TDs) from 2026 play-by-play, scaled by today's Pinnacle implied team total.

Two versions bracket the answer because neither is calibrated:
  * raw: lambda = (TDs + 0.5) / (games + 2) x (implied total today / player's average implied total)
  * shrunk: lambda = (TDs + 14 x 0.25) / (games + 14) x same ratio x 1.15 (fit on 2026 wk5-8)
Walk-forward 2026 wk5-12: raw over-predicts 2+ TDs at the top (pred 24% -> 17%, 34% -> 26%); shrunk, held out wk9-12,
under-predicts the top bucket (14% -> 23%, n=56). Truth sits between. sim_v7's own TD markets fail its calibration
gate, so it is not used. No soft-book TD prices are saved, so compare the fair odds here to the app.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PBP = max((ROOT / "data" / "historical" / "nflverse").glob("pbp_2026_w1_*_pulled_*.parquet"),
          key=lambda f: (int(f.name.split("_w1_")[1].split("_")[0]), f.name))     # latest week, then latest pull


def season_rows() -> pd.DataFrame:
    p = pd.read_parquet(PBP, columns=["game_id", "posteam", "home_team", "total_line", "spread_line", "rusher_player_id",
                                      "rusher_player_name", "receiver_player_id", "receiver_player_name", "rush_attempt",
                                      "pass_attempt", "rush_touchdown", "pass_touchdown", "td_player_id"])
    p["itt"] = p.total_line / 2 + (p.posteam == p.home_team).map({True: 1, False: -1}) * p.spread_line / 2
    a = pd.concat([p[p.rush_attempt == 1][["game_id", "posteam", "itt", "rusher_player_id", "rusher_player_name"]]
                   .set_axis(["game_id", "team", "itt", "pid", "name"], axis=1),
                   p[p.pass_attempt == 1][["game_id", "posteam", "itt", "receiver_player_id", "receiver_player_name"]]
                   .set_axis(["game_id", "team", "itt", "pid", "name"], axis=1)]).dropna(subset=["pid"])
    pg = a.groupby(["game_id", "pid"]).agg(name=("name", "first"), team=("team", "first"), itt=("itt", "first")).reset_index()
    td = (p[(p.rush_touchdown == 1) | (p.pass_touchdown == 1)].dropna(subset=["td_player_id"])
          .groupby(["game_id", "td_player_id"]).size().rename("td").reset_index().rename(columns={"td_player_id": "pid"}))
    pg = pg.merge(td, on=["game_id", "pid"], how="left").fillna({"td": 0})
    return pg.groupby("pid").agg(name=("name", "first"), team=("team", "last"), g=("td", "size"), tds=("td", "sum"),
                                 itt=("itt", "mean")).reset_index()


def p_ge(lam: float, k: int) -> float:
    return 1 - sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k))


def fair_american(p: float) -> str:
    return f"+{round(100 * (1 - p) / p)}" if p < 0.5 else f"-{round(100 * p / (1 - p))}"


def reads(players: dict[str, float]) -> pd.DataFrame:
    """players: {nflverse short name (e.g. 'J.Gibbs'): today's implied team total}."""
    s = season_rows()
    rows = []
    for name, itt in players.items():
        r = s[s.name == name]
        if r.empty:
            continue
        r = r.iloc[0]
        ratio = itt / r.itt
        raw = (r.tds + 0.5) / (r.g + 2) * ratio
        shr = (r.tds + 14 * 0.25) / (r.g + 14) * ratio * 1.15
        rows.append(dict(player=name, team=r.team, games=int(r.g), tds=int(r.tds), implied_total_today=round(itt, 1),
                         p1_low=p_ge(shr, 1), p1_high=p_ge(raw, 1), p2_low=p_ge(shr, 2), p2_high=p_ge(raw, 2)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    args = dict(a.split("=") for a in sys.argv[1:]) or {"J.Gibbs": "30.25", "C.McCaffrey": "27.5"}
    d = reads({k: float(v) for k, v in args.items()})
    for r in d.itertuples():
        print(f"{r.player} ({r.team}) {r.tds} TDs in {r.games} g, implied total {r.implied_total_today}: "
              f"1+ {r.p1_low:.0%}-{r.p1_high:.0%}, 2+ {r.p2_low:.0%}-{r.p2_high:.0%} "
              f"(fair {fair_american(r.p2_high)} to {fair_american(r.p2_low)})")
