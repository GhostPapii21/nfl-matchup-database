
"""Write Week 14/15 E2E tables + edge-case stress results. Research only. Not validated. Not betting advice."""
import collections, csv, json, resource, time
from pathlib import Path
from slips import validation_2leg_pods as v

OUT = v.OUT
OUT.mkdir(exist_ok=True)
rosters = v.load_rosters()
summary = {}
for name, loader, wk in (("W14", v.load_week14, 14), ("W15", v.load_week15, 15)):
    rows, meta = loader()
    res = v.run_slate(name, rows, wk, rosters, None)
    pods = [v.pod_row(p) for p in res["valid_pods"]]
    with open(OUT / f"{name}_valid_pods.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pods[0].keys())); w.writeheader(); w.writerows(pods)
    slip_rows = [v.slip_row(s) for k in (5, 6, 7, 8) for s in res["slips"][k]]
    with open(OUT / f"{name}_assembled_slips.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(slip_rows[0].keys())); w.writeheader(); w.writerows(slip_rows)
    with open(OUT / f"{name}_rejected_pairs.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["game_id", "leg_a", "leg_b", "reasons"])
        for r in res["rejected"]:
            w.writerow([r["game_id"], r["legs"][0], r["legs"][1], ";".join(r["reasons"])])
    summary[name] = {
        "source": meta["source"], "n_legs": res["n_legs"], "n_games": res["n_games"],
        "leg_build_notes": res["leg_build_notes"], "valid_pods": len(res["valid_pods"]),
        "rejected_pairs": len(res["rejected"]), "rejected_reason_counts": res["rejected_reason_counts"],
        "archetypes": dict(collections.Counter(p.archetype for p in res["valid_pods"])),
        "slips_returned": {k: len(res["slips"][k]) for k in res["slips"]},
    }
    print("=====", name, json.dumps(summary[name]))
    print("-- top pods by joint EV")
    for p in pods[:6]:
        print(json.dumps(p))
    print("-- favorite_rb pods")
    for p in [p for p in pods if p["archetype"] == "favorite_rb_script"][:4]:
        print(json.dumps(p))
    for k in (5, 6, 7, 8):
        print(f"-- {k}-leg top slips")
        for s in res["slips"][k][:3]:
            print(json.dumps(v.slip_row(s)))
summary["maxrss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
json.dump(summary, open(OUT / "e2e_summary.json", "w"), indent=2)
print("maxrss MB", summary["maxrss_mb"])
