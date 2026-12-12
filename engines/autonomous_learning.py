"""Research-only learning ledger. Never mutates production parameters."""
import argparse
import hashlib
import json
import math
import sqlite3
from datetime import datetime
from pathlib import Path

def stamp(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timezone required")
    return t

def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, allow_nan=False).encode()).hexdigest()

def probability(p):
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("invalid probability")
    return p

def decimal_price(a):
    if not math.isfinite(a) or abs(a) < 100:
        raise ValueError("invalid American odds")
    return 1 + (100 / -a if a < 0 else a / 100)

def devig(a, b):
    x, y = 1 / decimal_price(a), 1 / decimal_price(b)
    return x / (x + y)

def freeze(row):
    kickoff = stamp(row["kickoff"])
    if not row["features"]:
        raise ValueError("missing feature provenance")
    for feature in row["features"]:
        if stamp(feature["observed_at"]) > stamp(row["forecast_at"]) or stamp(feature["observed_at"]) >= kickoff or not feature["source_hash"]:
            raise ValueError("unverified pregame feature")
    if stamp(row["forecast_at"]) >= kickoff:
        raise ValueError("late forecast")
    recall = row.get("lesson_recall")
    if recall is not None:
        if recall.get("silent_bypass") is not False or not recall.get("recall_id") or not recall.get("memory_hash"):
            raise ValueError("silent lesson bypass")
        if stamp(recall["recalled_at"]) > stamp(row["forecast_at"]):
            raise ValueError("recall after forecast")
        for lesson in recall.get("lessons") or []:
            if stamp(lesson["evidence_as_of"]) > stamp(row["forecast_at"]) and lesson.get("disposition") != "rejected":
                raise ValueError("lesson evidence after forecast")
    probability(row["p"])
    probability(row["baseline_p"])
    for q in row["quotes"]:
        if stamp(q["observed_at"]) > stamp(row["forecast_at"]) or stamp(q["observed_at"]) >= kickoff:
            raise ValueError("late quote")
        if q["market_id"] != row["market_id"]:
            raise ValueError("noncomparable market")
        decimal_price(q["american"])
    return digest(row)

def grade(row, result):
    key = freeze(row)
    if result["forecast_hash"] != key or stamp(result["observed_at"]) <= stamp(row["kickoff"]):
        raise ValueError("invalid outcome provenance")
    y = result["outcome"]
    if y not in (0, 1):
        raise ValueError("binary settled outcomes only")
    p, b = row["p"], row["baseline_p"]
    def loss(v):
        v = min(1-1e-12, max(1e-12, v))
        return -math.log(v if y else 1-v)
    quotes = row["quotes"]
    best = max(quotes, key=lambda q: decimal_price(q["american"])) if quotes else None
    return {"forecast_hash":key, "game_id":row["game_id"], "market_id":row["market_id"],
            "brier_delta":(p-y)**2-(b-y)**2, "logloss_delta":loss(p)-loss(b),
            "residual":y-p, "best_quote":best,
            "expected_roi":p*decimal_price(best["american"])-1 if best else None,
            "projection_ready":False}

def run(path, ledger):
    doc=json.loads(Path(path).read_text())
    with sqlite3.connect(ledger) as db:
        db.execute("CREATE TABLE IF NOT EXISTS learning (hash TEXT PRIMARY KEY, forecast TEXT NOT NULL, outcome TEXT NOT NULL, grade TEXT NOT NULL)")
        for item in doc:
            row, result=item["forecast"],item["result"]
            g=grade(row,result)
            vals=(g["forecast_hash"],json.dumps(row,sort_keys=True),json.dumps(result,sort_keys=True),json.dumps(g,sort_keys=True))
            old=db.execute("SELECT forecast,outcome,grade FROM learning WHERE hash=?",(vals[0],)).fetchone()
            if old and tuple(old)!=vals[1:]:
                raise ValueError("immutable ledger conflict")
            db.execute("INSERT OR IGNORE INTO learning VALUES (?,?,?,?)",vals)
        grades=[json.loads(x[0]) for x in db.execute("SELECT grade FROM learning")]
    return {"status":"RESEARCH_ONLY","graded":len(grades),"games":len({g["game_id"] for g in grades}),
            "mean_brier_delta":sum(g["brier_delta"] for g in grades)/len(grades) if grades else None,
            "mean_logloss_delta":sum(g["logloss_delta"] for g in grades)/len(grades) if grades else None,
            "projection_ready":False}

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",required=True)
    ap.add_argument("--ledger",required=True)
    a=ap.parse_args()
    print(json.dumps(run(a.input,a.ledger),allow_nan=False))
