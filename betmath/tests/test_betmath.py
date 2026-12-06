import math

import pytest

from betmath import (american_to_decimal, clv, clv_two_way, decimal_to_american, devig, devig_additive,
                     devig_multiplicative, devig_power, devig_shin, ev_per_dollar, ev_with_push, implied_prob,
                     kelly_fraction, kelly_with_push, overround, prob_to_american, stake)
from betmath import keynumbers as kn

A = pytest.approx


# ------------------------------------------------------------------ conversions
def test_implied_prob_formulas():
    assert implied_prob(-110) == A(110 / 210)
    assert implied_prob(150) == A(100 / 250)
    assert implied_prob(-100) == implied_prob(100) == A(0.5)
    assert implied_prob(-300) == A(0.75)


@pytest.mark.parametrize("bad", [50, -99, 0, float("nan"), float("inf")])
def test_invalid_american(bad):
    with pytest.raises(ValueError):
        implied_prob(bad)


@pytest.mark.parametrize("o", [-1000, -250, -110, -100, 100, 120, 400, 2500])
def test_decimal_round_trip(o):
    back = decimal_to_american(american_to_decimal(o))
    assert back == A(o if o != -100 else 100)


def test_prob_to_american():
    assert prob_to_american(0.5) == A(100)
    assert prob_to_american(0.75) == A(-300)
    assert prob_to_american(0.2) == A(400)
    with pytest.raises(ValueError):
        prob_to_american(1.0)


# ------------------------------------------------------------------ de-vig
def test_overround_standard_juice():
    assert overround([implied_prob(-110)] * 2) == A(0.047619, abs=1e-6)


@pytest.mark.parametrize("method", ["multiplicative", "additive", "power", "shin"])
@pytest.mark.parametrize("prices", [(-110, -110), (-300, 250), (-150, 130), (110, 240, 280)])
def test_devig_sums_to_one(method, prices):
    p = devig(prices, method)
    assert sum(p) == A(1.0)
    assert all(0 < x < 1 for x in p)
    q = [implied_prob(o) for o in prices]
    assert all(pi < qi for pi, qi in zip(p, q))  # every method removes margin from each outcome


@pytest.mark.parametrize("method", ["multiplicative", "additive", "power", "shin"])
def test_devig_symmetric_market_is_fifty_fifty(method):
    assert devig((-110, -110), method) == [A(0.5), A(0.5)]


def test_multiplicative_known_value():
    p = devig((-120, 100))
    a, b = 120 / 220, 0.5
    assert p[0] == A(a / (a + b))


def test_power_and_shin_shade_longshots_more():
    prices = (-400, 300)
    m = devig(prices, "multiplicative")
    for meth in ("power", "shin"):
        p = devig(prices, meth)
        assert p[0] > m[0] and p[1] < m[1]


def test_power_satisfies_its_equation():
    q = [implied_prob(-400), implied_prob(300)]
    p = devig_power(q)
    # p_i = q_i ** k for a single k
    k0, k1 = math.log(p[0]) / math.log(q[0]), math.log(p[1]) / math.log(q[1])
    assert k0 == A(k1, rel=1e-6)


def test_shin_two_way_matches_closed_form_z():
    # Shin's model uses ONE insider share z for every outcome: recover z from each outcome and compare.
    q = [implied_prob(-250), implied_prob(200)]
    p = devig_shin(q)
    s = sum(q)
    # recover z from outcome 1 and check outcome 2 uses the same z
    def z_from(pi, qi):
        # solve p = (sqrt(z^2 + 4(1-z) q^2/S) - z) / (2(1-z)) for z by bisection
        lo, hi = 0.0, 0.5
        for _ in range(200):
            z = (lo + hi) / 2
            f = (math.sqrt(z * z + 4 * (1 - z) * qi * qi / s) - z) / (2 * (1 - z)) - pi
            lo, hi = (z, hi) if f > 0 else (lo, z)
        return z
    assert z_from(p[0], q[0]) == A(z_from(p[1], q[1]), abs=1e-6)


def test_devig_rejects_bad_input():
    with pytest.raises(ValueError):
        devig((-110,))
    with pytest.raises(ValueError):
        devig((-110, -110), "magic")
    with pytest.raises(ValueError):
        devig_multiplicative([0.5, 1.2])


def test_additive_clips_negative():
    p = devig_additive([0.97, 0.06])
    assert sum(p) == A(1) and min(p) > 0


# ------------------------------------------------------------------ EV and Kelly
def test_ev_per_dollar():
    assert ev_per_dollar(0.55, -110) == A(0.55 * (100 / 110) - 0.45)
    assert ev_per_dollar(implied_prob(-110), -110) == A(0.0, abs=1e-12)
    assert ev_per_dollar(0.4, 150) == A(0.0, abs=1e-12)


def test_ev_with_push():
    assert ev_with_push(0.45, 0.1, -110) == A(0.45 * (100 / 110) - 0.45)
    assert ev_with_push(0.55, 0.0, -110) == A(ev_per_dollar(0.55, -110))
    with pytest.raises(ValueError):
        ev_with_push(0.7, 0.4, -110)


def test_kelly_formula():
    b = 100 / 110
    assert kelly_fraction(0.55, -110) == A((b * 0.55 - 0.45) / b)
    assert kelly_fraction(0.5, 100) == A(0.0)
    assert kelly_fraction(0.4, -110) < 0
    assert kelly_with_push(0.55, 0.0, -110) == A(kelly_fraction(0.55, -110))


def test_stake_quarter_kelly_and_cap():
    full = kelly_fraction(0.55, -110)
    assert stake(0.55, -110, bankroll=1000) == A(1000 * 0.25 * full)
    assert stake(0.70, 100, bankroll=1000) == A(20.0)  # capped at 2%
    assert stake(0.40, -110, bankroll=1000) == 0.0
    with pytest.raises(ValueError):
        stake(0.55, -110, fraction=1.0)


# ------------------------------------------------------------------ CLV
def test_clv_two_way_signs():
    # close -120 / +100 -> fair 0.5217 / 0.4783
    good = clv_two_way(-105, -120, 100)
    assert good["beat_close"] and good["prob_points"] > 0 and good["pct"] > 0
    bad = clv_two_way(105, 100, -120)
    assert not bad["beat_close"] and bad["prob_points"] < 0 and bad["pct"] < 0
    fair = devig((-120, 100))[0]
    assert good["prob_points"] == A(fair - implied_prob(-105))
    assert good["pct"] == A(fair * american_to_decimal(-105) - 1)


def test_clv_with_push():
    r = clv(-110, 0.48, p_close_push=0.08)
    assert r["prob_points"] == A(0.48 / 0.92 - implied_prob(-110))
    assert r["pct"] == A(0.48 * (100 / 110) - 0.44)


# ------------------------------------------------------------------ key numbers (synthetic)
def _synthetic_games():
    games = []
    # 3-point favourites: margins cluster on 3 and 7
    for m, n in {3: 30, 7: 15, -3: 10, 1: 8, 4: 8, 10: 9, -7: 6, 14: 4, 0: 0, -1: 5, 6: 5}.items():
        games += [{"date": "2020-10-01", "spread": 3.0, "total_line": 44.0, "margin": m, "points": 44 + m % 5}] * n
    return games


def test_margin_pmf_is_distribution_and_symmetric():
    g = _synthetic_games()
    a = kn.margin_pmf(3, g)["pmf"]
    b = kn.margin_pmf(-3, g)["pmf"]
    assert sum(a.values()) == A(1.0)
    for m in range(-20, 21):
        assert a.get(m, 0) == A(b.get(-m, 0))


def test_key_number_push_and_half_point():
    g = _synthetic_games()
    p = kn.margin_pmf(3, g)["pmf"]
    s = kn.side_probs(p, -3)
    assert s["push"] == A(p[3]) and s["push"] > 0.1
    assert s["win"] + s["push"] + s["lose"] == A(1)
    # buying from -3 to -2.5 is worth far more than -4 to -3.5
    assert kn.half_point_value(p, -3)["gain_points"] > 2 * kn.half_point_value(p, -4)["gain_points"]
    assert kn.side_probs(p, -2.5)["push"] == 0


def test_total_probs():
    g = _synthetic_games()
    t = kn.total_pmf(44, g)["pmf"]
    o, u = kn.total_probs(t, 44.5, "over"), kn.total_probs(t, 44.5, "under")
    assert o["win"] == A(u["lose"]) and o["push"] == 0
    with pytest.raises(ValueError):
        kn.total_probs(t, 44.5, "sideways")


def test_calibrate_to_market_hits_target():
    g = _synthetic_games()
    p = kn.margin_pmf(3, g)["pmf"]
    r = kn.calibrate_to_market(p, -3, 0.52)
    s = kn.side_probs(r["pmf"], -3)
    assert s["win"] / (s["win"] + s["lose"]) == A(0.52, abs=1e-6)
    assert sum(r["pmf"].values()) == A(1.0)


def test_teaser_ev():
    leg = {"win": 0.75, "push": 0.0, "lose": 0.25}
    assert kn.teaser_ev([leg, leg], -120, "lose") == A(0.5625 * (100 / 120) - 0.4375)
    pushy = {"win": 0.7, "push": 0.05, "lose": 0.25}
    assert kn.teaser_ev([pushy, pushy], -120, "reduce") > kn.teaser_ev([pushy, pushy], -120, "lose")
    # one push in a 2-teamer, paid as a single at -110: hand-computed
    exp = 0.49 * (100 / 120) + 2 * 0.7 * 0.05 * (100 / 110) - (1 - 0.49 - 2 * 0.035 - 0.0025)
    assert kn.teaser_ev([pushy, pushy], -120, "reduce", {1: -110}) == A(exp)


def test_walk_forward_filter(tmp_path):
    csv = tmp_path / "g.csv"
    csv.write_text("season,game_type,gameday,spread_line,total_line,result,total\n"
                   "2020,REG,2020-09-10,3,44,3,47\n2020,REG,2020-12-01,3,44,7,41\n2021,REG,2021-09-10,3,44,,\n")
    assert len(kn.load_games(csv, min_season=2015)) == 2
    assert len(kn.load_games(csv, min_season=2015, before="2020-12-01")) == 1


# ------------------------------------------------------------------ key numbers (real history, if present)
@pytest.mark.skipif(not kn.GAMES_CSV.exists(), reason="nflverse games.csv not present")
def test_real_history_keeps_key_numbers():
    g = kn.load_games(before="2026-01-01")
    p = kn.margin_pmf(3, g)["pmf"]
    assert p[3] > 2 * p[2] and p[3] > 2 * p[4]  # 3 is a spike, not a smooth bump
    assert p[7] > p[8] and p[7] > p[5]
    assert kn.half_point_value(p, -3)["gain_points"] > 2 * kn.half_point_value(p, -4.5)["gain_points"]


def test_methods_and_bad_method():
    g = _synthetic_games()
    for meth in ("ratio", "kernel"):
        p = kn.margin_pmf(3, g, method=meth)["pmf"]
        assert sum(p.values()) == A(1.0)
        assert p[3] > p[2] and p[3] > p[4]
        t = kn.total_pmf(44, g, method=meth)["pmf"]
        assert sum(t.values()) == A(1.0)
    with pytest.raises(ValueError):
        kn.margin_pmf(3, g, method="smooth")


def test_ratio_keeps_mean():
    g = _synthetic_games()
    p = kn.margin_pmf(3, g)["pmf"]
    assert sum(k * v for k, v in p.items()) == A(3.0, abs=0.05)


def test_calibrate_total_to_market():
    g = _synthetic_games()
    t = kn.total_pmf(44, g)["pmf"]
    r = kn.calibrate_to_market(t, 44.5, 0.53, kind="total")
    o = kn.total_probs(r["pmf"], 44.5, "over")
    assert o["win"] / (o["win"] + o["lose"]) == A(0.53, abs=1e-6)
