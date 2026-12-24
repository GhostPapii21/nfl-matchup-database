"""Conserved opportunity: shares sum to one team, and an absent back's work stays in the backfield."""
import numpy as np
import pandas as pd
import pytest

from engines.sim_v7 import data as D
from engines.sim_v7 import engine as E
from engines.sim_v7 import opportunity_v6 as O6

CUT = "2026-12-08"


@pytest.fixture(scope="module")
def ctxs():
    return {t: D.team_context(t, CUT) for t in ("NO", "CIN")}


@pytest.fixture(scope="module")
def sim(ctxs):
    plans = {"NO": E.mc_team_plan(ctxs["NO"], ctxs["CIN"], 20.0), "CIN": E.mc_team_plan(ctxs["CIN"], ctxs["NO"], 26.0)}
    return E.mc_batch(ctxs, plans, 6000, np.random.default_rng(5))


def test_every_draw_reconciles(ctxs, sim):
    for t, c in ctxs.items():
        qb, ids = c.players.gsis.iloc[0], list(c.players.gsis[1:])
        targets = sum(sim[f"{g}|tgt"] for g in ids) + sim[f"{t}|other_targets"] + sim[f"{t}|team_untargeted"]
        assert np.array_equal(targets, sim[f"{qb}|att"])
        assert np.array_equal(sim[f"{qb}|att"] + sim[f"{t}|team_sacks"] + sim[f"{t}|team_scrambles"], sim[f"{t}|team_dropbacks"])
        carries = sum(sim[f"{g}|car"] for g in ids) + sim[f"{t}|other_carries"]
        assert np.array_equal(carries, sim[f"{t}|team_skill_designed"])
        yards = sum(sim[f"{g}|recyds"] for g in ids) + sim[f"{t}|other_rec_yds"]
        assert np.abs(yards - sim[f"{qb}|passyds"]).max() < 0.01


def test_shares_and_draws_sum_to_one(ctxs, monkeypatch):
    monkeypatch.setattr(O6, "TARGET_GAUGE", False)       # the fallback path; the gauge has its own conservation tests
    monkeypatch.setattr(O6, "CARRY_GAUGE", False)
    c = ctxs["CIN"]
    ids = list(c.players.gsis[1:])
    for kind in ("target", "carry"):
        m = O6.means(c, ids, kind, {}, None)
        assert 0.85 < m.sum() <= 1 - O6.OTHER[kind] + 1e-9     # the rest is the other bucket
        assert np.allclose(O6.draw_shares(np.random.default_rng(1), m, kind, 500).sum(1), 1)
    assert len(O6.means(c, [], "carry", {}, None)) == 0


def test_a_missing_back_leaves_his_carries_to_the_other_backs_in_proportion():
    raw, back = np.array([0.50, 0.20, 0.10, 0.04]), np.array([True, True, True, False])
    full = O6.carry_shares(raw, back, 0.95)
    out = O6.carry_shares(raw[1:], back[1:], 0.95)
    assert out[0] / out[1] == pytest.approx(2.0)                        # the 2:1 split between them is kept
    assert out[:2].sum() == pytest.approx(full[:3].sum(), abs=1e-9)     # and the room's total does not move
    assert out[2] == pytest.approx(full[3])                             # a receiver gains nothing from the injury


def test_missing_receiver_is_shared_in_proportion():
    out = O6.conserve([0.2, 0.1], 0.07)
    assert out.sum() == pytest.approx(0.93) and out[0] / out[1] == pytest.approx(2.0)


@pytest.mark.parametrize("bad", [[np.nan, 0.1], [-0.1, 0.2]])
def test_bad_shares_are_refused(bad):
    with pytest.raises(ValueError):
        O6.conserve(bad, 0.07)


def test_board_shares_and_workload_never_break_conservation(ctxs):
    c = ctxs["CIN"]
    ids = list(c.players.gsis[1:])
    m = O6.means(c, ids, "target", {i: {"share": 0.5} for i in ids[:4]}, {ids[0]: {"target": 3.0}})
    assert m.sum() <= 1 + 1e-9 and (m >= 0).all()


def test_volume_fit_reads_the_spread_and_falls_back_when_thin():
    rng = np.random.default_rng(0)
    g = pd.DataFrame({"date": np.repeat(pd.date_range("2025-01-01", periods=150).astype(str), 2), "team": ["A", "B"] * 150,
                      "opp": ["B", "A"] * 150, "spread": rng.normal(0, 5, 300), "game_id": np.repeat(np.arange(150), 2)})
    g["db"], g["skr"] = 36 - 0.3 * g.spread + rng.normal(0, 1, 300), 24 + 0.3 * g.spread + rng.normal(0, 1, 300)
    fit = O6.fit_volume(g)
    assert fit["coef"]["db"][3] == pytest.approx(-0.3, abs=0.05) and fit["coef"]["skr"][3] == pytest.approx(0.3, abs=0.05)
    assert O6.expected_volume(fit, "A", "B", 10)["skr"] > O6.expected_volume(fit, "A", "B", -10)["skr"]
    thin = O6.fit_volume(g.head(20))
    assert O6.expected_volume(thin, "A", "B", 10)["db"] == pytest.approx(g.head(20).db.mean())


def test_volume_and_history_never_see_the_cutoff_day(ctxs):
    played = {g for g, _ in ctxs["CIN"].played}
    assert played <= set(ctxs["CIN"].game_ids)
    pid = str(ctxs["CIN"].players.gsis.iloc[1])
    early, late = D.recent_games(pid, "recyds", "2026-10-01", 50), D.recent_games(pid, "recyds", CUT, 50)
    assert len(early) < len(late) and late[:len(early)] == early
    assert D.recent_games("nobody", "recyds", CUT) == []


def test_penalty_scrambles_are_not_dropbacks():
    p = D.load_pbp()
    g = p[(p.season == 2026) & (p.two_point_attempt != 1)]
    v = D._volume(g)
    assert v.scr.sum() == ((g.qb_scramble == 1) & (g.rush_attempt == 1)).sum() < (g.qb_scramble == 1).sum()
    assert np.array_equal(v.db, v.att + v.sk + v.scr)
