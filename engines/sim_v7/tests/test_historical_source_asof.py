"""Source selection uses manifest digest and refuses missing/mutated 2026 Week-12 data."""
import pytest
from engines.sim_v7 import data as D

def test_select_latest_only_for_nov30(monkeypatch,tmp_path):
    orig=D.PBP_FILES[2026]
    old=D.PBP_2026_FROZEN
    new=D.PBP_2026_UPDATED
    for rel in [old,new]:
        path=tmp_path/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b"test fixture")
    monkeypatch.setattr(D,"REPO",str(tmp_path))
    monkeypatch.setattr(D,"sha256_file",lambda path:D.PBP_2026_UPDATED_SHA256)
    try:
        assert D.configure_pbp_asof("2026-11-29")==old
        assert D.configure_pbp_asof("2026-11-30")==new
        assert D.configure_pbp_asof("2026-12-01")==new
    finally:
        D.PBP_FILES[2026]=orig

def test_refuse_missing_or_mismatched_new_history(monkeypatch,tmp_path):
    monkeypatch.setattr(D,"REPO",str(tmp_path))
    with pytest.raises(FileNotFoundError):
        D.configure_pbp_asof("2026-11-30")
    path=tmp_path/D.PBP_2026_UPDATED
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b"bad historical source")
    with pytest.raises(ValueError,match="SHA256"):
        D.configure_pbp_asof("2026-11-30")
