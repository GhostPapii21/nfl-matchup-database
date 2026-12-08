"""How fragile is STEP UP? Grid over gap cutoff, tail rung (line+15 / line+20) and tail cutoff. Line+10 and line+20 alt overs."""
import numpy as np, pandas as pd, json
from common import OUT, Engines, dec
E = Engines()
D = pd.read_csv(OUT / "legs_scored.csv"); D["profit"] = np.where(D.win == 1, D.price.map(dec) - 1, -1.0)
PM = D.drop_duplicates(["game_id", "player_id", "mk"])[["game_id", "player_id", "mk", "main_line", "med"]].copy()
for k in (10, 15, 20):
    PM[f"t{k}"] = [E.p_model(g, p, m, np.floor(l + k) + 1) for g, p, m, l in zip(PM.game_id, PM.player_id, PM.mk, PM.main_line)]
D = D.merge(PM.drop(columns=["main_line", "med"]), on=["game_id", "player_id", "mk"])
rows = []
for gcut in (0.0, .05, .10, .15, .20, .25):
    for tk in (10, 15, 20):
        for tcut in (0, .25, .30, .35, .40):
            sel = (D.g >= gcut) & (D[f"t{tk}"] >= tcut)
            for band, (lo, hi) in (("line+10", (5, 14.9)), ("line+20", (15, 25))):
                x = D[sel & D.off.between(lo, hi)]
                if len(x) < 20: continue
                rows.append(dict(gap_cut=gcut, tail=f"P(line+{tk})", tail_cut=tcut, band=band, n=len(x),
                                 pg=x.groupby(["game_id", "player_id", "mk"]).ngroups, price=round(x.be.mean(), 3), hit=round(x.win.mean(), 3),
                                 diff=round(x.win.mean() - x.be.mean(), 3), roi=round(x.profit.mean(), 3),
                                 diff_wk8_9=round((lambda y: y.win.mean() - y.be.mean())(x[x.week <= 9]), 3),
                                 diff_wk10_12=round((lambda y: y.win.mean() - y.be.mean())(x[x.week >= 10]), 3)))
R = pd.DataFrame(rows); R.to_csv(OUT / "step_up_sensitivity.csv", index=False)
pd.set_option("display.width", 200); pd.set_option("display.max_rows", 400)
print(R.to_string())
