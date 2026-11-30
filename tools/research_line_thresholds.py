"""Exact lines from the IMMUTABLE research snapshot for Monte Carlo diagnostics.

Not authenticated sportsbook odds. Never mutate roster, game simulations or
assign these observations to a fresh sportsbook timestamp.
"""
from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
GAME="2026_12_CAR_TB"
SNAPSHOT=Path(__file__).resolve().parents[1]/"research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json"
DIRECT_PUBLIC=Path(__file__).resolve().parents[1]/"research/market_locks/2026-11-30_CAR_TB_direct_public_offers_1752ET.json"
MARKETS={"receptions":"receptions","receiving_yards":"rec_yds","rushing_yards":"rush_yds",
         "rush_rec_yards":"rush_rec_yds","anytime_td":"anytime_td","rushing_attempts":"rush_att"}
def norm(x):
    a=" ".join(str(x or "").lower().replace(".","").split())
    if a in ("kenneth gainwell","kenny gainwell"):return "kenny gainwell"
    if a in ("chris godwin","chris godwin jr","chris godwin jr."):return "chris godwin"
    if a in ("ted hurst","ted hurst iii"):return "ted hurst"
    return a

@lru_cache(maxsize=4)
def load(game_id=GAME):
    if game_id!=GAME:return {}
    d=json.loads(SNAPSHOT.read_text())
    if d.get("game_id")!=game_id or d.get("official_book_lock") is not False:
        raise ValueError("research price reference identity/provenance mismatch")
    out={}
    for q in d.get("quoted_props") or []:
        mk=MARKETS.get(q.get("market"))
        if not mk:continue
        line=q.get("line")
        if not isinstance(line,(int,float)) or line<0:raise ValueError("invalid research line")
        out.setdefault((norm(q.get("player")),mk),set()).add(float(line))
    # Directly displayed public DK/FD lines are additional research thresholds.
    # No offer becomes an executable verified quote without its own book timestamp.
    if DIRECT_PUBLIC.is_file():
        newer=json.loads(DIRECT_PUBLIC.read_text())
        if (newer.get("game_id")!=game_id or newer.get("official_book_live_lock_certified") is not False
            or newer.get("per_quote_last_update_timestamp_verified") is not False):
            raise ValueError("direct public threshold provenance mismatch")
        for offer in newer.get("offers") or []:
            market=MARKETS.get(offer.get("market"))
            line=offer.get("threshold")
            if market is None:continue
            if (not isinstance(line,(int,float)) or line<0 or
                offer.get("book") not in ("fanduel","draftkings")):
                raise ValueError("bad direct public threshold")
            out.setdefault((norm(offer.get("player")),market),set()).add(float(line))
    return {k:tuple(sorted(v)) for k,v in out.items()}
def thresholds(player,market,game_id=GAME):
    return load(game_id).get((norm(player),market),())
