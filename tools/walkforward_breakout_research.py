"""Retrospective, strictly prior-game role-volume breakout signals.

This is a tiny exploratory walk-forward, not a calibrated probability model.
Data: 2026 season weekly role logs included in frozen Week 12 matchup boards.
No future outcome information enters the features for that test row; no opponent
defense data is used because opponent point-in-time charting is not available.
"""
import argparse,collections,json
from pathlib import Path
def records(root,cutoff_week=12):
 # Different board rows may contain separate nonoverlapping weeks for same player.
 # Merge weekly observations, never select the longest shard and lose recent use.
 pool={}
 for path in sorted(root.glob("2026_12_*.json")):
  doc=json.loads(path.read_text())
  for side in doc.get("sides",{}).values():
   team=side.get("offense")
   for kind in ("receivers","rushers"):
    for p in (side.get("roles") or {}).get(kind,[]):
     player=p.get("full_name")
     if not team or not player:continue
     key=(team,player,kind)
     dest=pool.setdefault(key,{})
     for x in p.get("log",[]):
      wk=x.get("week")
      if isinstance(wk,int) and wk<cutoff_week and x.get("yards") is not None:
       dest[wk]=x
 return {k:[weeks[i] for i in sorted(weeks)] for k,weeks in pool.items()}
def backtest(root,min_history=3,cutoff_week=12):
 rows=[]
 for (team,player,kind),log in records(root,cutoff_week).items():
  n="targets" if kind=="receivers" else "carries"
  threshold=80 if kind=="receivers" else 100
  for i in range(min_history,len(log)):
   curr=log[i]
   prior=log[max(0,i-3):i]
   if curr.get(n) is None or any(x.get(n) is None for x in prior):continue
   # Only ex-ante previous 3 contest stats; no role-wide season aggregate leakage.
   avg_op=sum(x[n] for x in prior)/len(prior)
   avg_yd=sum(x["yards"] for x in prior)/len(prior)
   actual=int(curr["yards"]>=threshold)
   signal=int(avg_op >= (7 if kind=="receivers" else 16))
   baseline=int(avg_yd >= threshold)
   rows.append({"week":curr["week"],"team":team,"player":player,"type":kind,
     "actual_yards":curr["yards"],"actual_opportunities":curr[n],
     "outcome_80rec_or_100rush":actual,
     "prior3_opportunities":round(avg_op,2),"prior3_yards":round(avg_yd,2),
     "volume_signal":signal,"prior3_mean_baseline":baseline,
     "features_max_week":max(x["week"] for x in prior)})
 return rows
def summarize(rows,kind,signal):
 group=[r for r in rows if r["type"]==kind]
 tp=sum(r["outcome_80rec_or_100rush"] and r[signal] for r in group)
 fp=sum((not r["outcome_80rec_or_100rush"]) and r[signal] for r in group)
 fn=sum(r["outcome_80rec_or_100rush"] and not r[signal] for r in group)
 tn=sum((not r["outcome_80rec_or_100rush"]) and not r[signal] for r in group)
 return {"rows":len(group),"threshold":"80+ receiving yards" if kind=="receivers" else "100+ rushing yards",
   "true_positive":tp,"false_positive":fp,"false_negative":fn,"true_negative":tn,
   "precision":round(tp/(tp+fp),3) if tp+fp else None,
   "recall":round(tp/(tp+fn),3) if tp+fn else None,
   "base_rate":round((tp+fn)/len(group),3) if group else None}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--root",type=Path,default=Path("dashboard/data"))
 p.add_argument("--cutoff-week",type=int,default=12)
 p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 rows=backtest(a.root,cutoff_week=a.cutoff_week)
 if not rows:raise SystemExit("NO_HISTORICAL_LOGS")
 for r in rows:
  if not (r["features_max_week"]<r["week"]):
   raise SystemExit("LEAKAGE_DETECTED")
 summary={k:{signal:summarize(rows,k,signal) for signal in ("volume_signal","prior3_mean_baseline")}
          for k in ("receivers","rushers")}
 out={"status":"EXPLORATORY_WALK_FORWARD_UNCALIBRATED","n":len(rows),
      "definitions":{"receivers":"prior 3 tracked games 7+ targets average predicts next 80+ receiving yards",
       "rushers":"prior 3 tracked games 16+ carries average predicts next 100+ rushing yards"},
      "warnings":["Only players present in W12 frozen team boards; selection/survivorship bias",
       "Early-season weeks and games missing from per-player logs",
       "No point-in-time defensive opponent charting, injury gate or market prices",
       "Historical rows from different players/teams are not independent",
       "Scores are not bet probabilities, model performance or ROI"],
      "summary":summary,"rows":rows}
 a.out.parent.mkdir(parents=True,exist_ok=True)
 a.out.write_text(json.dumps(out,indent=2)+"\n")
 print(json.dumps({"status":out["status"],"rows":len(rows),"summary":summary}))
if __name__=="__main__":main()
