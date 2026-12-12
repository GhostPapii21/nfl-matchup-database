"""Write receiver_breakdown.csv / .json / .md for one game."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

from . import core, data
from .render import to_markdown

DEFAULT_OUT = core.ROOT / "pregame" / "packets"


def _cutoff(game_id, cutoff, src):
    if cutoff:
        return date.fromisoformat(str(cutoff))
    g = src["games"]
    gd = g[g.game_id == game_id].gameday
    if gd.empty:
        raise SystemExit(f"{game_id} not in schedule; pass --cutoff")
    return date.fromisoformat(str(gd.iloc[0])[:10])          # default: the game's own date (only earlier games count)


def run_for_game(game_id: str, cutoff: str | None = None, out_dir: str | None = None, data_dir: str | None = None,
                 fetch: bool = False, lines_csv: str | None = None, src: dict | None = None, sim: dict | None = None,
                 prefix: str = "") -> dict:
    """Build and write the three files. Returns {"csv":..., "json":..., "md":..., "rows": n}. Never touches projection_ready."""
    season, *_ = core.parse_game_id(game_id)
    src = src or data.load(season, data_dir=data_dir, fetch=fetch)
    co = _cutoff(game_id, cutoff, src)
    rows, meta = core.build_game(game_id, co, src, lines_csv=lines_csv, sim=sim)
    out = Path(out_dir) if out_dir else DEFAULT_OUT / game_id
    out.mkdir(parents=True, exist_ok=True)
    flat = []
    for r in rows:
        f = dict(r)
        f["defenders_primary"] = json.dumps(r["defenders_primary"]) if r["defenders_primary"] is not None else None
        f["data_flags"] = ";".join(r["data_flags"])
        for k in ("opp_defenders_on_field_last_game", "zone_player_tgt_share", "zone_def_ypa_vs_league"):
            f[k] = json.dumps(r.get(k)) if r.get(k) is not None else None
        flat.append(f)
    paths = {k: out / f"{prefix}receiver_breakdown.{k}" for k in ("csv", "json", "md")}
    pd.DataFrame(flat).to_csv(paths["csv"], index=False)
    paths["json"].write_text(json.dumps({"meta": meta, "rows": rows}, indent=1, default=str, allow_nan=False) + "\n")
    paths["md"].write_text(to_markdown(rows, meta))
    return {**{k: str(v) for k, v in paths.items()}, "rows": len(rows), "cutoff": co.isoformat(), "markdown": paths["md"].read_text()}
