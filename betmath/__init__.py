"""betmath: odds, de-vig, EV, Kelly, CLV and NFL key-number pricing.

One tested home for the betting math that is currently copied into several modules
(pregame/odds.py, calibration/clv_tracking.py, grading/core.py, engines/sim_v7/market_clv.py,
research/edge_2026/fair_price.py). Pure functions, standard library only except keynumbers.load_games
(pandas). Research only: nothing here places a bet or changes projection_ready.
"""
from .odds import (american_to_decimal, decimal_to_american, implied_prob, prob_to_american,
                   overround, devig, devig_multiplicative, devig_additive, devig_power, devig_shin)
from .ev import ev_per_dollar, ev_with_push, kelly_fraction, kelly_with_push, stake
from .clv import clv, clv_two_way
from .blend import blend_log_odds
from . import keynumbers

__all__ = ["american_to_decimal", "decimal_to_american", "implied_prob", "prob_to_american", "overround",
           "devig", "devig_multiplicative", "devig_additive", "devig_power", "devig_shin",
           "ev_per_dollar", "ev_with_push", "kelly_fraction", "kelly_with_push", "stake",
           "clv", "clv_two_way", "blend_log_odds", "keynumbers"]
