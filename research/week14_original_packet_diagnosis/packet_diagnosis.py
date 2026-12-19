"""Descriptive Week 14 original packet error decomposition; not a training feature."""
from collections import Counter, defaultdict
import argparse, hashlib, json, math
from pathlib import Path

OPPORTUNITY = {"receiving_yards": "targets", "rushing_yards": "carries", "passing_yards": "pass_attempts"}

def finite(x):
    return type(x) in (int, float) and math.isfinite(x)

def diagnose(rows):
    players = [r for r in rows if r["kind"] == "player_projection"
               and r["source_class"] == "original_packet_engine_projection"]
    def k(r, metric=None):
        return r["game_id"], r.get("team"), r.get("player"), metric or r.get("market_type")
    indexed = {}
    for r in players:
        if k(r) in indexed:
            raise ValueError(f"ambiguous packet player row: {k(r)}")
        indexed[k(r)] = r
    grouped, counts = defaultdict(list), Counter()
    for row in players:
        game, team, player, metric = k(row)
        if metric not in OPPORTUNITY:
            continue
        grouped[game]
        counts[(metric,"total")] += 1
        f, y = row.get("forecast"), row.get("actual")
        if not (finite(f) and finite(y)):
            counts[(metric,"unpaired")] += 1
            continue
        opp = indexed.get(k(row, OPPORTUNITY[metric]), {})
        n0, n1 = opp.get("forecast"), opp.get("actual")
        error = y - f
        cause = "not_identifiable"
        vol = eff = None
        if finite(n0) and finite(n1) and min(n0,n1)>0:
            r0, r1 = f/n0, y/n1
            vol = (n1-n0)*(r0+r1)/2
            eff = (r1-r0)*(n0+n1)/2
            if not math.isclose(vol+eff, error, abs_tol=1e-9):
                raise ValueError("decomposition not conserved")
            cause = "opportunity_larger_component" if abs(vol)>abs(eff) else "yards_per_opportunity_larger_component"
        counts[(metric,"paired")] += 1
        counts[(metric,cause)] += 1
        grouped[game].append({"game":game,"team":team,"player":player,"market":metric,
            "forecast":f,"actual":y,"signed_error":round(error,4),"grade_id":row["grade_id"],
            "opportunity_metric":OPPORTUNITY[metric],"opportunity_forecast":n0,"opportunity_actual":n1,
            "opportunity_grade_id":opp.get("grade_id"),"arithmetic_class":cause,
            "opportunity_component":None if vol is None else round(vol,4),
            "yards_per_opportunity_component":None if eff is None else round(eff,4)})
    games = []
    for game, entries in sorted(grouped.items()):
        featured = [r for r in entries if r["forecast"]>=35]
        box = {m: [r for r in entries if r["market"]==m] for m in OPPORTUNITY}
        def stable(r): return r["market"],r["player"],r["grade_id"]
        games.append({"game_id":game,
            "mae": {m:round(sum(abs(r["signed_error"]) for r in xs)/len(xs),4) if xs else None for m,xs in box.items()},
            "numeric_pair_count":{m:len(xs) for m,xs in box.items()},
            "closest_35_plus_forecast":min(featured,key=lambda r:(abs(r["signed_error"]),stable(r))) if featured else None,
            "largest_yard_error":min(entries,key=lambda r:(-abs(r["signed_error"]),stable(r))) if entries else None,
            "all_rows":sorted(entries,key=stable)})
    return {"research_only":True,"production_weight":0,"projection_ready":False,
            "scope":"original packet player means only; same-player packet opportunity if present; observed outcomes for descriptive grading only",
            "limitation":"arithmetic decomposition, not causal attribution, charted football mechanisms, or prospective validation",
            "counts":{m:{code:n for (mm,code),n in sorted(counts.items()) if mm==m} for m in OPPORTUNITY}, "games":games}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    data=json.loads(a.ledger.read_text())["original_forecast_grades"]
    canonical=json.dumps(sorted(data,key=lambda row:row["grade_id"]),sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    digest=hashlib.sha256(canonical).hexdigest()
    if digest!="c1cf4776eec77ea36b32612aa5ab27d5fef10f608ede3607c93f5eaea1c24bc7":
        raise ValueError("input does not match reviewed original Week 14 grade inventory")
    result=diagnose(data)|{"inventory_sha256":digest}
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    main()
