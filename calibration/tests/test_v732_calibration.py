"""v7.3.2 calibrators, edge filters and committed evidence."""
import json

import numpy as np
import pandas as pd
import pytest

from calibration import v732_calibrators as C
from calibration import v732_edge as X
from calibration import v732_walkforward as W



def _sim(n=6000, slope=.4, icpt=-.2, seed=1):
    r = np.random.default_rng(seed)
    p = C.expit(r.normal(0, 1.2, n))
    return p, (r.random(n) < C.expit(icpt + slope * C.logit(p))).astype(float), np.full(n, 2025), np.full(n, 10)


@pytest.mark.parametrize("season,week", [(2026, 10), (2026, 15), (2027, 1)])
def test_fit_refuses_held_out_rows(season, week):
    p, y, s, w = _sim(50)
    s[-1], w[-1] = season, week
    for f in C.ProbabilityCalibrator.FAMILIES:
        with pytest.raises(C.LeakError):
            C.ProbabilityCalibrator(f).fit(p, y, s, w)
    with pytest.raises(C.LeakError):
        C.SpreadCalibrator("rec_yds").fit(np.ones((50, 100)), np.ones(50), np.ones(50), s, w)


def test_platt_recovers_known_distortion():
    c = C.ProbabilityCalibrator("platt").fit(*_sim(60000))
    assert c.params["slope"] == pytest.approx(.4, abs=.03)
    assert c.params["intercept"] == pytest.approx(-.2, abs=.03)


@pytest.mark.parametrize("family", C.ProbabilityCalibrator.FAMILIES)
def test_families_are_monotone_bounded_and_not_worse_in_sample(family):
    p, y, s, w = _sim()
    c = C.ProbabilityCalibrator(family).fit(p, y, s, w)
    q = c.predict(np.linspace(0, 1, 501))
    assert (np.diff(q) >= -1e-12).all() and q.min() > 0 and q.max() < 1
    if family != "raw":
        assert X.log_loss(c.predict(p), y).mean() < X.log_loss(p, y).mean()


def test_temperature_keeps_even_money_and_is_side_symmetric():
    c = C.ProbabilityCalibrator("temperature").fit(*_sim())
    p = np.array([.1, .3, .5, .8])
    assert c.predict([.5])[0] == pytest.approx(.5)
    assert c.predict(p) + c.predict(1 - p) == pytest.approx(np.ones(4))


def test_pav_and_isotonic_shrink():
    assert C.pav([1, 0, 1], [1, 1, 1]).tolist() == [.5, .5, 1]
    c = C.ProbabilityCalibrator("isotonic").fit([.2, .8], [0, 1], [2025] * 2, [1] * 2)
    assert np.abs(c.predict([.2, .8]) - .5).max() < .01      # two rows cannot move the forecast


@pytest.mark.parametrize("bad", [np.nan, -.1, 1.1, np.inf])
def test_bad_probabilities_are_refused(bad):
    with pytest.raises(ValueError):
        C.ProbabilityCalibrator("platt").fit([.5, bad], [0, 1], [2025] * 2, [1] * 2)


def test_crps_matches_a_direct_calculation():
    x = np.sort(np.random.default_rng(0).gamma(2, 20, 100))
    i = np.arange(1, 101)
    exact = np.abs(x - 33).mean() - np.sum((2 * i - 101) * x) / 100 ** 2
    assert C.crps_quantiles(x, [33.])[0] == pytest.approx(exact, rel=1e-9)


def test_spread_fit_recovers_overdispersion_and_identity_matches_raw():
    r = np.random.default_rng(3)
    med = r.uniform(40, 80, 1500)
    z = np.quantile(r.normal(size=200_000), C.LEVELS)
    q, y = med[:, None] + 20 * z, r.normal(med, 10)
    c = C.SpreadCalibrator("rec_yds").fit(q, med, y, np.full(1500, 2025), np.full(1500, 9))
    assert c.params["spread"] == pytest.approx(.5, abs=.06) and c.params["location"] == pytest.approx(1, abs=.02)
    same = C.SpreadCalibrator("rec_yds", {"location": 1.0, "spread": 1.0})
    assert same.p_over(q[:3], med[:3], med[:3]) == pytest.approx([.5] * 3, abs=.01)


def test_receptions_probability_respects_integer_counts():
    q = np.repeat([3., 4., 5., 6.], 25)[None]
    c = C.SpreadCalibrator("receptions", {"location": 1.0, "spread": 1.0})
    assert c.p_over(q, [4.5], [4.5])[0] == pytest.approx(.5)
    assert c.p_over(q, [4.5], [5.5])[0] == pytest.approx(.25)


def test_artifact_is_bound_to_its_engine(tmp_path):
    f = tmp_path / "c.json"
    C.save(f, {"rec_yds|platt": C.ProbabilityCalibrator("platt", {"intercept": 0., "slope": .5})})
    assert C.load(f, C.ENGINE)["rec_yds|platt"].predict([.5])[0] == pytest.approx(.5)
    with pytest.raises(C.EngineMismatch):
        C.load(f, "sim_v7.3.3-joint-td-capacity+gr-board-inputs")
    assert json.loads(f.read_text())["projection_ready"] is False


def _rows(**k):
    b = dict(gid="g1", pid="a", mk="rec_yds", week=11, book="fanduel", line=50.5, po=.52, pu=.52, y=1., mc=.6, gr=.6, share_cv=.1, p=.6)
    return pd.DataFrame([b | k])


def test_implied_odds():
    assert X.implied([-110, 150]) == pytest.approx([110 / 210, .4])
    with pytest.raises(ValueError):
        X.implied([50])


def test_pick_takes_best_side_and_book_once():
    r = pd.concat([_rows(), _rows(book="draftkings", po=.50), _rows(book="betmgm", po=.55)])
    b = X.pick_bets(r, "p")
    assert len(b) == 1 and b.book[0] == "draftkings" and b.side[0] == "over" and b.edge_model[0] == pytest.approx(.1)
    b = X.pick_bets(_rows(p=.3, mc=.4, gr=.6), "p")
    assert b.side[0] == "under" and b.win[0] == 0 and b.side_mc[0] == pytest.approx(.6) and b.side_gr[0] == pytest.approx(.4)


def test_one_sided_quotes_never_become_unders_and_unapproved_books_are_refused():
    assert X.pick_bets(_rows(pu=np.nan, p=.01), "p").side[0] == "over"
    with pytest.raises(ValueError):
        X.pick_bets(_rows(book="caesars"), "p")


def test_filters():
    b, cv = X.pick_bets(_rows(p=.56), "p"), {"rec_yds": .4}
    assert {f: len(X.apply_filter(b, f, cv)) for f in X.FILTERS} == {
        "ALL": 1, "AGREE": 1, "STABLE": 1, "FLOOR3": 1, "FLOOR5": 0, "AGREE_FLOOR3": 1, "AGREE_STABLE_FLOOR3": 1, "AGREE_UNDER": 0}
    assert len(X.apply_filter(X.pick_bets(_rows(share_cv=np.nan), "p"), "STABLE", cv)) == 0


def test_benjamini_hochberg_known_values():
    assert X.benjamini_hochberg([.01, .04, .03, .5]) == pytest.approx([.04, .16 / 3, .16 / 3, .5])


def test_bootstrap_resamples_games_not_rows():
    v, g = np.repeat([0., 1.] * 10, 200), np.repeat(np.arange(20), 200)
    a = X.game_bootstrap(v, g)
    assert a["ci95"][1] - a["ci95"][0] > .3            # 4,000 independent rows would give about .03
    assert X.game_bootstrap(v, g) == a


def test_verdict_needs_correction_unless_primary():
    r = dict(n=100, weeks=6, ci90=[.01, .1], ci95=[.005, .11], bh=.4)
    assert X.verdict(r) == "UNCORRECTED_ONLY" and X.verdict(r, primary=True) == "FULL_LIVE"
    assert X.verdict(r | {"bh": .05}) == "FULL_LIVE" and X.verdict(r | {"n": 29, "bh": .05}) == "TOO_FEW_BETS"
    assert X.verdict(r | {"ci95": [-.01, .1], "bh": .05}) == "PILOT" and X.verdict(r | {"ci90": [-.01, .1], "ci95": [-.02, .1]}) == "NO_EDGE"


def test_committed_inputs_are_clean():
    d, dist = W.load_inputs()
    ho = W.held_out(d)
    assert set(d[ho].book.dropna()) == set(X.BOOKS)
    assert set(d.season) == {2025, 2026} and sorted(d[ho].week.unique()) == [10, 11, 12, 13, 14, 15]
    assert not ((d.role == "QB") & d.mk.isin(("rush_yds", W.ALT))).any()
    assert d.y.isin((0, 1)).all() and d.loc[ho, "po"].between(0, 1, inclusive="neither").all()
    assert not d[~d.mk.isin((*W.GAMES, W.ALT))].duplicated([*X.KEY, "book"]).any()
    priced = d[ho & d.mk.isin(W.PROPS)]
    kickoff = pd.read_csv(sorted((W.OUT.parents[2] / "data/historical/nflverse").glob("games_2026_pulled_*.csv"))[-1]).set_index("game_id")
    ko = pd.to_datetime(kickoff.gameday + " " + kickoff.gametime).dt.tz_localize("America/New_York")
    assert (pd.to_datetime(priced.quote_utc, utc=True, format="ISO8601").values < priced.gid.map(ko).dt.tz_convert("UTC").values).all()


@pytest.mark.skipif(not W.have_dev25(), reason="2025 FanDuel closers are not in the repository")
def test_selection_ignores_held_out_rows(monkeypatch, tmp_path):
    """Scramble every held-out outcome and forecast: the chosen family and coefficients must not move."""
    before = {n: json.loads((W.OUT / n).read_text()) for n in ("SELECTION.json", "calibrators.json")}
    d, dist = W.load_inputs()
    ho, hd = W.held_out(d), W.held_out(dist)
    d.loc[ho, "y"], d.loc[ho, "ens"] = 1 - d.loc[ho, "y"], .99
    dist.loc[hd, "actual"] = 999.
    (tmp_path / "PREREGISTRATION.md").write_bytes((W.OUT / "PREREGISTRATION.md").read_bytes())
    monkeypatch.setattr(W, "OUT", tmp_path)
    monkeypatch.setattr(W, "load_inputs", lambda: (d, dist))
    W.select()
    after = {n: json.loads((tmp_path / n).read_text()) for n in before}
    assert W._close(after["calibrators.json"]["calibrators"], before["calibrators.json"]["calibrators"])
    for k in ("primary", "game_market_primary", "share_cv_max", "dev_walk_forward"):
        assert W._close(after["SELECTION.json"][k], before["SELECTION.json"][k])


def test_committed_results_do_not_claim_readiness():
    r = json.loads((W.OUT / "RESULTS.json").read_text())
    assert r["projection_ready"] is False and r["prereg_sha256"] == W.sha(W.OUT / "PREREGISTRATION.md") == W.PREREG_SHA
    assert r["selection"]["calibrators_sha256"] == W.sha(W.OUT / "calibrators.json")
    for grid in ("filters_primary", "filters_raw"):
        for k, c in r[grid]["cells"].items():
            if c["verdict"] in ("FULL_LIVE", "PILOT"):
                assert c["ci90"][0] > 0 and c["n"] >= X.MIN_BETS and c["weeks"] >= X.MIN_WEEKS, k
