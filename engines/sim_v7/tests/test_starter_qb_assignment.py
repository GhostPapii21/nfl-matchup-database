"""QB identities follow published pregame starters, not recent backup starts."""
from engines.input_manifest import WEEK12_REPLAY
from engines.sim_v7 import data as D
from engines.sim_v7.cli import game_config


def test_sea_sf_starters_override_recent_backup_starts():
    cfg,_=game_config("2026_12_SEA_SF", replay=WEEK12_REPLAY)
    assert cfg["starter_qbs"]=={"SEA":"Sam Darnold","SF":"Mac Jones"}
    for team,name in cfg["starter_qbs"].items():
        ctx=D.team_context(team,cfg["cutoff"],exclude=set(cfg["exclude"]),starter_qb=name)
        assert ctx.players.iloc[0]["name"]==name
        pid=ctx.players.iloc[0]["gsis"]
        # Game-resampling aggregates team QB events into the current named
        # starter instead of spuriously assigning their position zero.
        assert ctx.drives[f"{pid}|att"].sum()>25
        assert ctx.drives[f"{pid}|passyds"].sum()>100


def test_non_starter_last_three_qb_not_selected():
    cfg,_=game_config("2026_12_SEA_SF", replay=WEEK12_REPLAY)
    c=D.team_context("SEA",cfg["cutoff"],starter_qb="Sam Darnold")
    assert c.players.iloc[0].gsis=="00-0034869"
    assert not any(r["name"]=="Drew Lock" for r in c.players.to_dict("records"))
