"""Cross-sport bookmaker closing-line value, line moves and public-split audit.

Historical bookmaker snapshots must have observed UTC capture times. "Close"
means last SAME-BOOK quote at most 30 minutes before verified kickoff, never a
post-kickoff price. Opening requires an observation >=4h before kickoff.
Research-only diagnostics; price movement is not evidence of a fixed script.
"""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import math

SPORTS={"NFL":"americanfootball_nfl","NBA":"basketball_nba",
        "NCAAF":"americanfootball_ncaaf","NCAAB":"basketball_ncaab",
        "WNBA":"basketball_wnba","MLB":"baseball_mlb"}

def _dt(s):
    try:return datetime.fromisoformat(str(s).replace("Z","+00:00")).astimezone(timezone.utc)
    except (ValueError,TypeError):return None

def american_decimal(odds):
    x=float(odds)
    if not math.isfinite(x) or abs(x)<100:raise ValueError("invalid American odds")
    return 1+x/100 if x>0 else 1+100/abs(x)

def implied_prob(odds):
    return 1/american_decimal(odds)

def fair_two_way(a,b):
    p,q=implied_prob(a),implied_prob(b)
    if p+q<=0:raise ValueError("invalid book pair")
    return p/(p+q)

def _valid_quotes(rows,kickoff,book,market,side):
    k=_dt(kickoff)
    if not k:raise ValueError("missing kickoff")
    valid=[]
    for r in rows:
        if r.get("book")!=book or r.get("market")!=market or r.get("side")!=side:
            continue
        ts=_dt(r.get("captured_utc"))
        if not ts or not ts<k or r.get("price_american") is None:
            continue
        if market in ("spread","total") and r.get("line") is None:
            continue
        # no no-vig assumptions from unrelated book or moment
        valid.append((ts,r))
    return sorted(valid,key=lambda a:a[0])

def _close_candidate(rows,kickoff,max_age_minutes=30):
    k=_dt(kickoff)
    if not rows:return None
    ts,quote=rows[-1]
    if k-ts > timedelta(minutes=max_age_minutes):return None
    return quote

def evaluate(rows,kickoff,book,market,side,entry_utc=None,
             min_open_lead_hours=4,max_close_age_minutes=30):
    """Evaluate one side of one two-way market; fail closed on missing close.

    CLV in spread points and total points has different polarity. Actual
    moneyline CLV uses closing no-vig probability and entry decimal payout.
    A spread/total with shifted points is not reducible to fair probability
    without the distribution at both strike lines.
    """
    if market not in ("moneyline","spread","total"):raise ValueError("market")
    if market=="total" and side not in ("Over","Under"):raise ValueError("total side")
    quotes=_valid_quotes(rows,kickoff,book,market,side)
    if not quotes:return {"status":"MISSING_ENTRY_OR_CLOSE","market":market,"book":book,"side":side}
    k=_dt(kickoff)
    openq=next((r for t,r in quotes if k-t>=timedelta(hours=min_open_lead_hours)),None)
    entry=next((r for t,r in quotes if t==_dt(entry_utc)),None) if entry_utc else openq
    close=_close_candidate(quotes,kickoff,max_close_age_minutes)
    out={"status":"UNVERIFIED","book":book,"market":market,"side":side,
         "open_available":openq is not None,"close_available":close is not None,
         "open":openq,"entry":entry,"close":close,
         "closing_definition":f"same-book latest pre-kickoff <= {max_close_age_minutes} minutes",
         "no_post_kickoff":True}
    if close is None or entry is None:
        out["status"]="MISSING_VALID_ENTRY_OR_CLOSE"
        return out
    if _dt(entry["captured_utc"])>_dt(close["captured_utc"]):
        out["status"]="REFUSED_ENTRY_AFTER_CLOSE";return out
    out["status"]="CLOSE_OBSERVED"
    # An early timestamped quote need not be the market's true opening.
    out["first_observed_quote_not_verified_market_open"]=True
    out["entry_decimal"]=round(american_decimal(entry["price_american"]),5)
    out["entry_price_american"]=entry["price_american"]
    out["closing_price_american"]=close["price_american"]
    if market=="spread":
        improvement=float(entry["line"])-float(close["line"])
        out["clv_points"]=round(improvement,3)
        out["interpretation"]="higher side handicap at entry is better; point value ignores juice"
    elif market=="total":
        improvement=(float(close["line"])-float(entry["line"])) if side=="Over" else (float(entry["line"])-float(close["line"]))
        out["clv_points"]=round(improvement,3)
        out["interpretation"]="Over: lower entry total better; Under: higher entry total better; point value ignores juice"
    else:
        # To verify an absolute fair-odds edge one must have the OPPOSITE side
        # closing quote from this bookmaker at the same capture timestamp.
        opposite=[r for r in rows if r.get("book")==book and r.get("market")==market
                  and r.get("side")!=side and r.get("captured_utc")==close.get("captured_utc")
                  and r.get("price_american") is not None]
        if not opposite:
            out["status"]="CLOSE_WITHOUT_MATCHED_TWO_WAY_PRICE"
            out["moneyline_clv_ev"]=None
            return out
        fair=fair_two_way(close["price_american"],opposite[0]["price_american"])
        out["closing_fair_probability"]=round(fair,6)
        out["moneyline_clv_ev"]=round(fair*(out["entry_decimal"]-1)-(1-fair),6)
        out["interpretation"]="positive EV at entry odds using no-vig closing market, not guaranteed realized profit"
    if float(entry["price_american"])!=float(close["price_american"]):
        out["price_changed"]=True
    if market!="moneyline":
        out["line_beats_close"]=out["clv_points"]>0
        out["economic_clv_ev"]=None
        # A price change can reverse the advantage of a favorable point move.
        # Only same-strike, same-book two-way closing odds support fair EV.
        if float(entry["line"])==float(close["line"]):
            opposite=[r for r in rows if r.get("book")==book and r.get("market")==market
                      and r.get("side")!=side and r.get("captured_utc")==close.get("captured_utc")
                      and (float(r.get("line"))==(-float(close["line"]) if market=="spread" else float(close["line"])))
                      and r.get("price_american") is not None and r.get("line") is not None]
            if opposite:
                fair=fair_two_way(close["price_american"],opposite[0]["price_american"])
                out["closing_fair_probability"]=round(fair,6)
                out["economic_clv_ev"]=round(fair*(out["entry_decimal"]-1)-(1-fair),6)
        out["beats_close"]=(
            out["economic_clv_ev"]>0 if out["economic_clv_ev"] is not None else
            out["clv_points"]>0 if float(entry["price_american"])==float(close["price_american"])
            else None)
        out["clv_interpretation"]=(
            "CERTIFIED_EV_SAME_STRIKE" if out["economic_clv_ev"] is not None else
            "POINTS_ONLY_EQUAL_JUICE" if out["beats_close"] is not None else
            "PRICE_AND_LINE_CHANGED_NO_CERTIFIED_EV")
    else:
        out["beats_close"]=out.get("moneyline_clv_ev") is not None and out["moneyline_clv_ev"]>0
    return out

def tickets_handle(bets_pct=None,handle_pct=None,source=None,asof_utc=None,book=None):
    if bets_pct is None or handle_pct is None:
        return {"status":"MISSING_VERIFIED_PUBLIC_SPLITS","money_share":None,
                "ticket_share":None,"large_bet_divergence":None}
    b,h=float(bets_pct),float(handle_pct)
    if not 0<=b<=100 or not 0<=h<=100 or not source or not _dt(asof_utc) or not book:
        return {"status":"REJECTED_SPLIT_PROVENANCE","money_share":None,
                "ticket_share":None,"large_bet_divergence":None}
    return {"status":"OBSERVED_SOURCE_SPECIFIC","money_share":h/100,
            "ticket_share":b/100,"large_bet_divergence":round((h-b)/100,4),
            "book":book,"source":source,"asof_utc":asof_utc,
            "note":"Ticket/handle divergence is not a validated sharp-money or outcome signal."}
