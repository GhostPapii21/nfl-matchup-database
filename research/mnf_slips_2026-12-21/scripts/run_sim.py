"""Run the pbp sim for one game and keep per-trial player stats (for joint slip pricing)."""
import json, sys, pickle
from datetime import datetime, timezone
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/nfl-matchup-database")
import sim.sunday_slate_engine as S
from analytics import pit_data as D
from analytics.learning_blueprint import Blueprint, roster_status
from reasoning.matchup_reasoner import reason_game
from reasoning.edge_backtest import _baseline, game_ctx
from sim.pbp_sim import Pools

GID, N, OUT, WX = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
g = D.games(); row = g[g.game_id == GID].iloc[0].to_dict()
as_of = pd.Timestamp(datetime.now(timezone.utc))
assert as_of < row["kickoff_ts"]
bp = Blueprint.build(as_of); pools = Pools(bp.as_of)
weather = json.load(open(WX))
roster = roster_status(as_of, int(row["week"]))
status = dict(zip(roster.gsis_id, roster.status)); rteam = dict(zip(roster.gsis_id, roster.team))
bp.check_before(row["kickoff_ts"])
ctx = game_ctx(row, bp)
wind, f, note = S._weather_for(weather, GID, row["kickoff_ts"])
ctx["wind_mph"] = wind; ctx["indoor"] = note == "indoor"
teams = {ctx["home"], ctx["away"]}
ctx["absent"] = {pid for pid, p in bp.layers["players"].items() if p["team"] in teams and status.get(pid) in S.OUT_STATUSES}
ctx["moved_out"] = {pid for pid, p in bp.layers["players"].items() if p["team"] in teams and pid in rteam and rteam[pid] != p["team"]}
edges = reason_game(bp, ctx)
for e in edges: e.baseline = _baseline(bp, e.subject, e.effect_stat)
gs, box, team = S._simulate(bp, ctx, edges, pools, N, 2112)
names = {}
for side in gs.sides.values():
    for pid, nm in {**side.rec_names, **side.carrier_names}.items(): names[pid] = (nm, side.off)
    if side.qb: names[side.qb] = (side.name_qb, side.off)
out = {"as_of": str(as_of), "bp_as_of": str(bp.as_of), "max_data_ts": str(bp.max_data_ts), "ctx": {k: (sorted(v) if isinstance(v, set) else v) for k, v in ctx.items() if isinstance(v, (str, int, float, set, type(None)))},
       "home": ctx["home"], "away": ctx["away"], "pts": {t: np.array(team[t]["points"]) for t in team},
       "players": {pid: {"name": names.get(pid, (pid, None))[0], "team": names.get(pid, (pid, None))[1], **{k: np.array(v) for k, v in box[pid].items()}} for pid in box},
       "edges": [(e.tag, e.status, e.subject, e.cause) for e in edges], "absent": sorted(ctx["absent"])}
pickle.dump(out, open(OUT, "wb"))
print("ok", len(box), "players; home", ctx["home"], np.median(out["pts"][ctx["home"]]), "away", np.median(out["pts"][ctx["away"]]))
