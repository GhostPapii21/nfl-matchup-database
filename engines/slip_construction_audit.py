"""Retrospective slip diagnostics. No wager selection or projection mutation."""
from collections import Counter, defaultdict
import csv
from datetime import datetime
from math import isfinite
from pathlib import Path
import hashlib
import json

def timestamp(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timezone required")
    return t

def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x)

def _leg_bucket(count):
    return str(count) if count <= 6 else "7+"


def _exposure_key(leg):
    return (leg["event_id"], leg.get("player_id"), leg["market"], leg["direction"], leg.get("line"))


def audit(slips, low_probability=0.55, exposure_limit=2):
    """Thresholds are research heuristics, not validated causal rules."""
    slips = list(slips)
    if not 0 < low_probability < 1 or exposure_limit < 1:
        raise ValueError("invalid diagnostic thresholds")
    ids = set()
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
            if timestamp(s["settled_at"]) <= timestamp(l["kickoff"]):
                raise ValueError("settlement must follow kickoff")
            if l["direction"] not in ("over", "under", "home", "away", "yes", "no"):
                raise ValueError("invalid direction")
    rows = []
    counts = defaultdict(Counter)
    original_counts = defaultdict(Counter)
    cushions = defaultdict(Counter)
    exposures = Counter()
    same_time = Counter()
    previous_time = None
    for s in sorted(slips, key=lambda slip: timestamp(slip["placed_at"])):
        placed = timestamp(s["placed_at"])
        if placed != previous_time:
            exposures.update(same_time)
            same_time.clear()
            previous_time = placed
        for leg in s["legs"]:
            same_time[_exposure_key(leg)] += 1
        active = [l for l in s["legs"] if l["result"] not in ("push", "void")]
        losses = [l for l in active if l["result"] == "loss"]
        outcome = "loss" if losses else "win" if active else "void"
        counts[_leg_bucket(len(active))][outcome] += 1
        original_counts[_leg_bucket(len(s["legs"]))][outcome] += 1
        flags = set()
        details = []
        for l in active:
            direction = l["direction"]
            sign = 1 if direction == "over" else -1 if direction == "under" else None
            line, median, actual = (l.get(k) for k in ("line", "median", "actual"))
            p = l.get("probability")
            floor, ceiling = l.get("p25"), l.get("p75")
            bucket = "unknown"
            if sign is not None and all(number(x) for x in (line, median, floor, ceiling)) and floor <= median <= ceiling:
                safe = floor if sign == 1 else ceiling
                bucket = "floor" if sign*(line-safe)<=0 else "median" if sign*(line-median)<=0 else "ceiling_reach"
            cushions[bucket][l["result"]] += 1
            if l["result"] != "loss":
                continue
            f = set()
            if sign is None or not all(number(x) for x in (line, median, actual, p)):
                f.add("insufficient_evidence")
            else:
                if sign*(line-median)>0 and sign*(actual-median)>=0:
                    f.add("over_reach_vs_projection")
                if sign*(line-median)<=0 and sign*(actual-line)<0:
                    f.add("projection_miss")
                if p < low_probability and len(active)>=3 and len(losses)<=2:
                    f.add("leg_bloat")
                key = _exposure_key(l)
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
        rows.append({"slip_id":s["id"],"settled_at":s["settled_at"],"outcome":outcome,"flags":sorted(flags),"attribution":attribution,"details":details})
    lost=[r for r in rows if r["outcome"]=="loss"]
    attribution=Counter(r["attribution"] for r in lost)
    def rates(groups):
        return {k:{"counts":dict(v),"hit_rate":v["win"]/(v["win"]+v["loss"]) if v["win"]+v["loss"] else None} for k,v in groups.items()}
    return {"schema":"slip_construction_audit/1","rows":rows,"lost_count":len(lost),"attribution_counts":dict(attribution),"attribution_fraction":{k:v/len(lost) for k,v in attribution.items()},"slip_hit_rate_by_active_leg_count":rates(counts),"slip_hit_rate_by_original_leg_count":rates(original_counts),"leg_hit_rate_by_cushion":rates(cushions),"causal_attribution":False}

def joint_frequency(draws):
    """Retrospective joint occurrence from synchronized boolean draws."""
    rows=list(draws)
    if not rows or not rows[0] or any(len(r)!=len(rows[0]) or any(type(x) is not bool for x in r) for r in rows):
        raise ValueError("aligned boolean draws required")
    return {"n":len(rows),"joint_frequency":sum(all(r) for r in rows)/len(rows),"marginal_frequencies":[sum(r[i] for r in rows)/len(rows) for i in range(len(rows[0]))]}

def joint_from_archives(legs):
    """Measure joint success only within a shared, identified native execution."""
    fields = ("game_id", "execution_id", "input_hash", "method", "scenario", "seed")
    legs = list(legs)
    if not legs:
        raise ValueError("at least one leg archive is required")
    reference = tuple(legs[0].get(key) for key in fields)
    if any(value is None or value == "" for value in reference):
        raise ValueError("native draw provenance is missing")
    index = tuple(legs[0]["trial_ids"])
    if not index or len(set(index)) != len(index):
        raise ValueError("invalid or duplicate shared trial index")
    for leg in legs:
        if tuple(leg.get(key) for key in fields) != reference or tuple(leg["trial_ids"]) != index:
            raise ValueError("legs do not share an execution and ordered trial index")
        if len(leg["hits"]) != len(index):
            raise ValueError("leg results do not match shared trial count")
    return joint_frequency(zip(*(leg["hits"] for leg in legs)))


def learning_records(report, settled_at):
    timestamp(settled_at)
    for row in report["rows"]:
        if row["outcome"]!="loss":
            continue
        if timestamp(row["settled_at"]) != timestamp(settled_at):
            raise ValueError("learning timestamp must match the settled record")
        digest=hashlib.sha256(json.dumps(row,sort_keys=True,allow_nan=False).encode()).hexdigest()
        yield {"id":"slip-"+digest,"namespace":"slip_construction","status":"pending_validation","production_activation":False,"projection_weight_updates":False,"observed_at":settled_at,"evidence":row}

def historical_inventory(history_dir):
    """Count original recorded outcomes; retain unverifiable forecast or settlement evidence as missing."""
    root = Path(history_dir)
    tickets = {}
    sources = {}
    for filename in ("history_tickets.csv", "history_board_tickets.csv"):
        path = root / filename
        with path.open(newline="") as source:
            rows = [row for row in csv.DictReader(source) if row["sport"] == "NFL"]
        sources[filename] = {"nfl_rows": len(rows), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for row in rows:
            key = (row["date"], row["platform"], row["ticket"])
            if key in tickets:
                raise ValueError("duplicate historical ticket")
            tickets[key] = row
    recent = root / "slips_2026-12-06.csv"
    with recent.open(newline="") as source:
        recent_rows = list(csv.DictReader(source))
    sources[recent.name] = {"leg_rows": len(recent_rows),
                            "sha256": hashlib.sha256(recent.read_bytes()).hexdigest()}
    grouped = defaultdict(list)
    for row in recent_rows:
        grouped[row["slip_id"]].append(row)
    incomplete_legs = 0
    for slip_id, rows in grouped.items():
        counts = {row["slip_legs"] for row in rows}
        statuses = {row["slip_status"] for row in rows}
        if len(counts) != 1 or len(statuses) != 1:
            raise ValueError("conflicting original ticket metadata")
        declared = counts.pop()
        incomplete_legs += len(rows) != int(declared)
        tickets[("2026-12-06", "FD", slip_id)] = {
            "legs": declared, "status": statuses.pop()
        }
    totals = {k: Counter() for k in ["1", "2", "3", "4", "5", "6", "7+", "unknown"]}
    for ticket in tickets.values():
        count = ticket["legs"].strip()
        key = _leg_bucket(int(count)) if count.isdigit() and int(count) > 0 else "unknown"
        totals[key][ticket["status"]] += 1
    wins_and_losses = {}
    for key, outcomes in totals.items():
        settled = outcomes["won"] + outcomes["lost"]
        wins_and_losses[key] = outcomes["won"] / settled if settled else None
    return {
        "schema": "slip_construction_inventory/1",
        "namespace": "slip_construction",
        "sources": sources,
        "tickets": len(tickets),
        "recent_tickets": len(grouped),
        "recent_tickets_with_incomplete_leg_rows": incomplete_legs,
        "results_by_original_leg_count": {k: dict(v) for k, v in totals.items()},
        "recorded_win_rate_excluding_open_and_cashed": wins_and_losses,
        "verified_paired_forecasts": 0,
        "missing": ["locked original per-leg forecasts and probabilities", "stable leg/game identity",
                    "synchronized trial archives", "complete settlement terms and timestamps",
                    "complete promotion and stake records"],
        "causal_attribution": False,
        "projection_ready": False,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--history-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(historical_inventory(args.history_dir), indent=2, sort_keys=True))
