import pandas as pd

from dashboard import opportunity_recal as R


def _side():
    tab = {"20": .9, "40": .7, "60": .5, "70": .4, "80": .3, "90": .22, "100": .15, "120": .07}
    return {"offense": "CIN", "roles": {"receivers": [{"player_id": "x", "log": [{"week": w, "targets": 8} for w in range(1, 9)]}]},
            "opportunity": {"receivers": [{"player": "Ja'Marr Chase", "player_id": "x", "yards": dict(tab), "sim": {"targets_raw": 10.0}}],
                            "rushers": [{"player": "Chase Brown", "player_id": "y", "yards": {"70": .3, "80": .2, "100": .1}, "sim": {"carries_raw": 14.0}}]}}


def _snaps():
    return pd.DataFrame([{"team": "CIN", "player": "Ja'Marr Chase", "week": w, "offense_pct": .85, "offense_snaps": 60, "game_type": "REG"} for w in range(1, 9)])


def test_weights_load_and_apply_receivers_only():
    W = R.load()
    assert W and W["apply"] == ["rec"]
    sd = _side()
    R.attach(sd, _snaps(), 9, W)
    e = sd["opportunity"]["receivers"][0]
    assert "yards_sim" in e and e["recal"]["snap_share"] == 0.85
    ks = sorted(e["yards"], key=int)
    assert all(e["yards"][a] >= e["yards"][b] for a, b in zip(ks, ks[1:]))     # still monotone
    assert "yards_sim" not in sd["opportunity"]["rushers"][0]                    # backs keep the simulation


def test_no_snaps_falls_back_to_fill():
    W = R.load()
    p = R.adjust(W, "rec", {"80": .3}, 10.0, None, None, None)
    assert 0 < p["80"] < 1


def test_missing_weights_is_a_no_op():
    sd = _side()
    R.attach(sd, _snaps(), 9, {"thresholds": {}, "apply": []})
    assert "yards_sim" not in sd["opportunity"]["receivers"][0]
