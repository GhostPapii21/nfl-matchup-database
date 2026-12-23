"""FanDuel/DraftKings bookmaker-aware, time-stamped price comparison.

Observed sportsbook prices are model inputs for *evaluation*, not labels or
calibrated win probabilities. Historical calibration needs separately captured
pregame prices and settled outcomes from past games. Exclude pushes correctly.
No arbitrage, betting recommendations or 'positive edge' claims when the model
is unvalidated, the quote is stale, or the lines/players do not match.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite

BOOKS=("fanduel","draftkings")
BOOK_MARKETS={
    "receptions":"receptions","receiving_yards":"rec_yds",
    "rushing_yards":"rush_yds","rushing_attempts":"rush_att",
    "passing_yards":"pass_yds","passing_tds":"pass_td",
    "passing_attempts":"pass_att","passing_completions":"pass_cmp",
    "targets":"targets","rush_rec_yards":"rush_rec_yds",
    "carries":"rush_att",
}


def _num(v):
    try:
        n=float(v)
        return n if isfinite(n) else None
    except (TypeError,ValueError):return None


def _dt(v):
    if not v:return None
    try:
        x=datetime.fromisoformat(str(v).replace("Z","+00:00"))
        return x.astimezone(timezone.utc)
    except (TypeError,ValueError):return None


def implied(american):
    o=_num(american)
    if o is None or o==0 or (-100<o<100):
        return None
    return 100/(o+100) if o>0 else (-o)/(-o+100)


def payout(american):
    p=implied(american)
    return (1-p)/p if p else None


def compare(prob_over,prob_under,prob_push,over_price,under_price):
    """One-unit EV at real offered price, and fair probability conditional on no push."""
    ps=[_num(x) for x in (prob_over,prob_under,prob_push)]
    if any(x is None or x<0 or x>1 for x in ps) or abs(sum(ps)-1)>0.00011:
        return {"status":"REJECTED_MODEL_PROBABILITIES"}
    p_o,p_u,p_t=ps
    io,iu=implied(over_price),implied(under_price)
    if io is None or iu is None:
        return {"status":"MISSING_VALID_BOTH_SIDES_PRICES"}
    v=io+iu
    if v<1:
        return {"status":"NEGATIVE_OVERROUND_REVIEW","overround":round(v-1,5)}
    o,u=payout(over_price),payout(under_price)
    no_push=1-p_t
    if no_push<=0:
        return {"status":"ALL_PUSH","p_push":p_t}
    return {
        "status":"RESEARCH_PRICE_COMPARISON",
        "offered_over_american":int(over_price),
        "offered_under_american":int(under_price),
        "book_raw_implied_over":round(io,6),
        "book_raw_implied_under":round(iu,6),
        "book_no_vig_over":round(io/v,6),
        "book_no_vig_under":round(iu/v,6),
        "book_hold":round(v-1,6),
        "model_over":round(p_o,6),"model_under":round(p_u,6),
        "model_push":round(p_t,6),
        "model_over_conditional_no_push":round(p_o/no_push,6),
        "model_under_conditional_no_push":round(p_u/no_push,6),
        "over_breakeven_no_push":round(io,6),
        "under_breakeven_no_push":round(iu,6),
        "over_probability_difference_vs_no_vig":round(p_o/no_push-io/v,6),
        "under_probability_difference_vs_no_vig":round(p_u/no_push-iu/v,6),
        "over_ev_per_dollar":round(p_o*o-p_u,6),
        "under_ev_per_dollar":round(p_u*u-p_o,6),
        "over_profit_if_win":round(o,6),
        "under_profit_if_win":round(u,6),
        "certainty":"UNVALIDATED_MODEL_NOT_A_BETTING_EDGE",
    }


def snapshot(board, game_id, *, now_utc=None):
    """Captures actual FanDuel and DK quotes; never crosses different handicap lines."""
    books=(board.get("books") or {}).get("markets") or {}
    now=now_utc or datetime.now(timezone.utc)
    raw=[]
    rejected=[]
    for key,market in books.items():
        kind,_,player=key.partition("|")
        if kind not in BOOK_MARKETS and kind not in ("total",):
            continue
        for book in BOOKS:
            q=(market.get("books") or {}).get(book)
            if not q:continue
            sides=q.get("prices") or {}
            quote_time=_dt(q.get("last_update"))
            source=q.get("source")
            line=_num(q.get("line"))
            reasons=[]
            if line is None:reasons.append("MISSING_LINE")
            if implied(sides.get("Over")) is None or implied(sides.get("Under")) is None:
                reasons.append("INVALID_SIDE_PRICES")
            if quote_time is None:reasons.append("MISSING_BOOK_TIMESTAMP")
            elif (now-quote_time).total_seconds()>21600:reasons.append("STALE_OVER_6H")
            elif (now-quote_time).total_seconds() < -60:reasons.append("FUTURE_TIMESTAMP")
            if source is None:reasons.append("MISSING_SOURCE_PROVENANCE")
            r={"book":book,"board_market":kind,"player":player or None,
               "market":BOOK_MARKETS.get(kind,kind),"line":line,
               "prices":sides,"last_update":q.get("last_update"),
               "source":source,"age_hours":round((now-quote_time).total_seconds()/3600,3) if quote_time else None,
               "quote_eligible":not reasons,"issues":reasons}
            (rejected if reasons else raw).append(r)
    return {"schema":"sim-v73-fanduel-draftkings-prices/1","game_id":game_id,
            "captured_at_utc":now.isoformat(),"quotes":raw,
            "ineligible_quotes":rejected,"eligible_count":len(raw),
            "ineligible_count":len(rejected)}


def evaluate(board,game_id,records,*,calibrated=False,now_utc=None):
    """Uses unconditional model probabilities at EXACT book+market+line matching quotes."""
    quotes=snapshot(board,game_id,now_utc=now_utc)
    model={}
    for row in records:
        if row.get("scenario")!="unconditional" or row.get("execution_status")!="OK":
            continue
        model[(row.get("player_name"),row.get("market"),row.get("method"))]=row
        if row.get("player_id") is None and row.get("market")=="total_points":
            model[(None,"total_points",row.get("method"))]=row
    out=[]
    for q in quotes["quotes"]+quotes["ineligible_quotes"]:
        matched=[]
        family_filter=None
        for meth in ("mc","bias","gr","ensemble"):
            row=model.get((q["player"],q["market"],meth))
            lp=next((x for x in (row or {}).get("line_probabilities",[])
                     if x.get("book")==q["book"] and _num(x.get("line"))==q["line"]),None)
            if lp:
                family_filter=lp.get("decision") or family_filter
                matched.append({"method":meth,**compare(lp.get("p_over"),lp.get("p_under"),
                        lp.get("p_push"),q["prices"].get("Over"),q["prices"].get("Under"))})
        if not matched:
            q_status="UNMATCHED_SIM_PLAYER_MARKET_OR_LINE"
        elif not q["quote_eligible"]:
            q_status="STALE_OR_INVALID_QUOTE"
        elif not calibrated:
            q_status="MODEL_UNVALIDATED_RESEARCH_ONLY"
        else:
            q_status="MODEL_VALIDATED_REQUIRES_PER_MARKET_HOLDOUT_AND_SETTLEMENT"
        out.append({**q,"comparisons":matched,"decision_status":q_status,
                    "mc_gr_filter":family_filter,
                    "actionable_edge":False})
    return {"schema":"sim-v73-price-aware-research/1","game_id":game_id,
            "quotes":out,"calibrated":calibrated,
            "actionable_bets":0,"notes":[
              "PASS_MC_GR_DISAGREE means Monte Carlo and Game Randomness are on opposite sides of the line. Agreement is not an edge.",
              "Use actual FanDuel/DraftKings Over/Under prices, line and same-book timestamps.",
              "No-vig line probability is market baseline, not model calibration.",
              "EV uses p(win)*net-profit minus p(loss), push returns stake.",
              "Only corresponding lines are compared; outdated lines are not current betting edges.",
              "Validate probability against chronological settled games at historically captured book prices."
            ]}
