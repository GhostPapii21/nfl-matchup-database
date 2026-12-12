"""The action the model picks per player-market, and how often each action wins (FanDuel alt-over ladders 2026 wk8-12).

Actions (from the engine median vs FanDuel's main line, gap = (median - line)/max(line,10)):
  STEP UP    gap >= +.15                                  -> take the line+10 or line+20 alt over
             (a tail filter on engine P(line+20) was tried first and dropped: it made results worse; step_up_sensitivity.csv)
  AGREE      |gap| < .15                                  -> FanDuel has it right (main line if a leg is needed)
  FADE       gap <= -.15                                  -> no over; main-line under is the only under on offer
For every action we grade every rung band, so "step down" (line-10 / line-20) is graded under each action too.
Layer ablation: the same rule with the gap and tail taken from different engines / layers, plus game-context gates.
CIs are 90% bootstraps over games.
"""
import json
import numpy as np, pandas as pd
from common import ROOT, OUT, Engines, dec

rng = np.random.default_rng(7)
E = Engines()
D = pd.read_csv(OUT / "legs_scored.csv")
D["profit"] = np.where(D.win == 1, D.price.map(dec) - 1, -1.0)
G = pd.read_csv(ROOT / "data/historical/nflverse/games.csv").set_index("game_id")

def med_q(q):
    return None if q is None else float(np.interp(.5, np.linspace(0, 1, len(q)), q))
def p_q(q, t):
    return None if q is None else float(1 - np.interp(t - 1e-9, q, np.linspace(0, 1, len(q)), left=0, right=1))
# per player-market engine summaries for each layer
PM = D.drop_duplicates(["game_id", "player_id", "mk"])[["game_id", "player_id", "mk", "main_line", "team"]].copy()
recs = []
for r in PM.itertuples():
    key = (r.game_id, r.player_id, r.mk)
    qmc = E.q(*key)
    try: qgr = np.asarray(json.loads(E.B.loc[key, "gr_q"]), float)
    except Exception: qgr = None
    sp = E.SP.get(key)
    t20 = np.floor(r.main_line + 20) + 1
    recs.append(dict(game_id=r.game_id, player_id=r.player_id, mk=r.mk,
                     med_mc=med_q(qmc), med_gr=med_q(qgr), med_sp=None if sp is None else float(sp[0]["p50"]),
                     t20_mc=p_q(qmc, t20), t20_gr=p_q(qgr, t20), t20_sp=E.p_sp(*key, t20)))
PM = PM.merge(pd.DataFrame(recs))
def blend(*xs):
    v = [x for x in xs if x is not None and x == x]; return float(np.mean(v)) if v else np.nan
PM["med_blend"] = [blend(a, b) for a, b in zip(PM.med_mc, PM.med_sp)]
PM["t20_blend"] = [blend(a, b) for a, b in zip(PM.t20_mc, PM.t20_sp)]
PM["med_all3"] = [blend(a, b, c) for a, b, c in zip(PM.med_mc, PM.med_sp, PM.med_gr)]
PM["t20_all3"] = [blend(a, b, c) for a, b, c in zip(PM.t20_mc, PM.t20_sp, PM.t20_gr)]
gi = G.reindex(PM.game_id)
home = gi.home_team.values
spread_team = np.where(PM.team.values == home, gi.spread_line.values, -gi.spread_line.values)   # + = this team favored
PM["implied_tt"] = gi.total_line.values / 2 + spread_team / 2
PM["spread_team"] = spread_team
PM["wind"] = gi.wind.values
PM["roof"] = gi.roof.values
D = D.drop(columns=[c for c in D.columns if c in ("med_mc",)]).merge(PM.drop(columns=["main_line", "team"]), on=["game_id", "player_id", "mk"])

def action(med, t20, line):
    g = (med - line) / max(line, 10)
    if g != g: return None
    if g >= .15: return "STEP_UP"
    if g <= -.15: return "FADE"
    return "AGREE"
BANDS = {"line-20": (-25, -15), "line-10": (-14.9, -5), "main": (0, 0), "line+10": (5, 14.9), "line+20": (15, 25)}
D["band"] = None
for b, (lo, hi) in BANDS.items(): D.loc[D.off.between(lo, hi), "band"] = b
D = D[D.band.notna()]

def boot(x):
    g = x.game_id.values; u = np.unique(g); ix = {k: np.flatnonzero(g == k) for k in u}; pr = x.profit.values
    bs = [pr[np.concatenate([ix[k] for k in rng.choice(u, len(u))])].mean() for _ in range(1500)]
    return [round(float(q), 3) for q in np.quantile(bs, [.05, .95])]
def summ(x, ci=False):
    d = dict(n=int(len(x)), player_games=int(x.groupby(["game_id", "player_id", "mk"]).ngroups), fanduel_price=round(float(x.be.mean()), 3),
             hit=round(float(x.win.mean()), 3), roi=round(float(x.profit.mean()), 3))
    if ci and len(x) >= 10: d["roi_ci90"] = boot(x)
    return d

def table(med_col, t20_col, mask=None, ci=False):
    x = D if mask is None else D[mask]
    a = [action(m, t, l) for m, t, l in zip(x[med_col], x[t20_col], x.main_line)]
    x = x.assign(action=a).dropna(subset=["action"])
    out = {}
    for (ac, b), y in x.groupby(["action", "band"]):
        out.setdefault(ac, {})[b] = {**summ(y, ci), "by_half": {h: summ(z) for h, z in y.groupby("half")},
                                     "by_market": {m: summ(z) for m, z in y.groupby("mk")}}
    return out

res = {"rule": __doc__, "main_rule_blend_mc_sp": table("med_blend", "t20_blend", ci=True)}
# ---- layer ablation on the STEP_UP action (the only one that beat FanDuel's price)
abl = {}
for lab, mc, tc in (("sim_v7 mc only (defense, scramble/blitz, coverage-alloc, opportunity)", "med_mc", "t20_mc"),
                    ("spatial only (zones, coverage tilt, QB direction)", "med_sp", "t20_sp"),
                    ("sim_v7 gr only (drive resampling)", "med_gr", "t20_gr"),
                    ("blend mc+spatial (board default)", "med_blend", "t20_blend"),
                    ("blend mc+spatial+gr", "med_all3", "t20_all3")):
    t = table(mc, tc)
    abl[lab] = {ac: {b: {k: v[k] for k in ("n", "player_games", "fanduel_price", "hit", "roi")} for b, v in bands.items() if b in ("main", "line+10", "line+20")}
                for ac, bands in t.items() if ac in ("STEP_UP",)}
res["layer_ablation_step_up"] = abl
# game-context gates on top of the default rule
ctx = {}
base = table("med_blend", "t20_blend")
for lab, m in (("implied team total >= 24", D.implied_tt >= 24), ("implied team total < 24", D.implied_tt < 24),
               ("team favored", D.spread_team > 0), ("team underdog", D.spread_team < 0),
               ("dome/closed", D.roof.isin(["dome", "closed"])), ("outdoors wind >= 12 mph", (D.roof == "outdoors") & (D.wind >= 12))):
    t = table("med_blend", "t20_blend", m)
    ctx[lab] = {ac: {b: {k: v[k] for k in ("n", "player_games", "fanduel_price", "hit", "roi")} for b, v in bands.items() if b in ("main", "line+10", "line+20")}
                for ac, bands in t.items() if ac == "STEP_UP"}
res["context_gates_step_up"] = ctx
# ---- main-line unders (wk10-12 only: wk8-9 ladders have no unders)
U = D[(D.band == "main") & D.main_under.notna()].copy() if "main_under" in D else pd.DataFrame()
json.dump(res, open(OUT / "actions_results.json", "w"), indent=1)
for ac, bands in res["main_rule_blend_mc_sp"].items():
    for b in BANDS:
        if b in bands: v = bands[b]; print(f"{ac:8s} {b:8s} n={v['n']:4d} pg={v['player_games']:4d} price={v['fanduel_price']:.3f} hit={v['hit']:.3f} roi={v['roi']:+.3f} ci={v.get('roi_ci90')} halves={ {h: (z['n'], z['hit'], z['fanduel_price']) for h, z in v['by_half'].items()} }")
print(json.dumps({"ablation": abl, "context": ctx}, indent=0)[:6000])
