import csv,json,re,collections,math
from pathlib import Path
ROOT=Path("data/gamebooks/2026")
def read(p):
    with p.open() as f:return list(csv.DictReader(f))
def main():
    film=json.loads(Path("research/film_learning_2026/w01_w12_evidence.json").read_text())["rows"]
    aliases={"ARZ":"ARI","BLT":"BAL","CLV":"CLE","HST":"HOU","LA":"LAR","WSH":"WAS"}
    norm=lambda s:aliases.get(s,s)
    index={(x["week"],norm(x["away"]),norm(x["home"])):x for x in film}
    history=collections.defaultdict(list); scores=[]; games=[]; features=[]
    for w in range(1,13):
        pending=[]
        for p in sorted((ROOT/f"wk{w:02}").glob("*/parsed/play_by_play.csv")):
            gid=p.parent.parent.name
            _,_,away,home=gid.split("_")
            f=index.get((w,norm(away),norm(home)))
            rows=read(p); teams=collections.defaultdict(collections.Counter)
            clocks={(int(x["quarter"]),x["clock"].lstrip("0")) for x in rows if x["quarter"].isdigit() and x["clock"]}
            matches=0; claims=0
            for q,c in re.findall(r"(First|Second|Third|Fourth) Quarter\s*[–-]\s*(\d{1,2}:\d{2})",(f or {}).get("analysis") or ""):
                claims+=1;matches+=((["First","Second","Third","Fourth"].index(q)+1,c.lstrip("0")) in clocks)
            for x in rows:
                d=x["description"]; t=norm(x["offense_team"])
                if x["row_kind"]!="scrimmage" or not t or re.search(r"No Play",d,re.I):continue
                c=teams[t]
                lane=re.search(r"\b(left end|left tackle|left guard|up the middle|right guard|right tackle|right end)\b",d,re.I)
                pas=re.search(r"\bpass (?:incomplete )?(short|deep) (left|middle|right)\b",d,re.I)
                sack=bool(re.search(r"\bsacked\b",d,re.I))
                scramble="scrambles" in d.lower()
                if not (lane or pas or sack or scramble):continue
                y=re.search(r"for (-?\d+) yards?",d); yards=int(y.group(1)) if y else 0
                c["plays"]+=1
                if pas:
                    c["passes"]+=1;c["pass_"+pas[1]+"_"+pas[2]]+=1
                    c["pass_yards"]+=yards;c["pass_explosive"]+=yards>=20
                elif sack:c["sacks"]+=1
                elif scramble:c["scrambles"]+=1
                elif lane:
                    c["rushes"]+=1;c["rush_"+lane[1].replace(" ","_")]+=1;c["rush_yards"]+=yards;c["rush_explosive"]+=yards>=10
                if x["down"] in ("3","4"):
                    c["late_down"]+=1
                    c["late_convert_proxy"]+=bool(re.search(r"\b[RP]\d+\b|TOUCHDOWN",d))
                spot=re.match(r"(\w+) (\d+)$",x["yardline"])
                if spot and norm(spot[1])!=t and int(spot[2])<=20:
                    c["red_zone_plays"]+=1;c["red_zone_td"]+="TOUCHDOWN" in d
            games.append({"game":gid,"film_found":bool(f),"film_clock_claims":claims,"film_clock_matches":matches})
            for t,c in teams.items():
                opp=norm(home) if t==norm(away) else norm(away)
                for metric in ("rush_yards","pass_yards","rush_explosive","pass_explosive"):
                    prior=history[(t,metric)]; defense=history[("allowed",opp,metric)]
                    if prior and defense:
                        base=sum(prior)/len(prior); adj=(sum(defense)+5*base)/(len(defense)+5)
                        pred=(base+adj)/2
                        scores.append({"week":w,"game":gid,"team":t,"metric":metric,"actual":c[metric],"baseline":base,"candidate":pred})
                    pending.extend([((t,metric),c[metric]),(("allowed",opp,metric),c[metric])])
                features.append({"week":w,"game":gid,"team":t,"opponent":opp,**c})
        for k,v in pending:history[k].append(v)
    metrics={}
    for m in sorted({s["metric"] for s in scores}):
        a=[s for s in scores if s["metric"]==m]
        metrics[m]={"n":len(a),**{k+"_mae":sum(abs(s[k]-s["actual"]) for s in a)/len(a) for k in ("baseline","candidate")}}
    out={"games":len(games),"film_matches":sum(g["film_found"] for g in games),"clock_claims":sum(g["film_clock_claims"] for g in games),"clock_matches":sum(g["film_clock_matches"] for g in games),"metrics":metrics,"features":features,"reconciliation":games,"predictions":scores,"research_only":True,"limitations":"Clock match is not tactical verification. Parsed yards and conversion markers are proxies, not reconciled official totals. Film not used in forecasts. No historical market validation."}
    Path("/tmp/phase1_learning.json").write_text(json.dumps(out))
    print(json.dumps({k:v for k,v in out.items() if k not in ("features","reconciliation","predictions")}))
if __name__=="__main__":main()
