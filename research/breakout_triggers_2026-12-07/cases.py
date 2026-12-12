"""Case-study facts for Rico's week-13 games, from the pre-game table and the play-by-play log.

python research/breakout_triggers_2026-12-07/cases.py --out /tmp/bt/out > cases.txt

For each case: the FanDuel line, pre-game signals (role, teammates out, QB change, team total, defense index), what
each trigger said, and the in-game story (volume, efficiency, red zone, game script, QB). Week-13 pbp is ESPN's
same-night log, which drops a few plays; box-score totals from the post-game grade are shown next to it.
"""
from __future__ import annotations

import argparse
import glob
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import norm  # noqa: E402
from triggers import TRIGGERS  # noqa: E402

CASES = [
    ("2026_13_DET_ATL", ["Jahmyr Gibbs", "Bijan Robinson", "Drake London", "Amon-Ra St. Brown"]),
    ("2026_13_GB_NO", ["Matthew Golden", "Travis Etienne"]),
    ("2026_13_JAX_CHI", ["D'Andre Swift", "Chris Rodriguez Jr.", "Rome Odunze", "Jakobi Meyers"]),
    ("2026_13_CAR_MIN", ["Justin Jefferson"]),
    ("2026_13_PHI_ARI", ["Tyler Allgeier", "Saquon Barkley", "DeVonta Smith", "Trey McBride", "Harrison Wallace III"]),
    ("2026_13_WAS_TEN", ["Carnell Tate", "Tony Pollard"]),
    ("2026_13_MIA_DEN", ["Pat Bryant"]),
]


def team_story(p: pd.DataFrame, gid: str) -> pd.DataFrame:
    g = p[p.game_id == gid].copy()
    g = g[g.two_point_attempt.fillna(0) != 1]
    out = []
    for t, d in g.groupby("posteam"):
        plays = d[(d.pass_attempt == 1) | (d.rush_attempt == 1)]
        sd = plays.score_differential
        qbs = d[d.passer_player_name.notna()].passer_player_name
        out.append({"game": gid, "team": t, "plays": len(plays), "pass": int((plays.pass_attempt == 1).sum()),
                    "rush": int((plays.rush_attempt == 1).sum()),
                    "rush_ypc": plays[plays.rush_attempt == 1].yards_gained.mean(),
                    "pass_ypa": plays[plays.pass_attempt == 1].yards_gained.mean(),
                    "trail9_share": float((sd <= -9).mean()), "lead9_share": float((sd >= 9).mean()),
                    "rz_plays": int((plays.yardline_100 <= 20).sum()), "tds": int(d.touchdown.fillna(0).sum()),
                    "sacks": int(d.sack.fillna(0).sum()), "qbs": " > ".join(pd.unique(qbs)),
                    "epa_play": plays.epa.mean() if "epa" in plays else np.nan})
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    r = pd.read_parquet(f"{a.out}/rows_prepped.parquet")
    p = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{a.data}/wk13/2026_13_*.parquet"))], ignore_index=True)
    box = pd.read_csv(f"{a.data}/wk13/2026_wk13_graded.csv")
    box["nk"] = box.player.map(norm)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    for gid, players in CASES:
        print(f"\n######## {gid}")
        print(team_story(p, gid).round(2).to_string(index=False))
        for name in players:
            d = r[(r.game_id == gid) & (r.player == name)]
            if d.empty:
                print(f"-- {name}: no FanDuel main line saved")
                continue
            print(f"-- {name} ({d.pos.iloc[0]}, {d.team.iloc[0]}) QB {d.qb_name.iloc[0]} qb_change={int(d.qb_change.iloc[0])} "
                  f"team total {d.implied_tt.iloc[0]:.1f} spread {d.team_spread.iloc[0]:+.1f} "
                  f"tshare l3/l8 {d.tshare_l3.iloc[0]:.2f}/{d.tshare_l8.iloc[0]:.2f} cshare l3/l8 {d.cshare_l3.iloc[0]:.2f}/{d.cshare_l8.iloc[0]:.2f} "
                  f"rz_tgt l8 {d.rz_tgt_l8.iloc[0]:.2f} gl_car l8 {d.gl_car_l8.iloc[0]:.2f} vac_t {d.vac_tshare.iloc[0]:.2f} vac_c {d.vac_cshare.iloc[0]:.2f}")
            for x in d.itertuples():
                fired = [k for k, (rule, mk) in TRIGGERS.items() if (not mk or x.market in mk)
                         and bool(rule(d[d.market == x.market]).fillna(False).iloc[0])]
                bx = box[(box.nk == norm(name)) & (box.market == x.stat.replace("rec", "receptions") if x.stat == "rec" else
                                                    (box.nk == norm(name)) & (box.market == x.stat))].actual
                print(f"   {x.market[7:]:16s} line {x.line:6.1f} (open {x.open_line:6.1f}) p_over {x.p_over:.2f} med8 {x.med_gap*x.line:6.1f} "
                      f"max8 {x.max_ratio*x.line:6.1f} d_idx {x.d_idx:.2f} -> pbp {x.actual:6.1f} box {bx.iloc[0] if len(bx) else 'NA'} "
                      f"| targets {x.targets:.0f} carries {x.carries:.0f} rz_tgt {x.rz_tgt:.0f} gl_car {x.gl_car:.0f} td {x.rec_td + x.rush_td:.0f} "
                      f"| triggers: {', '.join(fired) or 'none'}")


if __name__ == "__main__":
    main()
