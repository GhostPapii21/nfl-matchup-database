"""GHOST6 V6 weeks 1-18 configuration backtest (A/B/C/D) with feature ablations, exact SIM V7 core replays.

A  frozen baseline: old TD allocation (SIMV7_TD_CAPACITY=0) + legacy production Bias (v7.0 pass-yds map, weight 0.2)
B  repaired: engine 7.3.2 (TD capacity, QB fallback, thin priors, active-roster rule), Bias at its validated weight 0
C  B + shared game environment shock (SIMV7_ENV_RHO); rho chosen on the 2024-25 fit block only
D  C + target fill reserve (SIMV7_TARGET_FILL=1): the fully integrated candidate

Every replay uses only games finished before kickoff, official inactives, and the active-roster rule. Scored with
exact sample CRPS per player/team market, paired by game, with game-clustered bootstrap 95% intervals.

python research/ghost6_v6_2026-12-21/abcd.py --A runs/bias_repair_tdoff --B runs/bias_repair \
    --C runs/abcd_rho035 runs/abcd_rho070 --D runs/abcd_D --out research/ghost6_v6_2026-12-21/abcd
(--D optional: first pass picks rho, then run the D replay with it.)
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engines.sim_v7 import bias_repair as B  # noqa: E402

LEGACY = np.asarray(json.load(open(os.path.join(ROOT, "engines/sim_v7/calibration_v7.json")))
                    ["markets"]["pass_yds"]["ginv"], dtype=float)
BLOCKS = {
    "fit_2024_25_wk4_18": [(2024, range(4, 19)), (2025, range(4, 19))],
    "2024_wk4_8": [(2024, range(4, 9))], "2024_wk9_18": [(2024, range(9, 19))],
    "2025_wk1_8": [(2025, range(1, 9))], "2025_wk9_18": [(2025, range(9, 19))],
    "2026_wk1_8": [(2026, range(1, 9))], "2026_wk9_14": [(2026, range(9, 15))],
    "holdout_2026_wk1_14": [(2026, range(1, 15))],
    "all_weeks": [(2024, range(1, 19)), (2025, range(1, 19)), (2026, range(1, 19))],
}
RAW = lambda r: (None, 0.0)  # noqa: E731
LEG = lambda r: ({"markets": {"pass_yds": {"ginv": LEGACY.tolist()}}}, B.LEGACY_WEIGHT)  # noqa: E731


def score_dir(d, blk, variants, allow_refused=False, keep=None):
    recs = B.load_runs(d, "*", allow_refused_integrity=allow_refused)
    if keep is not None:
        recs = [r for r in recs if r["game_id"] in keep]
    return B.evaluate_block(recs, blk, variants)


def common_games(dirs_allow):
    sets = []
    for d, allow in dirs_allow:
        sets.append({r["game_id"] for r in B.load_runs(d, "*", allow_refused_integrity=allow)})
    return set.intersection(*sets)


def delta_row(df, a, b):
    d = B.paired_delta(df, a, b)
    allr = d.set_index("market").loc["ALL"]
    worse = d[(d.market != "ALL") & (d.lo > 0)].market.tolist()
    better = d[(d.market != "ALL") & (d.hi < 0)].market.tolist()
    return d, dict(all=round(float(allr.delta), 4), ci=[round(float(allr.lo), 4), round(float(allr.hi), 4)],
                   better=better, worse=worse)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--A", required=True)
    ap.add_argument("--B", required=True)
    ap.add_argument("--C", nargs="+", required=True)
    ap.add_argument("--D")
    ap.add_argument("--blocks", nargs="+", default=list(BLOCKS))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    B.SPLITS.update(BLOCKS)
    dirs = [(a.A, True), (a.B, False)] + [(c, False) for c in a.C] + ([(a.D, False)] if a.D else [])
    keep = common_games(dirs)
    res = {"games_common": len(keep), "dirs": {"A": a.A, "B": a.B, "C": a.C, "D": a.D}, "blocks": {}}
    # rho selection on the fit block only
    for blk in a.blocks:
        parts = [score_dir(a.A, blk, {"A": LEG, "A_raw": RAW}, True, keep),
                 score_dir(a.B, blk, {"B": RAW, "B_legacy_bias": LEG}, False, keep)]
        for c in a.C:
            parts.append(score_dir(c, blk, {f"C:{os.path.basename(c)}": RAW}, False, keep))
        if a.D:
            parts.append(score_dir(a.D, blk, {"D": RAW}, False, keep))
        df = pd.concat(parts, ignore_index=True)
        if df.empty:
            continue
        df.to_parquet(os.path.join(a.out, f"scores_{blk}.parquet"), index=False)
        out = {"games": int(df.game_id.nunique()), "rows_per_variant": int(len(df) / df.variant.nunique()),
               "mean_crps": df.groupby("variant").crps.mean().round(4).to_dict()}
        pairs = [("A", "B", "B_vs_A"), ("A_raw", "A", "ablation_legacy_bias_on_oldengine"),
                 ("A_raw", "B", "ablation_engine_repairs"), ("B", "B_legacy_bias", "ablation_legacy_bias_on_B")]
        for c in a.C:
            pairs.append(("B", f"C:{os.path.basename(c)}", f"ablation_env_shock_{os.path.basename(c)}"))
        if a.D:
            cbest = res.get("rho_choice")
            if cbest:
                pairs += [(f"C:{cbest}", "D", "ablation_target_fill_on_C"), ("A", "D", "D_vs_A"),
                          ("B", "D", "D_vs_B"), ("B", f"C:{cbest}", "C_vs_B")]
        tabs = []
        for x, y, name in pairs:
            d, s = delta_row(df, x, y)
            out[name] = s
            tabs.append(d.assign(comparison=name))
        pd.concat(tabs).to_csv(os.path.join(a.out, f"deltas_{blk}.csv"), index=False)
        res["blocks"][blk] = out
        if blk.startswith("fit") and "rho_choice" not in res:
            cs = {os.path.basename(c): out[f"ablation_env_shock_{os.path.basename(c)}"]["all"] for c in a.C}
            res["rho_choice"] = min(cs, key=cs.get)
            res["rho_choice_basis"] = dict(block=blk, all_delta_vs_B=cs)
        print(blk, json.dumps(out), flush=True)
    json.dump(res, open(os.path.join(a.out, "abcd.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
