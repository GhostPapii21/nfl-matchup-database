"""Keep Sunday pregame QB identity consistent across injury and roster sources."""
from engines.input_manifest import WEEK12_REPLAY
from engines.sim_v7.cli import game_config
from engines.sim_v7 import data as D

def test_ne_corrected_starter_and_maye_out():
    cfg,board=game_config("2026_12_NE_LAC", replay=WEEK12_REPLAY)
    assert cfg["starter_qbs"]["NE"]=="Tommy DeVito"
    assert "00-0039851" in cfg["exclude"]  # Drake Maye OUT
    c=D.team_context("NE",cfg["cutoff"],
       exclude=set(cfg["exclude"]),starter_qb="Tommy DeVito")
    assert c.players.iloc[0]["gsis"]=="00-0038476"
    assert c.players.iloc[0]["role"]=="QB"
    assert "Drake Maye" not in c.players.name.tolist()

def test_arizona_qb_not_same_named_skill_or_defensive_player():
    cfg,board=game_config("2026_12_WAS_ARI", replay=WEEK12_REPLAY)
    assert cfg["starter_qbs"]["ARI"]=="Josh Johnson"
    assert cfg["starter_qb_ids"]["ARI"]=="00-0026300"
    by_id=D.team_context("ARI",cfg["cutoff"],
       exclude=set(cfg["exclude"]),starter_qb_id=cfg["starter_qb_ids"]["ARI"])
    assert by_id.players.iloc[0]["gsis"]=="00-0026300"
    c=D.team_context("ARI",cfg["cutoff"],
       exclude=set(cfg["exclude"]),starter_qb="Josh Johnson")
    assert c.players.iloc[0]["gsis"]=="00-0026300"
    assert c.players.iloc[0]["pos"]=="QB"
    assert "00-0036799" not in c.players.gsis.tolist()
    assert "00-0037442" not in c.players.gsis.tolist()
