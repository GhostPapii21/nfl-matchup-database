"""Small native-npz example for the same blinded historical test config."""
from pathlib import Path
import os
import json
from engines.sim_v7 import engine as E, data as D
from engines.sim_v7.cli import _save_target_budgets
from validate import gamebook, role_multipliers, proxy_plan, pregame_players, digest, SCENARIOS

root = Path(__file__).parent
gid = "2026_07_DAL_PHI"
meta, _, _, _, _ = gamebook(gid)
game = {"game_id": gid, "home": "PHI", "away": "DAL", "fav": "PHI", "cutoff": meta["date_iso"]}
ctx, _ = pregame_players(game)
n, seed, batch = 1500, 20261129, 4500
for arm in ("native_neutral", "native_role_stress"):
    cfg = dict(game)
    if arm == "native_role_stress":
        cfg["breakout_proxy_plans"] = {t:proxy_plan(t, game, picks)
                                      for t,picks in role_multipliers(game,ctx).items() if picks}
    inputs = json.dumps(cfg,sort_keys=True).encode()
    run = E.run_cells(cfg, methods=("mc",), scenarios=SCENARIOS,n=n,seed=seed,batch=batch,
                      save_target_budgets=True,research_target_budget=True)
    out = root / os.environ.get("NATIVE_SAMPLE_SUBDIR", "sample_native") / arm
    receipt = _save_target_budgets(out,run,cfg,digest(inputs),seed,batch,D.provenance())
    if receipt["exported_cells"] != 8 or receipt["unavailable_cells"]:
        raise ValueError("incomplete sample archive")
    (out / "config.json").write_bytes(inputs)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
