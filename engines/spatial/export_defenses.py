"""Pregame target destination profiles, not coverage assignments."""
import argparse,json
from pathlib import Path
import numpy as np
from .build import Context
from .zones import ZONES,zone_index
TEAMS=set("ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split())
def export(ctx):
    t=ctx.T.copy()
    t["zone_export"]=zone_index(t.pass_location,t.air_yards)
    profiles=ctx.def_profiles()
    rows=[]
    for team in sorted(TEAMS):
        h=t[t.defteam==team]
        if h.empty or team not in profiles:
            raise ValueError(f"missing defense {team}")
        games=h.sort_values("game_date").game_id.unique()
        for window,g in (("season",h[h.season==int(ctx.cutoff[:4])]),("last5",h[h.game_id.isin(games[-5:])]),("last10",h[h.game_id.isin(games[-10:])])):
            if g.empty: raise ValueError(f"missing {team}/{window}")
            for i,z in enumerate(ZONES):
                q=g[g.zone_export==i]
                n=len(q)
                rows.append(dict(team=team,window=window,zone=z,games=int(g.game_id.nunique()),targets=n,
                    catches=int(q.complete_pass.sum()),yards=float(q.receiving_yards.fillna(0).sum()),
                    explosive=int((q.receiving_yards>=20).sum()),td=int(q.pass_touchdown.sum()),
                    yards_per_target=float(q.receiving_yards.fillna(0).sum()/n) if n else None,
                    historical_adjusted_log_ratio=float(profiles[team][i]),coverage_assignment=None))
    keys={(r["team"],r["window"],r["zone"]) for r in rows}
    expected={(team,window,z) for team in TEAMS for window in ("season","last5","last10") for z in ZONES}
    if keys != expected or len(rows) != len(expected):
        raise ValueError("incomplete or duplicate defensive zone export")
    if any(not np.isfinite(r["historical_adjusted_log_ratio"]) or not np.isfinite(r["yards"]) or not 0 <= r["catches"] <= r["targets"] for r in rows):
        raise ValueError("invalid defensive zone statistics")
    return {"cutoff":ctx.cutoff,"projection_ready":False,"rows":rows,"known_zone_cells":384,"unknown_zone_cells":32,"known_zone_rows":1152,"unknown_zone_rows":96}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cutoff",required=True)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(export(Context(a.cutoff)),allow_nan=False,indent=2))
if __name__=="__main__": main()
