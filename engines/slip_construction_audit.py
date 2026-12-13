"""Retrospective slip diagnostics. No wager selection or projection mutation."""
from collections import Counter, defaultdict
from datetime import datetime
from math import isfinite
import hashlib
import json

def timestamp(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timezone required")
    return t

def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x)

def audit(slips, low_probability=0.55, exposure_limit=2):
    """Thresholds are research heuristics, not validated causal rules."""
    slips = list(slips)
    if not 0 < low_probability < 1 or exposure_limit < 1:
        raise ValueError("invalid diagnostic thresholds")
    ids = set()
    exposures = Counter()
    for s in slips:
        if s["id"] in ids:
            raise ValueError("duplicate slip")
        ids.add(s["id"])
        if not s["legs"]:
            raise ValueError("empty slip")
        if timestamp(s["placed_at"]) >= timestamp(s["settled_at"]):
            raise ValueError("invalid chronology")
        for l in s["legs"]:
            if l["result"] not in ("win", "loss", "push", "void"):
                raise ValueError("invalid settlement")
            if timestamp(l["forecast_at"]) > timestamp(s["placed_at"]) or timestamp(s["placed_at"]) >= timestamp(l["kickoff"]):
                raise ValueError("non-pregame evidence")
            p = l.get("probability")
            if p is not None and (not number(p) or not 0 <= p <= 1):
                raise ValueError("invalid probability")
            exposures[(l["event_id"], l["player_id"], l["market"], l["direction"], l["line"])] += 1
    rows = []
    counts = defaultdict(Counter)
    cushions = defaultdict(Counter)
    for s in slips:
        active = [l for l in s["legs"] if l["result"] not in ("push", "void")]
        losses = [l for l in active if l["result"] == "loss"]
        outcome = "loss" if losses else "win" if active else "void"
        counts[str(min(len(active), 5)) if len(active)<5 else "5+"][outcome] += 1
        flags = set()
        details = []
        for l in active:
            direction = l["direction"]
            if direction not in ("over", "under"):
                raise ValueError("invalid direction")
            sign = 1 if direction == "over" else -1
            line, median, actual = (l.get(k) for k in ("line", "median", "actual"))
            p = l.get("probability")
            floor, ceiling = l.get("p25"), l.get("p75")
            bucket = "unknown"
            if all(number(x) for x in (line, median, floor, ceiling)) and floor <= median <= ceiling:
                safe = floor if sign == 1 else ceiling
                bucket = "floor" if sign*(line-safe)<=0 else "median" if sign*(line-median)<=0 else "ceiling_reach"
            cushions[bucket][l["result"]] += 1
            if l["result"] != "loss":
                continue
            f = set()
            if not all(number(x) for x in (line, median, actual, p)):
                f.add("insufficient_evidence")
            else:
                if sign*(line-median)>0 and sign*(actual-median)>=0:
                    f.add("over_reach_vs_projection")
                if sign*(line-median)<=0 and sign*(actual-line)<0:
                    f.add("projection_miss")
                if p < low_probability and len(active)>=3 and len(losses)<=2:
                    f.add("leg_bloat")
                key=(l["event_id"],l["player_id"],l["market"],direction,line)
                if p < low_probability and exposures[key]>exposure_limit:
                    f.add("redundant_exposure")
            if l.get("pregame_script_conflict") is True and l.get("script_evidence_id"):
                f.add("game_script_conflict")
            if not f:
                f.add("normal_variance")
            flags.update(f)
            details.append({"leg":l,"flags":sorted(f)})
        structure = bool(flags & {"over_reach_vs_projection","game_script_conflict","leg_bloat","redundant_exposure"})
        projection = "projection_miss" in flags
        attribution = ("mixed" if structure and projection else "structure_signal" if structure else "projection_signal" if projection else "unresolved_or_variance") if losses else None
        rows.append({"slip_id":s["id"],"outcome":outcome,"flags":sorted(flags),"attribution":attribution,"details":details})
    lost=[r for r in rows if r["outcome"]=="loss"]
    attribution=Counter(r["attribution"] for r in lost)
    def rates(groups):
        return {k:{"counts":dict(v),"hit_rate":v["win"]/(v["win"]+v["loss"]) if v["win"]+v["loss"] else None} for k,v in groups.items()}
    return {"schema":"slip_construction_audit/1","rows":rows,"lost_count":len(lost),"attribution_counts":dict(attribution),"attribution_fraction":{k:v/len(lost) for k,v in attribution.items()},"slip_hit_rate_by_active_leg_count":rates(counts),"leg_hit_rate_by_cushion":rates(cushions),"causal_attribution":False}

def joint_frequency(draws):
    """Retrospective joint occurrence from synchronized boolean draws."""
    rows=list(draws)
    if not rows or not rows[0] or any(len(r)!=len(rows[0]) or any(type(x) is not bool for x in r) for r in rows):
        raise ValueError("aligned boolean draws required")
    return {"n":len(rows),"joint_frequency":sum(all(r) for r in rows)/len(rows),"marginal_frequencies":[sum(r[i] for r in rows)/len(rows) for i in range(len(rows[0]))]}

def learning_records(report, settled_at):
    timestamp(settled_at)
    for row in report["rows"]:
        if row["outcome"]!="loss":
            continue
        digest=hashlib.sha256(json.dumps(row,sort_keys=True,allow_nan=False).encode()).hexdigest()
        yield {"id":"slip-"+digest,"namespace":"slip_construction","status":"pending_validation","production_activation":False,"projection_weight_updates":False,"observed_at":settled_at,"evidence":row}
