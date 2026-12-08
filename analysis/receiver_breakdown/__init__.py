"""Receiver / TE breakdown tables for every simulated game (research only, never a pick).

Public entry points:
    from analysis.receiver_breakdown import run_for_game
    run_for_game("2026_13_SF_NYG", cutoff="2026-12-06", out_dir="runs/2026-12-06_SF@NYG_manual")
CLI:
    python -m analysis.receiver_breakdown --game-id 2026_13_SF_NYG --cutoff 2026-12-06 [--out-dir DIR]
    python -m analysis.receiver_breakdown.hook --slate pregame/packets/latest.json   # every game on the slate
"""
from .run import run_for_game  # noqa: F401
