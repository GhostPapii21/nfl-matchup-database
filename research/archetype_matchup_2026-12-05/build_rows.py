"""Join FanDuel receiving lines (main + alt rungs, 2026 wk8-12) to point-in-time archetypes and defense matchup features.

    python3 research/archetype_matchup_2026-12-05/build_rows.py [--gap <gap_table.csv>]
Writes main_rows.csv (one row per player-game main line) and rung_rows.csv (one row per alt rung).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

ROOT = HERE.parents[1]
GAP_DEFAULT = "/mnt/project-files/prop-theories-2026-12-05/gap_table.csv"
LEGS = ROOT / "research" / "parlay_reads_2026-12-05" / "legs.csv"


def attach(df: pd.DataFrame, id_col: str) -> pd.DataFrame:
    out = []
    cov = F.coverage()
    for (gid, wk), g in df.groupby(["game_id", "week"]):
        rt = F.receiver_table(int(wk))
        dt = F.defense_table(int(wk))
        home, away = gid.split("_")[2], gid.split("_")[3]
        outs = {t: F.db_outs_from_snaps(t, int(wk)) for t in (home, away)}
        for r in g.itertuples(index=False):
            pid = getattr(r, id_col)
            row = r._asdict()
            if pid in rt.index:
                p = rt.loc[pid]
                team = p.team
                row.update({k: p[k] for k in ["archetype", "pos", "tgt_pg", "tshare", "adot", "deep_share", "catch_rate", "ypt",
                                               "yac", "ypg", "med_g", "cv", "expl_dep", "mid_share", "games"]})
                row["rec_team"] = team
            else:
                row["archetype"] = "NEW"   # under MIN_TGT targets before this game
                team = row.get("team") if isinstance(row.get("team"), str) else F.roster_team(pid, int(wk))
                row["rec_team"] = team
            opp = home if team == away else away if team == home else None
            row["opp_def"] = opp
            if opp in dt.index:
                d = dt.loc[opp]
                for c in ["pass_yds_pg", "wrte_yds_pg", "ypt", "ypt_deep", "ypt_short", "expl_rate", "yac"]:
                    row["d_" + c] = d[c]
                    row["d_" + c + "_z"] = d[c + "_z"]
                row["lane_z"] = F.lane_z(row["archetype"], d)
            if opp in outs:
                row.update({"db_out": outs[opp]["db_out"], "lb_out": outs[opp]["lb_out"], "def_out_names": outs[opp]["out_names"]})
            row.update(F.coverage_fit(pid, opp))
            row.update(F.game_context(gid, team))
            dp = F.defense_by_pos(int(wk))
            ps = str(row.get("pos", "")).lower()
            if opp in dp.index and ps in ("wr", "te"):
                row["d_pos_yds_pg"] = dp.loc[opp, f"{ps}_yds_pg"]
                row["d_pos_rec_pg"] = dp.loc[opp, f"{ps}_rec_pg"]
                row["d_pos_yds_rank"] = dp.loc[opp, f"{ps}_yds_pg_rank"]
                row["d_pass_att_pg"] = dp.loc[opp, "pass_att_pg"]
            if opp in cov.index:
                row["man_pct"] = cov.loc[opp, "man_pct"]
                row["mofo_pct"] = cov.loc[opp, "mofo_pct"]
            out.append(row)
    return pd.DataFrame(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gap", default=GAP_DEFAULT)
    a = ap.parse_args(argv)
    gap = pd.read_csv(a.gap)
    gap = gap[gap.market.isin(["receiving_yards", "receptions"]) & gap.pos.isin(["WR", "TE"])].copy()
    legs = pd.read_csv(LEGS)
    legs = legs[legs.mk == "rec_yds"].copy()
    med = legs.groupby(["game_id", "player_id"]).med.first().rename("engine_med")
    gap = gap.join(med, on=["game_id", "gsis_id"])
    main_rows = attach(gap, "gsis_id")
    main_rows.to_csv(HERE / "main_rows.csv", index=False)
    rung_rows = attach(legs.drop(columns=["team"]).assign(team=np.nan), "player_id")
    rung_rows.to_csv(HERE / "rung_rows.csv", index=False)
    print("main", main_rows.shape, main_rows.archetype.value_counts().to_dict())
    print("rungs", rung_rows.shape, rung_rows.archetype.value_counts().to_dict())


if __name__ == "__main__":
    main()
