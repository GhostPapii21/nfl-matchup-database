#!/usr/bin/env python3
"""Governance check for film/mechanism learning (refs NFL-98/99/100). Exit 0 = pass, 7 = fail.
usage: governance_check.py [--lessons PATH ...] [--games-dir DIR] [--governance PATH] [--report PATH]"""
import argparse, glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); FM = os.path.dirname(HERE)
def main(argv=None):
    ap = argparse.ArgumentParser()
    _g = os.path.join(FM, "FILM_LEARNING_GOVERNANCE.json")
    ap.add_argument("--governance", default=_g if os.path.exists(_g) else os.path.join(os.path.dirname(FM), "FILM_LEARNING_GOVERNANCE.json"))
    ap.add_argument("--lessons", nargs="*", default=[os.path.join(FM, "data_layer", "lessons_data_wk1_12.json"), os.path.join(FM, "film_lessons_wk1_12.json")])
    ap.add_argument("--games-dir", default=os.path.join(FM, "games"))
    ap.add_argument("--film-games", default=os.path.join(FM, "coverage", "film_games_wk1_12.json"))
    ap.add_argument("--report", default=os.path.join(FM, "GOVERNANCE_CHECK.json"))
    a = ap.parse_args(argv)
    G = json.load(open(a.governance)); S = G["lesson_schema"]; errs = []; lessons = []
    for p in a.lessons:
        if not os.path.exists(p): errs.append(f"missing lessons file {p}"); continue
        lessons += json.load(open(p))["lessons"]
    cover = {t: {"league": False, "teams": set()} for t in G["required_topics"]}
    for l in lessons:
        miss = [f for f in S["required_fields"] if f not in l]
        if miss: errs.append(f"{l.get('lesson_id')}: missing {miss}"); continue
        if l["status"] not in S["allowed_status"]: errs.append(f"{l['lesson_id']}: status {l['status']}")
        if l["applies_to_sims"] is not False: errs.append(f"{l['lesson_id']}: applies_to_sims must be false")
        if l["status"] == "insufficient_evidence" and not all(k in l for k in S["insufficient_evidence_requires"]): errs.append(f"{l['lesson_id']}: insufficient_evidence needs reason+needed_data")
        if l["status"] != "insufficient_evidence":
            if not l["evidence"] and not l.get("film_evidence"): errs.append(f"{l['lesson_id']}: no evidence")
            for e in l["evidence"]:
                if not all(e.get(k) for k in S["evidence_item_required"]): errs.append(f"{l['lesson_id']}: evidence lacks source/pulled")
            for e in l.get("film_evidence", []):
                if not all(k in e for k in S["film_evidence_item_required"]): errs.append(f"{l['lesson_id']}: film evidence lacks game/asset/timestamp/observation")
            if not l["sample_size"]: errs.append(f"{l['lesson_id']}: no sample_size")
        t = l["topic"]
        if t not in cover: continue
        sc = l["scope"]
        if sc.startswith("league"): cover[t]["league"] = True
        team = sc.split(":")[0].split("_vs_")[0]
        if team in G["teams"]: cover[t]["teams"].add(team)
        if "_vs_" in sc: cover[t].setdefault("pairs", set()).add(tuple(sc.split("_vs_")))
    gaps = {}
    for t, spec in G["required_topics"].items():
        g = []
        if not cover[t]["league"]: g.append("no league-level lesson")
        if spec.get("per_team"):
            m = sorted(set(G["teams"]) - cover[t]["teams"])
            if m: g.append(f"teams missing: {m}")
        for pr in spec.get("required_pairs", []):
            if tuple(pr) not in cover[t].get("pairs", set()): g.append(f"pair missing {pr}")
        if g: gaps[t] = g
    if os.path.exists(a.film_games):
        fg = json.load(open(a.film_games))
        have = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(a.games_dir, "*.json"))}
        nofile = [g for g in fg if g not in have]
        if nofile: errs.append(f"film games without per-game record: {nofile}")
    else:
        errs.append("film game list missing")
    ok = not errs and not gaps
    rep = {"pass": ok, "lessons": len(lessons), "topic_gaps": gaps, "errors": errs[:200], "n_errors": len(errs),
           "per_topic": {t: {"league": v["league"], "teams_covered": len(v["teams"])} for t, v in cover.items()}}
    json.dump(rep, open(a.report, "w"), indent=1)
    print(json.dumps({k: rep[k] for k in ("pass", "lessons", "n_errors")}), "gaps:", gaps)
    return 0 if ok else 7
if __name__ == "__main__":
    sys.exit(main())
