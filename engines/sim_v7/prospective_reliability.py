"""Evaluate only independently graded, pre-kickoff immutable forecasts.

No training, no refitting, no model selection on the sealed outcomes.
Use game-clustered bootstrap intervals; threshold rows within a game are
correlated, so raw event count is never treated as independent games.
"""
from __future__ import annotations
import argparse
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

SCHEMA="sim-v73-prospective-scored/1"

def _interval(groups, kind="brier", draws=2000, seed=7):
    rng=np.random.default_rng(seed)
    games=sorted(groups)
    if len(games)<2:return None
    values=[]
    for _ in range(draws):
        ids=rng.choice(games,size=len(games),replace=True)
        samples=[r[kind] for g in ids for r in groups[g]]
        values.append(float(np.mean(samples)))
    return [round(float(a),5) for a in np.quantile(values,[.025,.975])]

def evaluate(files, min_games=30, min_events=100, baseline=None):
    seen=set();rows=[];sources=[]
    for path in files:
        doc=json.loads(Path(path).read_text())
        if doc.get("schema")!=SCHEMA or doc.get("certifies_calibration") is not False:
            raise ValueError(f"invalid sealed scorecard {path}")
        game=doc["game_id"]
        if game in seen:raise ValueError("duplicate game grade "+game)
        seen.add(game);sources.append({"game_id":game,"score_file":str(path),
                                     "lock_sha256":doc["lock_sha256"],
                                     "outcome_sha256":doc["outcome_sha256"]})
        for r in doc["events"]:
            if r["game_id"]!=game:raise ValueError("misjoined game event")
            rows.append(r)
    if not files:raise ValueError("no sealed scorecards")
    grouped=defaultdict(list)
    for r in rows:grouped[(r["market"],r["threshold"],r["method"])].append(r)
    cards=[]
    for (market,threshold,method),events in sorted(grouped.items()):
        bygame=defaultdict(list)
        for e in events:bygame[e["game_id"]].append(e)
        n_games=len(bygame)
        p=np.asarray([e["probability"] for e in events])
        y=np.asarray([e["hit"] for e in events])
        brier=float(np.mean((p-y)**2))
        log_loss=float(np.mean(-y*np.log(np.clip(p,1e-9,1))
                                -(1-y)*np.log(np.clip(1-p,1e-9,1))))
        bins=[]
        for lo in np.arange(0,1,0.1):
            mask=(p>=lo)&(p<(lo+0.1) if lo<0.9 else p<=1)
            if mask.any():
                bins.append({"range":[round(float(lo),1),round(float(lo+0.1),1)],
                             "n":int(mask.sum()),"forecast_mean":round(float(p[mask].mean()),5),
                             "outcome_rate":round(float(y[mask].mean()),5)})
        ece=sum((b["n"]/len(events))*abs(b["forecast_mean"]-b["outcome_rate"]) for b in bins)
        ci=_interval(bygame)
        base=None
        if baseline:
            key=f"{market}|{threshold}"
            b=baseline.get(key)
            if b is not None:
                bp=float(b)
                if not 0<=bp<=1:raise ValueError("invalid external baseline")
                base=round(float(np.mean((bp-y)**2)),6)
        eligible=n_games>=min_games and len(events)>=min_events
        cards.append({"market":market,"threshold":threshold,"method":method,
                      "events":len(events),"independent_games":n_games,
                      "brier":round(brier,6),"brier_game_bootstrap_95":ci,
                      "log_loss":round(log_loss,6),"ece_10bins":round(ece,6),
                      "reliability_bins":bins,"baseline_brier":base,
                      "beats_pretrained_baseline":bool(base is not None and brier<base),
                      "sample_gate":"ENOUGH_TO_REPORT" if eligible else "INSUFFICIENT_INDEPENDENT_GAMES_OR_EVENTS",
                      "certifies_calibration":False})
    return {"schema":"sim-v73-prospective-reliability/1",
            "unique_games":len(seen),"total_forecast_events":len(rows),
            "market_threshold_cards":cards,"sources":sources,
            "holdout_unchanged":True,"recalibration_fitted":False,
            "notes":["This is a sealed prospective score, not a post-hoc fitted calibration map.",
                     "Within-game events and three methods are correlated; independent sample size is games.",
                     "Evaluate against baseline fitted strictly before earliest freeze; none is invented.",
                     "ECE descriptive and unstable for thin bins; probability certification requires more unseen games."]}

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--scores",nargs="+",type=Path,required=True)
 ap.add_argument("--out",type=Path,required=True)
 ap.add_argument("--baseline",type=Path)
 a=ap.parse_args()
 baseline=json.loads(a.baseline.read_text()) if a.baseline else None
 report=evaluate(a.scores,baseline=baseline)
 a.out.parent.mkdir(parents=True,exist_ok=True)
 a.out.write_text(json.dumps(report,indent=2)+"\n")
 print(json.dumps({"unique_games":report["unique_games"],
                   "events":report["total_forecast_events"],
                   "market_cards":len(report["market_threshold_cards"]),
                   "scorable_cards":sum(x["sample_gate"]=="ENOUGH_TO_REPORT" for x in report["market_threshold_cards"]),
                   "certified":False}))
if __name__=="__main__":main()
