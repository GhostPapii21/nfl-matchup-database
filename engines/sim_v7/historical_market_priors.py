"""Leakage-safe NFL home/favorite/large-spread historical tendencies.

nflverse games.csv 'spread_line' = points HOME was favored by.
Home ATS margin = home_score - away_score - spread_line.
Only completed regular-season games with seasons strictly *before* the
requested prediction season are used. Published spread is a historical
closing-consensus proxy with unknown timestamp/book, not a bettable CLV quote.
"""
from __future__ import annotations
from pathlib import Path
import math
import pandas as pd

SOURCE="data/historical/nflverse/games.csv"
BANDS=[("small_0_2_5",0,2.5),("medium_3_6_5",3,6.5),
       ("large_7_9_5",7,9.5),("double_digit_10_plus",10,float("inf")),
       ("very_large_10_5_plus",10.5,float("inf"))]

def _rate(wins,losses,alpha=8):
    n=wins+losses
    if not n:return None
    return {"wins":int(wins),"losses":int(losses),"decisions":int(n),
            "raw_rate":round(wins/n,5),
            "smoothed_rate":round((wins+alpha)/(n+2*alpha),5),
            "strength":"STABLE_ENOUGH_FOR_DESCRIPTION" if n>=100
                       else "SMALL_SAMPLE_NOT_CALIBRATED"}

def _row(mask,success,nonpush):
    valid=mask & nonpush
    return _rate(int((valid & success).sum()),int((valid & ~success).sum()))

def evaluate(data:pd.DataFrame,forecast_season:int,lookback_seasons:int=10):
    needed={"season","game_type","home_score","away_score","spread_line","home_team","away_team"}
    if not needed.issubset(data):raise ValueError("missing nflverse game columns")
    g=data[(data.season>=forecast_season-lookback_seasons)
           &(data.season<forecast_season)&(data.game_type=="REG")].copy()
    g=g.dropna(subset=["home_score","away_score","spread_line"])
    if g.empty:raise ValueError("no prior-season completed games")
    # The schedule marks neutral-site/overseas designated-home fixtures too.
    home_margin=g.home_score-g.away_score
    spread=g.spread_line.astype(float)
    home_won=home_margin>0
    actual_tie=home_margin==0
    home_ats=home_margin-spread
    nonpush=home_ats!=0
    # Foreign/neutral-site games have designated home teams but no ordinary
    # home-field effect. Do not include them in HOME advantage diagnostics.
    real_home=(g["location"]=="Home") if "location" in g else pd.Series(True,index=g.index)
    home_fav=spread>0
    away_fav=spread<0
    fav_cover=((home_fav & (home_ats>0)) | (away_fav & (home_ats<0)))
    fav_won=((home_fav & home_won) | (away_fav & (home_margin<0)))
    not_tied=~actual_tie
    out={"status":"MEASURED_HISTORICAL_NOT_MODEL_CALIBRATION",
         "source":SOURCE,"source_spread_semantics":"positive = home favored",
         "book_close_timestamp":"UNAVAILABLE_CONSENSUS_PROXY",
         "forecast_season":forecast_season,"seasons_used":sorted(g.season.unique().astype(int).tolist()),
         "completed_regular_games":len(g),
         "true_home_games":int(real_home.sum()),"neutral_designated_home_games":int((~real_home).sum()),
         "overall":{
           "home_win":_row(real_home,home_won,not_tied),
           "home_ats":_row(real_home,home_ats>0,nonpush),
           "favorite_straight_up":_row(home_fav|away_fav,fav_won,not_tied),
           "favorite_ats":_row(home_fav|away_fav,fav_cover,nonpush),
           "home_favorite_straight_up":_row(home_fav & real_home,home_won,not_tied),
           "home_favorite_ats":_row(home_fav & real_home,home_ats>0,nonpush),
           "road_favorite_ats":_row(away_fav,home_ats<0,nonpush),
           "home_underdog_straight_up":_row(away_fav & real_home,home_won,not_tied),
           "home_underdog_ats":_row(away_fav & real_home,home_ats>0,nonpush)
         },"favorite_spread_bands":{},
         "not_a_script_signal":True,
         "warning":"Historical rates depend strongly on spread and team strength, not preordained wins; no evidence of a predetermined game script.",
         "no_in_sample_current_year_outcomes":True}
    for label,lo,hi in BANDS:
        band=(spread.abs()>=lo)&(spread.abs()<=hi)
        out["favorite_spread_bands"][label]={
          "favorite_straight_up":_row(band &(home_fav|away_fav),fav_won,not_tied),
          "favorite_ats":_row(band &(home_fav|away_fav),fav_cover,nonpush),
          "underdog_straight_up":_row(band &(home_fav|away_fav),~fav_won,not_tied),
        }
    return out

def load(forecast_season=2026,lookback_seasons=10,repo=None):
    root=Path(repo) if repo else Path(__file__).resolve().parents[2]
    return evaluate(pd.read_csv(root/SOURCE,low_memory=False),forecast_season,lookback_seasons)
