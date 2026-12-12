"""Replay the scanner over every saved snapshot, take the FIRST flag per game x market x book x selection x line,
grade it against the Pinnacle close and the result. Walk-forward by construction: each flag uses only quotes
captured at or before it. Writes market_scanner/out/replay_*.

  python -m market_scanner.replay [--threshold 0.02]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from market_scanner import clv_tracker as ct
from market_scanner import scan

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "market_scanner" / "out"


def load_quotes() -> pd.DataFrame:
    gl = pd.read_csv(ROOT / "data/odds_history/clean/quotes_game_lines.csv.gz", low_memory=False)
    pr = pd.read_csv(ROOT / "data/odds_history/clean/quotes_props.csv.gz", low_memory=False)
    pr = pr[~pr.alt]
    return pd.concat([gl, pr], ignore_index=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=scan.EV_THRESHOLD)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    q = load_quotes()
    q = q[q.season == 2026]
    sharp = scan.sharp_pairs(q)
    # only games that have a sharp quote at all
    q = q[q.game_id.isin(set(sharp.game_id))]
    priced = scan.price_quotes(scan.soft_quotes(q), sharp, a.threshold)
    priced.to_csv(OUT / "replay_priced.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    flags = priced[priced.flag].sort_values("snapshot_utc")
    first = flags.drop_duplicates(["game_id", "market", "book", "pkey", "selection", "line"], keep="first")
    close = ct.closes(sharp)
    g = ct.grade_clv(first, close)
    results = pd.read_csv(ROOT / "data/odds_history/clean/results_2024_2026.csv")
    g = ct.grade_results(g, results, ct.player_results(2026))
    g["market_group"] = g.market.where(~g.market.str.startswith("player_"), "props")
    g["close_fresh"] = g.close_lag_min <= 60
    g.to_csv(OUT / "replay_bets.csv", index=False)
    # control: quotes the scanner did NOT flag (EV between -2% and 0), first sighting per key
    ctrl = priced[(~priced.flag) & (priced.ev < 0) & (priced.ev > -0.02)].sort_values("snapshot_utc").drop_duplicates(
        ["game_id", "market", "book", "pkey", "selection", "line"])
    ctrl_g = ct.grade_clv(ctrl, close)
    ctrl_ok = ctrl_g[ctrl_g.clv_status == "ok"]
    summary = {
        "quotes_priced": len(priced), "flags": int(priced.flag.sum()), "suspicious_ev_over_15pct": int(priced.suspicious.sum()),
        "first_flags": len(first),
        "overall": ct.summarize(g).to_dict("records")[0],
        "by_market": ct.summarize(g, ["market_group"]).reset_index().to_dict("records"),
        "by_book": ct.summarize(g, ["book"]).reset_index().to_dict("records"),
        "by_method": ct.summarize(g, ["method"]).reset_index().to_dict("records"),
        "fresh_close_only": ct.summarize(g[g.close_fresh == True]).to_dict("records")[0],
        "by_week": ct.summarize(g.assign(week=g.game_id.str[5:7]), ["week"]).reset_index().to_dict("records"),
        "control_all_priced_quotes_mean_ev": round(priced.ev.mean() * 100, 2),
        "control_unflagged_clv": {"n": len(ctrl_ok), "clv_pts": round(ctrl_ok.clv_prob_points.mean() * 100, 2),
                                  "clv_pct": round(ctrl_ok.clv_pct.mean() * 100, 2),
                                  "beat_close": round(ctrl_ok.beat_close.mean() * 100, 1)},
    }
    (OUT / "replay_summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(json.dumps({k: summary[k] for k in ("quotes_priced", "flags", "suspicious_ev_over_15pct", "first_flags",
                                              "overall", "fresh_close_only", "control_all_priced_quotes_mean_ev",
                                              "control_unflagged_clv")},
                     indent=2, default=float))
    print(ct.summarize(g, ["market_group"]).to_string())
    print(ct.summarize(g, ["book"]).to_string())
    print(ct.summarize(g, ["method"]).to_string())


if __name__ == "__main__":
    main()
