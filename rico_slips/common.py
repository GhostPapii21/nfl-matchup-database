"""Shared helpers: names, engine reads for a week, the validated alt-rung read model."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from rico_slips.boxscore import norm_name

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
READ_MODEL = json.loads((ROOT / "research/parlay_reads_2026-12-05/read_model.json").read_text())


def logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def expit(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def dec(american: float) -> float:
    return 1 + (american / 100 if american > 0 else 100 / -american)


def to_american(decimal: float) -> int:
    return int(round((decimal - 1) * 100)) if decimal >= 2 else int(round(-100 / (decimal - 1)))


def gap_rel(median: float | None, line: float | None) -> float | None:
    if median is None or line is None:
        return None
    return max(-1.0, min(1.0, (median - line) / max(line, 10.0)))


def p_read(break_even: float, gap: float | None) -> float:
    """Validated read (parlay_reads 12-05): chance an alt-over yardage rung clears, out-of-sample calibrated ~2 pts."""
    g = 0.0 if gap is None else gap
    return expit(READ_MODEL["a"] + READ_MODEL["b"] * logit(break_even) + READ_MODEL["c"] * g)


def action(gap: float | None) -> str:
    if gap is None:
        return "NO_READ"
    return "STEP_UP" if gap >= 0.15 else "FADE" if gap <= -0.15 else "AGREE"


def engine_medians(reads_dir: Path, game: str) -> dict[tuple[str, str], float]:
    """(norm player, stat) -> engine median. Later files win: Saturday < 1 PM/late post-inactive runs.
    Receptions medians come from the post-game-loop live reads (engine proj_med)."""
    out: dict[tuple[str, str], float] = {}
    short = "_".join(game.split("_")[2:])  # "2026_15_SEA_PHI" -> "SEA_PHI" (any season/week)
    lr = reads_dir / "live_reads_pre_inactives.csv"
    if lr.exists():
        d = pd.read_csv(lr)
        d = d[d.game_id.str.endswith(short)]
        for r in d.itertuples():
            if r.proj_med == r.proj_med:
                out[(norm_name(r.player), r.market)] = float(r.proj_med)
    for f in ("parlay_reads_sat.csv", "parlay_reads_1pm.csv", "parlay_reads_late.csv"):
        p = reads_dir / f
        if not p.exists():
            continue
        d = pd.read_csv(p)
        d = d[d.game == short]
        for r in d.itertuples():
            if r.engine_median == r.engine_median:
                out[(norm_name(r.player), r.stat)] = float(r.engine_median)
    return out
