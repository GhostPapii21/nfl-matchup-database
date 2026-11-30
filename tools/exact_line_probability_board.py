"""Strict research-only exact-line probability lock.

Uses actual *unconditional simulated draws* already reduced to each exact threshold
in SIM V7 line_probabilities. Never manufactures probabilities from mean, p90,
normal approximations, implied sportsbook odds, or percentile interpolation.
A historical holdout calibrated to the exact version is mandatory for promotion.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
from datetime import datetime,timezone
from engines.sim_v7.engine import ENGINE_VERSION

MARKETS={"receptions":"receptions","receiving_yards":"rec_yds",
         "rushing_yards":"rush_yds","rush_rec_yards":"rush_rec_yds",
         "anytime_td":"anytime_td","rushing_attempts":"rush_att"}
REQUIRED_METHODS=("mc","gr") # bias sensitivity is derived, not independent

def name_key(x):
    x=" ".join(str(x or "").lower().replace(".","").replace("-"," ").split())
    return {"kenneth gainwell":"kenny gainwell","kenny gainwell":"kenny gainwell",
            "ted hurst iii":"ted hurst","ted hurst":"ted hurst",
            "thomas tremble":"tommy tremble","chris godwin jr":"chris godwin"}.get(x,x)

def implied(odds):
    if not isinstance(odds,(int,float)) or not math.isfinite(odds) or odds==0 or (-100<odds<100):return None
    return 100/(odds+100) if odds>0 else -odds/(100-odds)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def _prob(row, market, line):
    if market=="anytime_td":
        # distribution is Bernoulli (scored >=1 TD), not TD-count expectation.
        p=(row.get("distribution") or {}).get("mean")
        if not isinstance(p,(float,int)) or not 0<=p<=1:return None
        return {"p_over":float(p),"p_under":1-float(p),"p_push":0.0}
    lps=[p for p in row.get("line_probabilities") or []
         if isinstance(p.get("line"),(int,float)) and math.isclose(float(p["line"]),float(line),abs_tol=1e-7)]
    # Deduplicate research_reference and historical bookmaker-attributed thresholds,
    # requiring agreement across repeated independently calculated entries.
    if not lps:return None
    a=lps[0]
    if any(any(abs(float(p[k])-float(a[k]))>1e-7 for k in ("p_over","p_under","p_push")) for p in lps):return None
    v=[a.get(k) for k in ("p_over","p_under","p_push")]
    if not all(isinstance(z,(float,int)) and 0<=z<=1 for z in v) or abs(sum(v)-1)>.00011:return None
    return dict(zip(("p_over","p_under","p_push"),map(float,v)))

def generate(sim:dict,lock:dict, spatial:dict|None=None, dooe:dict|None=None, direct_public:dict|None=None):
    game=lock.get("game_id")
    if not game or sim.get("meta",{}).get("game",{}).get("game_id")!=game:
        raise ValueError("game identity mismatch")
    if sim["meta"].get("engine")!=ENGINE_VERSION:
        raise ValueError("exact engine mismatch")
    if lock.get("official_book_lock") is not False:
        raise ValueError("research reference mislabeled as direct sportsbook lock")
    records=sim.get("unconditional_records") or []
    index={}
    for r in records:
        if r.get("scenario")!="unconditional" or r.get("player_id") is None:continue
        key=(name_key(r.get("player_name")),r.get("market"),r.get("method"))
        if key in index:raise ValueError("duplicate model-player-method-market")
        index[key]=r
    extra={}
    for engine,doc,mode in (("sp",spatial,"matchup"),("dooe",dooe,None)):
        if doc is None: continue
        if (doc.get("meta") or {}).get("game_id") != game:
            raise ValueError(f"{engine} game identity mismatch")
        for row in doc.get("records") or []:
            if row.get("scenario")!="unconditional" or row.get("player_id") is None: continue
            if engine=="sp" and row.get("mode")!=mode: continue
            key=(name_key(row.get("player_name")),row.get("market"),engine,row.get("method"))
            if key in extra: raise ValueError("duplicate engine-player-method-market")
            extra[key]=row
    cal=sim["meta"].get("probability_calibration_gate") or {}
    if cal.get("eligible") is True:
        # A real eligible artifact may be used, but this output remains research
        # until every quote has a direct verified timestamp.
        cal_reasons=[]
    else:
        cal_reasons=list(cal.get("reasons") or ["NO_EXACT_ENGINE_SEALED_HOLDOUT"])
    # A direct public sportsbook page observation is a newer research quote
    # than an aggregator but still lacks individually verified offer update times.
    quotes=[dict(q,_source_type="ARCHIVED_RESEARCH_REFERENCE") for q in lock.get("quoted_props") or []]
    if direct_public is not None:
        if (direct_public.get("game_id")!=game or
            direct_public.get("official_book_live_lock_certified") is not False or
            direct_public.get("per_quote_last_update_timestamp_verified") is not False):
            raise ValueError("unverified direct-page observation provenance")
        grouped={}
        for offer in direct_public.get("offers") or []:
            if offer.get("side") not in ("over","under") or offer.get("book") not in ("fanduel","draftkings"):
                raise ValueError("unsupported direct sportsbook observation")
            key=(offer.get("player"),offer.get("market"),offer.get("book"),offer.get("threshold"))
            g=grouped.setdefault(key,{"player":offer.get("player"),"market":offer.get("market"),
                    "book":offer.get("book"),"line":offer.get("threshold"),
                    "_source_type":"DIRECT_PUBLIC_PAGE_UNVERIFIED_LAST_UPDATE",
                    "over_american":None,"under_american":None})
            field="over_american" if offer["side"]=="over" else "under_american"
            if g[field] is not None and g[field]!=offer.get("american"):
                raise ValueError("conflicting direct public prices")
            g[field]=offer.get("american")
        quotes.extend(grouped.values())
    out=[]
    for q in quotes:
        market=MARKETS.get(q.get("market"))
        if market is None:continue
        odds_o=q.get("over_american");odds_u=q.get("under_american")
        price_o=implied(odds_o);price_u=implied(odds_u)
        novig=price_o/(price_o+price_u) if price_o is not None and price_u is not None else None
        methods=[]
        for method in ("mc","gr","bias"):
            model=index.get((name_key(q.get("player")),market,method))
            if model is None:
                methods.append({"engine":"sim_v7","method":method,"status":"PLAYER_OR_MARKET_NOT_MODELED"})
                continue
            if (model.get("trial_count") or 0)<100000 or model.get("execution_status")!="OK":
                methods.append({"engine":"sim_v7","method":method,"status":"MODEL_EXECUTION_NOT_VERIFIED"})
                continue
            prob=_prob(model,market,q["line"])
            if prob is None:
                methods.append({"engine":"sim_v7","method":method,"status":"EXACT_DRAW_THRESHOLD_MISSING"})
                continue
            methods.append({"engine":"sim_v7","method":method,"status":"EXACT_SIMULATION_DRAW_PROBABILITY",
                            "trial_count":model["trial_count"],**prob,
                            "probability_delta_vs_novig":prob["p_over"]-novig if novig is not None else None})
        for engine,method in (("sp","sp"),("dooe","V3_dynamic"),("dooe","V4_full")):
            if engine=="sp" and spatial is None: continue
            if engine=="dooe" and dooe is None: continue
            model=extra.get((name_key(q.get("player")),market,engine,method))
            if not model:
                methods.append({"engine":engine,"method":method,"status":"PLAYER_OR_MARKET_NOT_MODELED"})
                continue
            if (model.get("trial_count") or 0)<100000:
                methods.append({"engine":engine,"method":method,"status":"MODEL_EXECUTION_NOT_VERIFIED"})
                continue
            dist=model.get("distribution") or {}
            if market=="anytime_td":
                value=dist.get("mean")
            else:
                probmap=dist.get("p_over") or {}
                value=probmap.get(str(float(q["line"])),probmap.get(str(q["line"])))
            if not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=1:
                methods.append({"engine":engine,"method":method,"status":"EXACT_DRAW_THRESHOLD_MISSING"})
                continue
            methods.append({"engine":engine,"method":method,
                            "status":"EXACT_SIMULATION_DRAW_PROBABILITY",
                            "trial_count":model["trial_count"],"p_over":float(value),
                            "p_under":1-float(value),"p_push":0.,
                            "probability_delta_vs_novig":float(value)-novig if novig is not None else None})
        out.append({"player":q.get("player"),"team":q.get("team"),"market":q.get("market"),
                    "quote_source_type":q.get("_source_type"),
                    "book":q.get("book"),"line":q.get("line"),"observed_over_american":odds_o,
                    "observed_under_american":odds_u,"over_implied":price_o,
                    "under_implied":price_u,"no_vig_over":novig,
                    "book_quote_timestamp_verified":False,
                    "independent_model_probabilities":methods})
    if not out:raise ValueError("no observed markets")
    total=sum(m["status"]=="EXACT_SIMULATION_DRAW_PROBABILITY" for q in out for m in q["independent_model_probabilities"])
    missing=sum(m["status"]!="EXACT_SIMULATION_DRAW_PROBABILITY" for q in out for m in q["independent_model_probabilities"])
    return {"schema":"CAR_TB_exact_line_research/1","game_id":game,
            "model_engine":ENGINE_VERSION,"observed_price_lock_kind":lock.get("lock_kind"),
            "quote_count":len(out),"exact_probabilities_available":total,
            "missing_exact_model_probabilities":missing,
            "price_lock_direct_verified":False,"calibration_certified":bool(cal.get("eligible",False)),
            "calibration_reasons":cal_reasons,"projection_ready":False,
            "bettable_edge_certified":False,"market_observation":lock.get("underlying_snapshot_observed_at"),
            "rows":out}

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--sim",type=Path,required=True)
    ap.add_argument("--market-lock",type=Path,required=True)
    ap.add_argument("--sp",type=Path)
    ap.add_argument("--dooe",type=Path)
    ap.add_argument("--direct-public",type=Path)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args(argv)
    result=generate(json.loads(a.sim.read_text()),json.loads(a.market_lock.read_text()),
                    json.loads(a.sp.read_text()) if a.sp else None,
                    json.loads(a.dooe.read_text()) if a.dooe else None,
                    json.loads(a.direct_public.read_text()) if a.direct_public else None)
    result["sim_artifact_sha256"]=sha(a.sim)
    result["price_snapshot_sha256"]=sha(a.market_lock)
    result["generated_utc"]=datetime.now(timezone.utc).isoformat()
    if a.direct_public: result["direct_public_snapshot_sha256"]=sha(a.direct_public)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("EXACT_LINE_PROBABILITY_AUDIT "+json.dumps({
        k:result[k] for k in ("quote_count","exact_probabilities_available",
        "missing_exact_model_probabilities","price_lock_direct_verified",
        "calibration_certified","calibration_reasons","bettable_edge_certified")},default=str))
    for q in result["rows"]:
        print("EXACT_LINE_PROBABILITY "+json.dumps({"player":q["player"],"market":q["market"],"book":q["book"],
                "line":q["line"],"no_vig_over":q["no_vig_over"],
                "model":q["independent_model_probabilities"]},separators=(",",":"),default=str))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
