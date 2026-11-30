"""CLI cutoff regression: frozen default must not change; Monday can opt in to fresh pregame history."""
from engines.sim_v7 import cli

def test_dated_run_accepts_explicit_cutoff(monkeypatch,tmp_path):
    baseline=cli.SOURCE_CUTOFF
    seen=[]
    monkeypatch.setattr(cli.D,"configure_pbp_asof",lambda cutoff: "synthetic-history.parquet")
    monkeypatch.setattr(cli,"simulate_game",lambda game_id,**kw: seen.append((game_id,cli.SOURCE_CUTOFF)) or {"records":[]})
    monkeypatch.setattr(cli,"write",lambda doc,out:str(tmp_path/"test.json"))
    try:
        assert cli.main(["run","--game","2026_12_CAR_TB","--n","1","--cutoff","2026-11-30","--out",str(tmp_path)])==0
        assert seen==[("2026_12_CAR_TB","2026-11-30")]
    finally:
        cli.SOURCE_CUTOFF=baseline

def test_frozen_default_and_reject_future_slate_cutoff(monkeypatch,tmp_path):
    baseline=cli.SOURCE_CUTOFF
    seen=[]
    monkeypatch.setattr(cli,"simulate_game",lambda game_id,**kw: seen.append(cli.SOURCE_CUTOFF) or {"records":[]})
    monkeypatch.setattr(cli,"write",lambda doc,out:str(tmp_path/"test.json"))
    try:
        assert cli.main(["run","--game","2026_12_NO_CIN","--n","1","--out",str(tmp_path)])==0
        assert seen==[baseline]
        import pytest
        with pytest.raises(SystemExit):
            cli.main(["run","--slate","2026-11-29","--cutoff","2026-12-01","--out",str(tmp_path)])
    finally:
        cli.SOURCE_CUTOFF=baseline
