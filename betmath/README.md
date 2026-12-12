# betmath

Tested odds, de-vig, EV, Kelly, CLV and key-number pricing. Research only.

```python
from betmath import implied_prob, devig, ev_per_dollar, stake, clv_two_way
from betmath import keynumbers as kn

devig([-120, 100], "shin")                 # fair probabilities (multiplicative | additive | power | shin)
stake(0.55, -110, bankroll=1000)           # 0.25 Kelly, capped at 2% of bankroll
clv_two_way(-105, close_ours=-120, close_theirs=100)   # prob points and % vs the de-vigged close

g = kn.load_games(before="2026-12-06")     # walk-forward: only games before this date
pmf = kn.margin_pmf(3, g)["pmf"]           # P(margin) for a 3-point favourite, key numbers kept
kn.side_probs(pmf, -3)                     # win / push / lose laying 3
kn.half_point_value(pmf, -3)               # value of buying -3 to -2.5
kn.teaser_leg(kn.margin_pmf(8, g)["pmf"], -8)          # 6-point teaser leg
```

Tests: `python3 -m pytest -q betmath/tests`. See AUDIT.md section 5 for the first key-number numbers.
