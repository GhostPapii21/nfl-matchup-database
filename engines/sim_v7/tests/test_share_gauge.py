"""Share, range and rushing-defense gauges: conservation, the filter arithmetic, chronology and scope."""
import inspect
import re

import numpy as np
import pytest

from engines.sim_v7 import data as D
from engines.sim_v7 import engine as E
from engines.sim_v7 import opportunity_v6 as O6
from engines.sim_v7 import share_gauge as SG

CUT = "2026-11-29"


@pytest.fixture(scope="module")
def ctxs():
    return {t: D.team_context(t, CUT) for t in ("CIN", "NO")}


def rows(share, n=35.0, season=2026, snap=0.8, start=1):
    share = np.asarray(share, dtype=float)
    k = len(share)
    return dict(x=share * n, N=np.full(k, n), season=np.full(k, season), week_index=np.arange(start, start + k) + (season - 2024) * 22,
                snap=np.full(k, snap), team=np.array(["A"] * k), game=np.array([f"g{i}" for i in range(k)]))


# ---------------------------------------------------------------- arithmetic
def test_kalman_step_matches_the_closed_form():
    p = dict(q=0.001, s2=0.002, qs=0.01, P0=0.005, rev=0.5)
    m, v = SG.kalman_update(0.20, 0.005, 0.30, 40, p)
    R = 0.2 * 0.8 / 40 + 0.002
    k = 0.005 / (0.005 + R)
    assert m == pytest.approx(0.2 + k * 0.1) and v == pytest.approx((1 - k) * 0.005)
    assert SG.kalman_predict(0.2, 0.004, 0.1, 9, False, p) == pytest.approx((0.2, 0.004 + 0.001 * 6))      # capped at six weeks
    assert SG.kalman_predict(0.2, 0.004, 0.1, 30, True, p) == pytest.approx((0.15, 0.004 + 0.01 + 0.001))  # new season: once


def test_empirical_bayes_matches_the_closed_form():
    c = SG.CONSTANTS["target"]
    r = rows([0.2] * 4 + [0.3] * 3)
    s = SG.player_state(r, "target", "WR", 2026, r["week_index"][-1] + 1)
    role = SG.role_prior("target", "WR", 0.8)
    long = (c["K1"] * role + r["x"].sum()) / (c["K1"] + r["N"].sum())
    assert s["EB"] == pytest.approx((c["K2"] * long + r["x"][-5:].sum()) / (c["K2"] + r["N"][-5:].sum()))


def test_ewma_half_life():
    r = rows([0.0] * 8 + [0.4] * 4)      # half-life is four games, so four new games carry about half the weight
    s = SG.player_state(r, "target", "WR", 2026, r["week_index"][-1] + 1)
    assert s["EWMA"] == pytest.approx(0.4 * 0.5 / (1 - 0.5 ** 3), rel=1e-9)


def test_filter_follows_a_role_change_more_than_the_season_average():
    r = rows([0.05] * 7 + [0.6] * 3)
    s = SG.player_state(r, "carry", "RB", 2026, r["week_index"][-1] + 1)
    assert np.mean(r["x"] / r["N"]) < s["KF"] < 0.6


def test_a_player_with_no_history_gets_the_role_prior():
    s = SG.player_state(rows([]), "target", "WR", 2026, 50)
    assert s["n"] == 0 and s["KF"] == pytest.approx(SG.CONSTANTS["target"]["new"]["WR"])


# ---------------------------------------------------------------- conservation
@pytest.mark.parametrize("raw", [[0.3, 0.2, 0.1], [0.5, 0.4, 0.3], [0.0, 0.0, 0.2]])
def test_named_shares_plus_other_are_exactly_one(raw):
    s = SG.conserve_target(np.array(raw), ["WR", "TE", "RB"])
    other = 1.0 - s.sum()
    assert -1e-12 <= other <= 1 and (s >= 0).all() and s.sum() + other == pytest.approx(1.0, abs=1e-12)
    if sum(raw) > 1:
        assert np.allclose(s, np.array(raw) / sum(raw))


def test_every_draw_conserves_targets_and_carries(ctxs):
    for c in ctxs.values():
        for kind, ids in (("target", list(c.players.gsis[1:])), ("carry", list(c.players.gsis[1:]))):
            m = O6.means(c, ids, kind, {}, None)
            assert m.sum() <= 1 + 1e-12 and (m >= 0).all()
            p = O6.draw_shares(np.random.default_rng(0), m, kind, 4000, SG.kappas(c, ids, kind))
            assert np.allclose(p.sum(1), 1.0, atol=1e-9) and (p >= 0).all()
            assert np.allclose(p.mean(0)[:-1], m, atol=0.006)


def test_engine_run_conserves_team_totals(ctxs):
    game = dict(game_id="2026_12_NO_CIN", home="CIN", away="NO", cutoff=CUT, fav="CIN", implied={"CIN": 25.0, "NO": 20.0}, exclude=())
    run = E.run_cells(game, methods=("mc",), n=300, batch=3000, seed=3, log=lambda *_: None)
    for cell in run["results"]["mc"]["cells"].values():
        X = cell["X"]
        for t, c in run["ctxs"].items():
            skill = c.players.gsis[1:]
            assert np.array_equal(sum(X[f"{p}|tgt"] for p in skill) + X[f"{t}|other_targets"] + X[f"{t}|team_untargeted"], X[f"{t}|team_targets"])
            assert np.array_equal(sum(X[f"{p}|car"] for p in skill) + X[f"{t}|other_carries"], X[f"{t}|team_skill_designed"])
            assert np.allclose(sum(X[f"{p}|recyds"] for p in skill) + X[f"{t}|other_rec_yds"], X[f"{c.players.gsis.iloc[0]}|passyds"], atol=0.05)


def test_an_absent_backs_carries_go_to_the_other_backs_in_proportion():
    full = D.team_context("DET", CUT)
    backs = [p for p, pos in zip(full.players.gsis, full.players.pos) if pos in ("RB", "FB")]
    before = dict(zip(backs, O6.means(full, backs, "carry", {}, None)))
    lead = max(before, key=before.get)
    out = D.team_context("DET", CUT, exclude={lead})
    rest = [p for p, pos in zip(out.players.gsis, out.players.pos) if pos in ("RB", "FB")]
    after = dict(zip(rest, O6.means(out, rest, "carry", {}, None)))
    assert lead not in after and all(after[p] > before[p] for p in rest if p in before)
    kept = [p for p in rest if p in before and before[p] > 0]
    ratio = [after[p] / before[p] for p in kept]
    assert max(ratio) == pytest.approx(min(ratio), rel=1e-6)


def test_carry_gauge_starts_in_week_five(ctxs):
    assert SG.for_team("CIN", "2026-09-24", ("x",), set())["carry"]["status"] == "BEFORE_WEEK_5"
    assert ctxs["CIN"].gauge["carry"]["status"] == "OK"


# ---------------------------------------------------------------- ranges
def test_equal_concentration_is_the_dirichlet():
    m = np.array([0.3, 0.2, 0.1])
    p = O6.draw_shares(np.random.default_rng(1), m, "target", 200_000, np.full(3, O6.CONCENTRATION["target"]))
    assert np.allclose(p[:, :3].var(0), m * (1 - m) / 61, rtol=0.05)


def test_a_volatile_player_gets_a_wider_range_with_the_same_mean():
    m = np.array([0.25, 0.25, 0.15, 0.10])
    p = O6.draw_shares(np.random.default_rng(1), m, "target", 100_000, np.array([20.0, 100.0, 60.0, 60.0]))
    assert np.allclose(p[:, :4].mean(0), m, atol=0.002)
    sd = p.std(0)
    assert sd[0] > 1.8 * sd[1]
    want = m[:2] * (1 - m[:2]) / (np.array([20.0, 100.0]) + 1)
    assert np.allclose(p[:, :2].var(0), want, rtol=0.25)


def test_more_volatility_means_less_concentration():
    base = dict(D5=1.0, KFv=0.001, jump=0.0, n=16)
    calm = SG.concentration("target", 0.2, "WR", base, 0.0)
    for change in (dict(D5=6.0), dict(KFv=0.01), dict(jump=0.4), dict(n=2)):
        assert SG.concentration("target", 0.2, "WR", base | change, 0.0) < calm
    assert SG.concentration("target", 0.2, "WR", base, 0.25) < calm


# ---------------------------------------------------------------- rushing defense
def test_rush_defense_residual_is_small_and_shrinks_to_zero():
    r = SG.rush_ratings("2026-12-22")
    d = np.array(list(r["defense"].values()))
    assert len(d) == 32 and np.abs(d).max() < 0.6
    raw = np.array([r["raw"][t] for t in r["defense"]])
    assert (np.abs(d) < 0.75 * np.abs(raw)).all() and (d * raw > 0).all()
    assert SG.shrink_defense(0.0, 0) == 0
    n, mean = 300, 1.0
    level = n * mean / (SG.RUSH["K2"] + n)
    assert SG.shrink_defense(n * mean, n) == pytest.approx((SG.RUSH["K"] * level + n * mean) / (SG.RUSH["K"] + n))


def test_own_efficiency_is_shrunk_to_the_role_mean():
    r = SG.rush_ratings("2026-12-22")
    assert SG.own_rush(r, "nobody") == pytest.approx(r["role_mean"])
    assert all(3.0 < v < 6.0 for v in r["own"].values())


def test_defense_gauge_only_moves_backs_rushing_yards(ctxs, monkeypatch):
    game = dict(game_id="2026_12_NO_CIN", home="CIN", away="NO", cutoff=CUT, fav="CIN", implied={"CIN": 25.0, "NO": 20.0}, exclude=())

    def draw():
        return E.run_cells(game, methods=("mc",), n=200, batch=3000, seed=3, log=lambda *_: None)["results"]["mc"]["cells"]["competitive"]["X"]
    on = draw()
    monkeypatch.setattr(E, "RUSH_DEFENSE_GAUGE", False)
    off = draw()
    c = ctxs["CIN"]                           # drawn first, so the two runs share every earlier random number
    moved = 0
    for p, role in zip(c.players.gsis, c.players.role):
        for stat in ("tgt", "rec", "recyds", "car") if role != "QB" else ("att", "passyds"):
            assert np.array_equal(on[f"{p}|{stat}"], off[f"{p}|{stat}"])
        moved += role != "QB" and not np.array_equal(on[f"{p}|rushyds"], off[f"{p}|rushyds"])
    assert moved


# ---------------------------------------------------------------- chronology and scope
def test_future_games_cannot_change_a_forecast(monkeypatch):
    cut = "2026-11-08"
    before = SG.for_team("CIN", cut, tuple(D.team_context("CIN", cut).players.gsis), set())
    rush = SG.rush_ratings(cut)
    real = D.load_pbp()
    fake = real.copy()
    late = fake.game_date >= cut
    rng = np.random.default_rng(0)
    for c in ("rushing_yards", "receiving_yards"):
        fake.loc[late, c] = rng.normal(50, 20, late.sum())
    fake.loc[late, "receiver_player_id"] = fake.loc[late, "receiver_player_id"].sample(frac=1, random_state=1).to_numpy()
    fake.loc[late, "rusher_player_id"] = fake.loc[late, "rusher_player_id"].sample(frac=1, random_state=1).to_numpy()
    snaps = D.load_snap_share()
    dates = real.drop_duplicates("game_id").set_index("game_id").game_date
    fsnap = snaps.copy()
    fsnap.loc[fsnap.game_id.map(dates) >= cut, "snap"] = 0.01
    cache = {k: v for k, v in D._CACHE.items() if k in ("players",)}
    monkeypatch.setattr(D, "_CACHE", cache | {"pbp": fake, "snap_share": fsnap})
    after = SG.for_team("CIN", cut, tuple(before["ids"]), set())
    assert after == before
    assert SG.rush_ratings(cut) == rush


def test_a_two_way_player_listed_on_defense_keeps_his_receiving_history():
    pid = D.load_players().query("display_name == 'Travis Hunter'").gsis_id.iloc[0]
    assert D.load_players().set_index("gsis_id").position_group[pid] == "DB"
    got = SG.for_team("JAX", "2026-09-27", (pid,), set())["target"]
    assert got["kappa"][pid] > 5                       # no history would give the widest range allowed
    others = SG.for_team("JAX", "2026-09-27", (), set())["target"]["share"]
    assert pid not in others                           # only the engine can vouch that a defender runs routes


def test_same_day_and_unfinished_games_are_not_used():
    ids = frozenset(D.load_pbp()[lambda p: p.game_date < "2026-11-01"].game_id)
    a, b = SG.rush_ratings("2026-11-29", ids), SG.rush_ratings("2026-11-29")
    assert a["last_game_date"] < "2026-11-01" <= b["last_game_date"] < "2026-11-29"


def test_calendar_matches_the_schedule():
    g = D.load_pbp().drop_duplicates("game_id")
    got = [SG.week_of(d) for d in g.game_date]
    assert got == list(zip(g.season, g.week))


def test_rejected_inputs_are_absent():
    text = inspect.getsource(SG).split('"""', 2)[2].lower()
    for word in ("weather", "wind", "temp_", "roof", "ridge", "boosting", "gbr", "sklearn", "rank(", "opp_ypc", "spread_line"):
        assert not re.search(rf"\b{re.escape(word)}", text), word
    c = SG.CONSTANTS
    assert c["fit_seasons"] == (2024, 2025)
