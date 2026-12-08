"""Small check: sim_v7 mc's chance of the over at the books' main line vs the market's no-vig chance, on the player-games
where the live board stored book lines before kickoff (weeks 11-12 2026, research/opportunity_live_track_2026-11-29).
Too few games to call an edge; reported so the board callouts carry their real track record."""
import json
import numpy as np, pandas as pd

GRID = np.linspace(0, 1, 101)
L = pd.DataFrame(json.load(open("research/opportunity_live_track_2026-11-29/graded.json")))
L = L[L.book_line.notna() & L.book_fair_over.notna()]
L["market"] = L.stat.map({"rec": "rec_yds", "rush": "rush_yds"})
B = pd.read_parquet("runs/simv7_wf/bt26_fresh.parquet")
B = B[B.market.isin(["rec_yds", "rush_yds"])]
j = L.merge(B[["game_id", "player_id", "market", "mc_q"]], on=["game_id", "player_id", "market"], how="inner")
def pov(q, line):
    q = np.asarray(json.loads(q)); return float(1 - np.interp(line, q, GRID, left=0, right=1))
j["p_model"] = [pov(q, l) for q, l in zip(j.mc_q, j.book_line)]
j["med_model"] = [json.loads(q)[50] for q in j.mc_q]
j["edge"] = j.p_model - j.book_fair_over
j["over_won"] = (j.actual > j.book_line).astype(int)
out = {"n": int(len(j)), "over_rate": round(float(j.over_won.mean()), 3),
       "brier_model": round(float(((j.p_model - j.over_won) ** 2).mean()), 4),
       "brier_market": round(float(((j.book_fair_over - j.over_won) ** 2).mean()), 4)}
for lab, m in (("edge>=+0.08", j.edge >= 0.08), ("edge<=-0.08", j.edge <= -0.08), ("|edge|<0.08", j.edge.abs() < 0.08)):
    out[lab] = {"n": int(m.sum()), "over_won": round(float(j[m].over_won.mean()), 3) if m.any() else None,
                "market_said": round(float(j[m].book_fair_over.mean()), 3) if m.any() else None}
json.dump(out, open("research/mnf_grade_2026-12-01/engine_vs_book_lines.json", "w"), indent=1)
print(json.dumps(out, indent=1))
