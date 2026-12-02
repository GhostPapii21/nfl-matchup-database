"""Consolidate verified KC–LA scenario distributions without pooling engines or workloads."""
import argparse
import csv
import json
import gzip
from pathlib import Path

GAME = "2026_13_KC_LA"
OPP = {"pass_att", "pass_cmp", "targets", "receptions", "rush_att"}
PROD = {"pass_yds", "rec_yds", "rush_yds", "rush_rec_yds", "rec_explosive_20plus", "rush_explosive_10plus"}
TD = {"pass_td", "rec_td", "rush_td", "anytime_td", "touchdowns"}
FIELDS = ("personnel_case", "engine", "method", "mode", "script", "team", "player_id", "player_name", "position",
          "market", "group", "trial_scope", "n_series", "p05", "p10", "p25", "p50", "p75", "p90", "p95",
          "mean", "sd", "p_at_least_one_td", "source_cutoff", "calibration_status")

def records(root, case):
    for engine, rel in (("SIM V7", f"sim_v7/{GAME}.sim_v7.json"),
                        ("Spatial", f"sp/{GAME}.sp.json"), ("DOOE", f"dooe/{GAME}.dooe.json")):
        obj = json.loads((root / case / rel).read_text())
        for sk in ("records", "residual_records", "unconditional_records"):
            for r in obj.get(sk, ()):
                mark = r.get("market")
                group = "opportunity" if mark in OPP else "production" if mark in PROD else "touchdowns" if mark in TD else None
                if not r.get("player_id") or not group:
                    continue
                dist = r.get("distribution") or {}
                method = r.get("method")
                if method == "bias":
                    method = "bias (MC-derived; not independent)"
                script = r.get("scenario")
                if engine != "SIM V7":
                    scope = "engine draw subset count" if dist.get("trials") is not None else "conditional count unavailable"
                    n = dist.get("trials")
                elif script == "unconditional":
                    scope = "acceptance-weighted exhaustive mixture"
                    n = r.get("trial_count")
                else:
                    scope = "accepted cell trials"
                    n = r.get("trial_count")
                ptd = dist.get("mean") if mark == "anytime_td" else None
                if mark in TD and ptd is None:
                    ptd = (dist.get("p_over") or {}).get("0.5")
                row = {k:r.get(k) for k in ("mode", "team", "player_id", "player_name", "position", "source_cutoff", "calibration_status")}
                row.update(personnel_case=case, engine=engine, method=method, script=script, market=mark,
                           group=group, trial_scope=scope, n_series=n, p_at_least_one_td=ptd)
                for k in ("p05","p10","p25","p50","p75","p90","p95","mean","sd"):
                    row[k] = dist.get(k, dist.get("median") if k == "p50" else dist.get("p5") if k == "p05" else None)
                yield row

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--results",type=Path,required=True)
    p.add_argument("--verification",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--allow-partial",action="store_true")
    a=p.parse_args()
    verification=json.loads(a.verification.read_text())
    cases=list(verification["verified"])
    if len(cases) != 6 and not a.allow_partial:
        p.error("all six cases must be verified (or explicitly use --allow-partial)")
    if not cases:
        p.error("no verified cases")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    opener = gzip.open if a.out.suffix == ".gz" else open
    n=0
    with opener(a.out,"wt",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS); writer.writeheader()
        for case in cases:
            for row in records(a.results,case):
                writer.writerow(row); n+=1
    print(json.dumps({"rows":n,"verified_cases":len(cases),"game":GAME,"research_only":True,
                      "ceiling_columns":["p90","p95"],"scenario_weights_applied":False}))
if __name__ == "__main__":
    main()
