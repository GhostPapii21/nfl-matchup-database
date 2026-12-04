"""Corrupt current/future source rows and check the DAL-PHI research fit."""
from engines.sim_v7 import data as D, target_budget_model as M
from validate import pregame_players, role_multipliers

game = {"game_id":"2026_07_DAL_PHI","home":"PHI","away":"DAL","cutoff":"2026-10-26","fav":"PHI"}
ctx, _ = pregame_players(game)
roles = role_multipliers(game, ctx)
orig = D.load_pbp()
cut = orig.game_date >= game["cutoff"]
frozen = M.fit_from_plays(orig, "PHI", "DAL", game["cutoff"])
corrupted = orig.copy()
corrupted.loc[cut, "desc"] = "pass batted at line"
corrupted.loc[cut, "qb_hit"] = 1
corrupted.loc[cut, "complete_pass"] = 0
corrupted.loc[cut, "receiver_player_id"] = "__POISONED_FUTURE_ID__"
assert M.fit_from_plays(corrupted, "PHI", "DAL", game["cutoff"]) == frozen
try:
    D._CACHE["pbp"] = corrupted
    assert role_multipliers(game, ctx) == roles
finally:
    D._CACHE["pbp"] = orig
print(f"Future corruption guard PASS: {cut.sum()} mutated rows; unchanged model and role multipliers")
