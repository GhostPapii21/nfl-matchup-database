import json
import os

import numpy as np
import pandas as pd
import pytest

from engines.scenarios import conservation as C
from engines.scenarios import scenarios as S
from engines.scenarios.trials import arrays_hash, verify_receipts
from engines.scenarios.validate import crps


def test_script_and_scoring_classes_are_exhaustive_and_disjoint():
    m = np.arange(-40, 41)
    sc = S.script_class(m)
    assert set(sc) == {0, 1, 2, 3, 4}
    assert sc[m == 15][0] == 0 and sc[m == 14][0] == 1 and sc[m == 7][0] == 2 and sc[m == -7][0] == 2
    assert sc[m == -8][0] == 3 and sc[m == -15][0] == 4
    assert list(S.scoring_class([37, 38, 50, 51])) == [0, 1, 1, 2]
    assert (S.team_script(sc, "a") == 4 - sc).all()


def test_market_tilt_hits_targets_and_keeps_realizations_whole():
    rng = np.random.default_rng(0)
    h = rng.poisson(22, 5000).astype(float)
    a = rng.poisson(21, 5000).astype(float)
    w, info = S.market_tilt(h - a, h + a, 3.0, 46.5)
    assert info["ok"]
    assert abs(w @ (h - a) - 3.0) < 1e-2 and abs(w @ (h + a) - 46.5) < 1e-2
    assert abs(w.sum() - 1) < 1e-9 and (w > 0).all()
    w2, info2 = S.market_tilt(h - a, h + a, 500.0, 46.5)
    assert not info2["ok"] and np.allclose(w2, 1 / 5000)


def test_sensitivity_flags_event_living_in_a_rare_environment():
    env = np.array([0] * 100 + [1] * 900)
    x = np.where(env == 0, 100.0, 0.0)          # event happens only in the 10% environment
    s = S.sensitivity(x, 50, env, 2)
    assert abs(s["p"] - 0.1) < 1e-9 and s["narrow"] and s["span"] == pytest.approx(1.0)
    y = np.r_[np.ones(500), np.zeros(500)]
    s2 = S.sensitivity(y, 0.5, np.r_[np.zeros(500, int), np.ones(500, int)][np.random.default_rng(1).permutation(1000)], 2)
    assert not s2["narrow"]


def test_weighted_crps_matches_unweighted():
    x = np.random.default_rng(2).normal(30, 10, 800)
    from engines.dooe.walkforward import crps as c0
    assert crps(x, 33) == pytest.approx(c0(x, 33), rel=1e-9)
    assert crps(x, 33, np.ones(800)) == pytest.approx(c0(x, 33), rel=1e-9)
    # point mass: CRPS = |x - y|
    assert crps(np.full(10, 5.0), 8.0) == pytest.approx(3.0)


def _fake_dooe(n=50, bad=False):
    rng = np.random.default_rng(3)
    z = {}
    for s in ("h", "a"):
        pt = rng.integers(0, 6, (n, 4))
        pc = rng.integers(0, 6, (n, 3))
        z[f"dooe_{s}_p_targets"] = pt
        z[f"dooe_{s}_p_carries"] = pc
        z[f"dooe_{s}_targets"] = pt.sum(1).astype(float)
        z[f"dooe_{s}_designed"] = pc.sum(1).astype(float)
        z[f"dooe_{s}_pass_att"] = z[f"dooe_{s}_targets"] + 1
        z[f"dooe_{s}_dropbacks"] = z[f"dooe_{s}_pass_att"] + 2
        z[f"dooe_{s}_spikes"] = np.zeros(n)
        z[f"dooe_{s}_possessions"] = np.full(n, 11.0)
        z[f"dooe_{s}_rz_poss"] = np.full(n, 3.0)
        z[f"dooe_{s}_off_td"] = np.full(n, 2.0)
        z[f"dooe_{s}_third_att"] = np.full(n, 12.0)
        z[f"dooe_{s}_third_conv"] = np.full(n, 5.0)
        z[f"dooe_{s}_plays"] = np.full(n, 62.0)
        z[f"dooe_{s}_top_sec"] = np.full(n, 1800.0)
    if bad:
        z["dooe_h_targets"][0] += 1                 # a target that no player received
        z["dooe_a_top_sec"][1] = 4000.0             # 5800 s of possession in one game
    return z


def test_conservation_audit_catches_leaks():
    assert C.failures(C.audit_dooe(_fake_dooe())) == []
    bad = {p: v for p, v, n in C.failures(C.audit_dooe(_fake_dooe(bad=True)))}
    assert bad == {"h/targets_conserved": 1, "game/clock_total": 1}


def test_receipt_verification_detects_tampering(tmp_path):
    z = {"dooe_h_points": np.arange(10, dtype=np.float32), "sp_h_targets": np.ones(10)}
    meta = {"receipts": {"dooe": {"n": 10, "output_sha256": arrays_hash(z, "dooe_"), "code_sha256": "x"},
                         "sp": {"n": 10, "output_sha256": arrays_hash(z, "sp_"), "code_sha256": "x"}}}
    np.savez_compressed(tmp_path / "G.npz", **z)
    json.dump(meta, open(tmp_path / "G.json", "w"))
    r = verify_receipts(str(tmp_path), "G")
    assert r["dooe"]["verified"] and r["sp"]["verified"]
    z["dooe_h_points"][0] = 99
    np.savez_compressed(tmp_path / "G.npz", **z)
    assert not verify_receipts(str(tmp_path), "G")["dooe"]["verified"]


def test_slate_npz_adapter_and_card(tmp_path):
    from engines.scenarios.card import build, from_slate_npz
    n = 200
    rng = np.random.default_rng(4)
    arr = {"half_margin_home": rng.normal(0, 7, n).astype(np.float32)}
    for tm in ("AAA", "BBB"):
        for k in ("points", "possessions", "plays", "dropbacks", "targets", "pass_att", "designed", "rz_poss",
                  "off_td", "third_att", "third_conv", "top_sec", "spikes"):
            arr[f"{tm}|{k}"] = rng.poisson(20, n).astype(np.float32)
        arr[f"{tm}|top_sec"] = np.full(n, 1800.0, np.float32)
        arr[f"{tm}|p_targets"] = rng.poisson(5, (n, 3)).astype(np.int16)
        arr[f"{tm}|targets"] = arr[f"{tm}|p_targets"].sum(1).astype(np.float32)
        arr[f"{tm}|p_rec_yds"] = rng.gamma(2, 20, (n, 3)).astype(np.float32)
        arr[f"{tm}|p_carries"] = rng.poisson(8, (n, 2)).astype(np.int16)
        arr[f"{tm}|designed"] = arr[f"{tm}|p_carries"].sum(1).astype(np.float32)
        arr[f"{tm}|p_rush_yds"] = rng.gamma(2, 25, (n, 2)).astype(np.float32)
        arr[f"{tm}|players"] = np.array(["p1", "p2", "OTHER"])
        arr[f"{tm}|rushers"] = np.array(["r1", "OTHER"])
    path = tmp_path / "2026_16_AAA_BBB.V4_full.npz"
    np.savez_compressed(path, **arr)
    z, meta = from_slate_npz(str(path), "2026_16_AAA_BBB")
    assert meta["home"] == "BBB" and meta["players"]["h"] == ["p1", "p2", "OTHER"]
    c = build(z, meta, as_of=None)
    assert c["market_line"].startswith("no timestamped line")
    assert abs(sum(c["environments_raw"]["script"].values()) - 1) < 1e-3
    assert {r["stat"] for r in c["players"]} >= {"rec_yds", "rush_yds"}


def test_market_line_never_after_as_of():
    from engines.scenarios.market import PATH, line_as_of, quotes
    if not os.path.exists(PATH):
        pytest.skip("no odds history")
    q = quotes()
    gid = q.game_id.iloc[0]
    ko = q.loc[q.game_id == gid, "ko"].iloc[0]
    for lead in (10, 90, 600):
        r = line_as_of(gid, ko - pd.Timedelta(minutes=lead))
        if r:
            assert pd.Timestamp(r["spread_snapshot_utc"]) < ko - pd.Timedelta(minutes=lead)
            assert pd.Timestamp(r["total_snapshot_utc"]) < ko - pd.Timedelta(minutes=lead)
