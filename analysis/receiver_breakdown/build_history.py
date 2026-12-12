"""Build the frozen 2023-25 receiver route-tree + coverage-split table (history_route_coverage_2023_25.csv).

2026 has no public play-level route / coverage data, so the player-side route tree and man/zone and one-high/
two-high splits come from these completed seasons (no 2026 leakage possible). Sources:
  data/historical/nflverse/charting/participation_{2023,2024,2025}.parquet  (route, defense_man_zone_type,
      defense_coverage_type; FTN charting via nflverse, CC-BY-SA)
  nflverse play_by_play_{season}.parquet (receiver_player_id, receiving yards), joined on (game_id, play_id).
`route` is charted for the TARGETED receiver only, so the route tree is a targeted-route mix, not routes run.
One-high = COVER_0/1/3; two-high = COVER_2/4/6/2_MAN (COVER_9, COMBO, BLOWN, blank = unclassified).

    python -m analysis.receiver_breakdown.build_history --pbp-dir /path/with/play_by_play_YYYY.parquet
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "history_route_coverage_2023_25.csv"
SEASONS = (2023, 2024, 2025)
ONE_HIGH = {"COVER_0", "COVER_1", "COVER_3"}
TWO_HIGH = {"COVER_2", "COVER_4", "COVER_6", "2_MAN"}


def targets(season: int, pbp_dir: Path) -> pd.DataFrame:
    part = pd.read_parquet(ROOT / f"data/historical/nflverse/charting/participation_{season}.parquet",
                           columns=["nflverse_game_id", "play_id", "route", "defense_man_zone_type", "defense_coverage_type"])
    p = pd.read_parquet(pbp_dir / f"play_by_play_{season}.parquet",
                        columns=["game_id", "play_id", "season_type", "posteam", "pass_attempt", "sack", "receiver_player_id",
                                 "receiver_player_name", "receiving_yards", "complete_pass"])
    p = p[(p.season_type == "REG") & (p.pass_attempt == 1) & (p.sack != 1) & p.receiver_player_id.notna()]
    t = p.merge(part, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "play_id"], how="inner")
    for c in ("route", "defense_man_zone_type", "defense_coverage_type"):
        t[c] = t[c].replace("", pd.NA)
    t["yds"] = t.receiving_yards.fillna(0)
    t["man"] = t.defense_man_zone_type.map({"MAN_COVERAGE": "man", "ZONE_COVERAGE": "zone"})
    t["shell"] = t.defense_coverage_type.map(lambda c: "one_high" if c in ONE_HIGH else ("two_high" if c in TWO_HIGH else pd.NA))
    t["season"] = season
    return t


def build(pbp_dir: Path) -> pd.DataFrame:
    t = pd.concat([targets(s, pbp_dir) for s in SEASONS], ignore_index=True)
    # team targets by coverage class within the games the player was targeted (for target share vs coverage)
    team = {k: t[t[k].notna()].groupby(["game_id", "posteam", k]).size() for k in ("man", "shell")}
    rows = []
    for pid, d in t.groupby("receiver_player_id"):
        r = dict(gsis_id=pid, player=d.receiver_player_name.mode().iloc[0], seasons=",".join(str(s) for s in sorted(d.season.unique())),
                 last_team=d.sort_values(["season", "game_id"]).posteam.iloc[-1], n_targets=len(d), ypt_all=round(d.yds.mean(), 2))
        rt = d.route.dropna()
        r["n_routes_charted"] = len(rt)
        r["route_tree_targeted"] = "; ".join(f"{k} {v:.0%}" for k, v in rt.value_counts(normalize=True).head(6).items()) if len(rt) else None
        games = d[["game_id", "posteam"]].drop_duplicates()
        for k, labels in (("man", ("man", "zone")), ("shell", ("one_high", "two_high"))):
            tt = team[k].reset_index(name="n").merge(games, on=["game_id", "posteam"])
            for lab in labels:
                x = d[d[k] == lab]
                den = int(tt[tt[k] == lab].n.sum())
                r[f"n_tgt_vs_{lab}"] = len(x)
                r[f"ypt_vs_{lab}"] = round(x.yds.mean(), 2) if len(x) else None
                r[f"tgt_share_vs_{lab}"] = round(len(x) / den, 3) if den else None
        rows.append(r)
    df = pd.DataFrame(rows)
    df["man_edge_ypt"] = (df.ypt_vs_man - df.ypt_vs_zone).round(2)
    df["one_high_edge_ypt"] = (df.ypt_vs_one_high - df.ypt_vs_two_high).round(2)
    return df.sort_values("n_targets", ascending=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbp-dir", required=True, type=Path)
    a = ap.parse_args()
    df = build(a.pbp_dir)
    df.to_csv(OUT, index=False)
    print(f"wrote {OUT} ({len(df)} players)")
