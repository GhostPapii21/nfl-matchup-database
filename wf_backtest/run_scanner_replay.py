"""Score the market scanner's 2026 replay with the harness: python -m wf_backtest.run_scanner_replay

Input: market_scanner/out/replay_bets.csv (run `python -m market_scanner.replay` first).
p_model = the scanner's fair win probability at bet time (de-vigged Pinnacle, key-number repriced where lines differ).
p_market = the de-vigged Pinnacle close for the same side and line. Pushes are dropped from probability scoring.
"""
from __future__ import annotations

import pandas as pd

from wf_backtest.harness import evaluate

SRC = "market_scanner/out/replay_bets.csv"
OUT = "wf_backtest/out"


def load(path: str = SRC) -> pd.DataFrame:
    b = pd.read_csv(path)
    b["kickoff_utc"] = pd.to_datetime(b.kickoff_utc, utc=True)
    # decision time = when both the soft quote and the Pinnacle quote it was priced from were in hand (same pull, <=5 min)
    b["bet_utc"] = pd.concat([pd.to_datetime(b.snapshot_utc, utc=True), pd.to_datetime(b.sharp_snapshot_utc, utc=True)], axis=1).max(axis=1)
    b["feature_asof_utc"] = pd.to_datetime(b.sharp_snapshot_utc, utc=True)
    b["close_utc"] = b.kickoff_utc - pd.to_timedelta(b.close_lag_min, unit="m")
    b["p_model"] = b.p_win
    nopush = (1 - b.p_push).clip(lower=1e-9)
    b["y"] = b.result.map({"win": 1.0, "lose": 0.0})
    b["p_model_np"] = b.p_win / nopush
    b["p_market_np"] = b.p_close_win / nopush   # close pmf push share ~ bet-time push share (same line)
    return b


def rows_of(b: pd.DataFrame) -> pd.DataFrame:
    r = b.dropna(subset=["y"]).copy()
    r["p_model"], r["p_market"] = r.p_model_np, r.p_market_np
    return r[["game_id", "kickoff_utc", "bet_utc", "feature_asof_utc", "y", "p_model", "p_market"]]


def main():
    b = load()
    note = ["Bets = every first flag in the 2026 replay (EV >= 2% under multiplicative, power and Shin de-vig of Pinnacle).",
            "p_model is Pinnacle's own fair price at bet time, so the probability section asks: was the bet-time Pinnacle "
            "number as good as the closing one? It is not a separate model.",
            "Close = last Pinnacle quote saved before kickoff; often 1-3 hours before kickoff, so 'close' is often stale."]
    reps = {"Scanner replay all": b}
    for g in ["props", "spread"]:
        reps[f"Scanner replay {g}"] = b[b.market_group == g]
    reps["Scanner replay fresh close"] = b[b.close_fresh.astype(bool)]
    out = {}
    for name, d in reps.items():
        out[name] = evaluate(name, rows_of(d), d, OUT, notes=note)
    for name, r in out.items():
        bt, p = r.get("bets", {}), r.get("probability", {})
        print(f"{name:30s} bets={bt.get('graded')} roi={bt.get('roi', float('nan')):+.3f} ci={[round(x, 3) for x in bt.get('roi_ci', [])]} "
              f"clv={bt.get('clv_prob_points', float('nan')):+.4f} beat={bt.get('beat_close_share', float('nan')):.2f} "
              f"bank={bt.get('end_bankroll', float('nan')):.1f} dd={bt.get('max_drawdown', float('nan')):.3f} "
              f"ll_model={p.get('log_loss_model_same_rows', float('nan')):.4f} ll_close={p.get('log_loss_market', float('nan')):.4f} "
              f"leak={r.get('leakage_bets')}")


if __name__ == "__main__":
    main()
