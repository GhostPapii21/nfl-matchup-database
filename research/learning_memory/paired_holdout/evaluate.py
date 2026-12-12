"""Score pre-admitted prospective forecast pairs; never authenticates publication itself."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import re
import statistics

SCHEMA = "independent-learning-pairs/1"
KEYS = ("game_id", "market_id")
IDENTITY = ("code_sha256", "base_configuration_sha256", "source_inputs_sha256",
            "personnel_sha256", "native_model", "seed", "trial_count")
CLASSES = ("under", "push", "over")
BOOTSTRAPS = 2000
SEED = 20261210


def clock(x):
    try:
        t = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return t.astimezone(timezone.utc) if t.utcoffset() is not None else None
    except (TypeError, ValueError, AttributeError):
        return None


def sha(x):
    return isinstance(x, str) and bool(re.fullmatch(r"[a-f0-9]{64}", x))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def member(base, r):
    if not isinstance(r, dict) or not isinstance(r.get("path"), str) or not sha(r.get("sha256")):
        raise ValueError("bad member reference")
    p = Path(r["path"])
    path = (base / p).resolve()
    if p.is_absolute() or not path.is_relative_to(base):
        raise ValueError("member path escapes bundle")
    raw = path.read_bytes()
    if not raw or digest(raw) != r["sha256"]:
        raise ValueError("missing or changed member")
    return raw


def admission(pair, excluded, freeze, base):
    gid, mid = (pair.get(k) for k in KEYS)
    if not isinstance(gid, str) or not gid or not isinstance(mid, str) or not mid:
        return "missing_identity", None
    if gid in excluded:
        return "selection_or_training_game", None
    ko, final = (clock(pair.get(k)) for k in ("actual_kickoff_utc", "official_final_utc"))
    if not ko or not final or not freeze < ko < final:
        return "missing_or_invalid_official_clocks", None
    try:
        observed = json.loads(member(base, pair.get("official_outcome_receipt")))
        arms = [json.loads(member(base, pair.get(k))) for k in ("baseline", "learning")]
    except (ValueError, OSError, TypeError):
        return "unverified_member_bytes", None
    if (not isinstance(observed,dict) or observed.get("game_id") != gid or observed.get("market_id") != mid
            or observed.get("official_outcome") != pair.get("official_outcome")
            or clock(observed.get("actual_kickoff_utc")) != ko or clock(observed.get("official_final_utc")) != final):
        return "outcome_receipt_identity_or_class_mismatch", None
    if not all(isinstance(a, dict) for a in arms):
        return "bad_arm", None
    b, a = arms
    if ((b.get("arm"), a.get("arm")) != ("baseline", "learning")
            or any(x.get("game_id") != gid or x.get("market_id") != mid or x.get("scope") != "unconditional"
                   or x.get("execution_status") != "OK" for x in arms)):
        return "bad_arm_identity_or_status", None
    if any(b.get(k) != a.get(k) for k in IDENTITY):
        return "different_replay_inputs", None
    if (any(not sha(b.get(k)) for k in IDENTITY[:4])
            or not isinstance(b.get("native_model"), str) or not b["native_model"]
            or any(type(b.get(k)) is not int for k in ("seed", "trial_count")) or b["trial_count"] < 1):
        return "incomplete_replay_identity", None
    pubs = [clock(pair[k].get("authenticated_first_publication_utc")) for k in ("baseline","learning")]
    issued = [clock(x.get("issued_at_utc")) for x in arms]
    if any(not p or not f or not freeze <= f <= p < ko for p, f in zip(pubs,issued)):
        return "unverified_pregame_publication", None
    features = [clock(x.get("latest_source_available_utc")) for x in arms]
    if any(not t or t > f for t,f in zip(features,issued)):
        return "unavailable_forecast_inputs", None
    ls = a.get("applied_lessons")
    if b.get("applied_lessons") != [] or not isinstance(ls,list) or not ls:
        return "no_independent_applied_learning", None
    lesson_ids = set()
    for lesson in ls:
        lid = lesson.get("lesson_id") if isinstance(lesson,dict) else None
        if not sha(lid) or lid in lesson_ids or lesson.get("chronology_basis") != "verified_actual_clocks":
            return "unverified_lesson_chronology", None
        avail = [clock(lesson.get(k)) for k in ("latest_selection_outcome_utc",
                 "selection_source_available_utc", "authenticated_first_activation_utc")]
        if any(not t for t in avail) or not avail[0] <= avail[1] <= avail[2] <= freeze:
            return "late_or_unverified_lesson_activation", None
        try:
            activation = json.loads(member(base, lesson.get("activation_receipt")))
        except (ValueError, OSError, TypeError):
            return "unverified_lesson_activation_bytes", None
        fields=("lesson_id","chronology_basis","latest_selection_outcome_utc","selection_source_available_utc",
                "authenticated_first_activation_utc","selection_game_ids")
        if not isinstance(activation,dict) or any(activation.get(k)!=lesson.get(k) for k in fields):
            return "lesson_activation_receipt_mismatch", None
        selected_games = lesson.get("selection_game_ids")
        if not isinstance(selected_games,list) or not selected_games or any(x not in excluded for x in selected_games if isinstance(x,str)) or any(not isinstance(x,str) for x in selected_games):
            return "incomplete_selection_exclusion", None
        lesson_ids.add(lid)
    outcome = pair.get("official_outcome")
    if not isinstance(outcome,str) or outcome not in CLASSES:
        return "unverified_outcome_class", None
    ps=[]
    for x in arms:
        p=x.get("exact_probabilities")
        if (not isinstance(p,dict) or set(p)!=set(CLASSES)
                or any(type(v) not in (int,float) or not math.isfinite(v) or not 0 <= v <= 1 for v in p.values())
                or not math.isclose(sum(p.values()),1,rel_tol=0,abs_tol=1e-8)):
            return "invalid_exact_distribution", None
        ps.append(p)
    def losses(p):
        return (sum((p[k] - (k==outcome))**2 for k in CLASSES),
                -math.log(max(p[outcome],1e-12)))
    return ("eligible_no_probability_effect" if ps[0] == ps[1] else "eligible"), tuple(losses(x) for x in ps)


def evaluate(doc, base):
    if doc.get("schema")!=SCHEMA:
        raise ValueError("unsupported schema")
    freeze=clock(doc.get("authenticated_experiment_freeze_utc"))
    excluded=doc.get("selection_or_training_game_ids")
    pairs=doc.get("pairs")
    if not freeze or not isinstance(excluded,list) or not excluded or any(not isinstance(g,str) or not g for g in excluded) or not isinstance(pairs,list):
        raise ValueError("missing experiment freeze, selection history or pairs")
    if any(not isinstance(p,dict) for p in pairs):
        raise ValueError("pairs must be objects")
    keys=[tuple(str(p.get(k)) for k in KEYS) for p in pairs]
    multiplicity=Counter(keys)
    reasons, by_game = Counter(), defaultdict(list)
    for key,pair in zip(keys,pairs):
        reason, score=("duplicate_market_pair",None) if multiplicity[key]>1 else admission(pair,set(excluded),freeze,base)
        reasons[reason]+=1
        if score:
            by_game[key[0]].append(score)
    result = {"schema":"independent-learning-pairs-result/1","projection_ready":False,
              "publisher_authentication":"external trust required: pinned admission manifest and artifacts do not authenticate their clock claims",
              "candidates":len(pairs),"games":len(by_game),"admission":dict(sorted(reasons.items())),
              "status":("research_scored_no_promotion" if reasons["eligible"] else
                        "no_actual_probability_effect" if by_game else "no_independently_admitted_applied_pairs"),
              "metrics":None}
    if not by_game:
        return result
    result["metrics"]={}
    for i,key in enumerate(("three_way_brier","log_loss")):
        # Equal weight to games, then to the paired markets within a game.
        g=[[statistics.mean(row[arm][i] for row in rows) for arm in (0,1)]
           for _,rows in sorted(by_game.items())]
        improvement=[x-y for x,y in g]
        lo=hi=None
        if len(g)>1:
            rng=random.Random(SEED)
            draws=sorted(statistics.mean(rng.choices(improvement,k=len(g))) for _ in range(BOOTSTRAPS))
            lo,hi=draws[49],draws[1949]
        result["metrics"][key]={"baseline":statistics.mean(v[0] for v in g),
            "learning":statistics.mean(v[1] for v in g),"improvement":statistics.mean(improvement),
            "game_cluster_bootstrap_95pct":[lo,hi]}
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256",required=True)
    args=parser.parse_args()
    try:
        raw=args.manifest.read_bytes()
        if digest(raw)!=args.manifest_sha256:
            raise ValueError("admission manifest digest mismatch")
        print(json.dumps(evaluate(json.loads(raw),args.manifest.resolve().parent),indent=2,allow_nan=False))
    except (ValueError,OSError,AttributeError,TypeError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
