"""Grade MNF CAR@TB (2026-11-30) against each engine's frozen pregame output."""
import json, numpy as np
R = "runs/mnf_car_tb_2026-11-30/"
ACT = {  # ESPN event 401873094 box score
 ("Chuba Hubbard","rush_yds"):198, ("Bucky Irving","rush_yds"):144,
 ("Jalen Coker","rec_yds"):162, ("Tetairoa McMillan","rec_yds"):77,
 ("Emeka Egbuka","rec_yds"):74, ("Cade Otton","rec_yds"):60,
 ("Chris Godwin Jr.","rec_yds"):39, ("Kenny Gainwell","rush_yds"):0,
}
QK = [("p05",5),("p5",5),("p10",10),("p15",15),("p20",20),("p25",25),("p50",50),("median",50),("p75",75),("p90",90),("p95",95)]
def pct(dist, x):
    pts = sorted({q:dist[k] for k,q in QK if k in dist}.items())
    qs = [q for q,_ in pts]; vs=[v for _,v in pts]
    if x >= vs[-1]: return ">%d" % qs[-1]
    return "%.0f" % np.interp(x, vs, qs)
def norm(n): return n.replace(" Jr.","").lower()
rows=[]
sim=json.load(open(R+"sim_v7/2026_12_CAR_TB.sim_v7.json"))["unconditional_records"]
sp=json.load(open(R+"sp/2026_12_CAR_TB.sp.json"))["records"]
do=json.load(open(R+"dooe/2026_12_CAR_TB.dooe.json"))["records"]
out={}
for (name,mkt),y in ACT.items():
    line={}
    for src,recs,methods,scen in [("sim_v7",sim,["mc","bias","gr"],"unconditional"),("sp",sp,["sp"],"unconditional"),("dooe",do,["V3_dynamic","V4_full"],"unconditional")]:
        for m in methods:
            rr=[r for r in recs if r.get("method")==m and r.get("market")==mkt and r.get("scenario")==scen and norm(r.get("player_name") or "")==norm(name)]
            for r in rr:
                tag=f"{m}" + (f"/{r['mode']}" if r.get("mode") else "")
                d=r["distribution"]
                line[tag]=dict(median=d.get("median",d.get("p50")),p90=d.get("p90"),pctile_of_actual=pct(d,y),
                               p_over={k:v for k,v in (d.get("p_over") or {}).items()} or {str(a["threshold"]):a["probability"] for a in r.get("audit_threshold_probabilities",[])})
    out[f"{name} {mkt} (actual {y})"]=line
json.dump(out,open("research/mnf_grade_2026-12-01/grade.json","w"),indent=1)
for k,v in out.items():
    print(k)
    for t,s in v.items(): print(f"   {t:18s} med {s['median']:>6} p90 {s['p90']:>6} actual-pctile {s['pctile_of_actual']:>4}  {s['p_over']}")
