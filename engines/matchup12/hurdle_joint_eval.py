"""Evaluate Model A / Model C against the frozen 31/60 champion (BASE+VOL+EFF+DIB).

Research only. Does not retune challenger constants on 2026 Weeks 9-14 — those weeks are
reported as retrospective diagnostics. Prospective holdout is Weeks 15-18 (10 selections/week).

    python -m engines.matchup12.hurdle_joint_eval \\
        --cache-dir runs/matchup12 --out research/ghost6_hurdle_joint_2026-12-17 --end 14

Requires features_{season}.parquet and volume_efficiency_{season}.parquet in cache-dir.
DIB columns are attached when snaps/roster/injury caches are present; otherwise the
champion is scored as BASE+VOL+EFF and flagged as incomplete vs the 31/60 definition.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import features as F
from . import model as M
from . import volume_efficiency as V
from .hurdle_joint_challengers import (
    CHARTING_FEATURES,
    FeatureCoverageAuditor,
    map_matchup12_inputs,
    score_slate,
)
from .opportunity_explosive import KEY, RESEARCH
from .opportunity_explosive_replay import DIB, load, predict

CHAMPION_FEATS = list(dict.fromkeys(F.BASE + V.VOL + V.EFF + DIB))
CHAMPION_FEATS_NO_DIB = list(dict.fromkeys(F.BASE + V.VOL + V.EFF))
TOP_K = 10
RETRO_WEEKS = list(range(9, 15))
PROSPECTIVE_WEEKS = list(range(15, 19))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def calibration_error(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> float:
    """Expected Calibration Error (ECE) with equal-width probability bins."""
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 0, 1)
    edges = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    n = len(y)
    if n == 0:
        return float("nan")
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        if not mask.any():
            continue
        ece += (mask.sum() / n) * abs(y[mask].mean() - p[mask].mean())
    return float(ece)


def metric_bundle(y: np.ndarray, p: np.ndarray, y_cont: np.ndarray, pred_cont: np.ndarray) -> dict:
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    err = np.asarray(y_cont, float) - np.asarray(pred_cont, float)
    return {
        "brier": float(np.mean((y - p) ** 2)),
        "logloss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))),
        "calibration_error_ece": calibration_error(y, p),
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "n": int(len(y)),
        "breakouts": int(y.sum()),
    }


def try_attach_dib(d: pd.DataFrame, cache: Path) -> tuple[pd.DataFrame, dict]:
    """Attach DIB when three_mechanism caches exist; else leave zeros flagged incomplete."""
    snaps = cache / "snaps_2026_pulled_20261215T1217Z.parquet"
    roster = cache / "roster_weekly_2026_pulled_20261215T1956Z.parquet"
    injury = cache / "injuries_2026_pulled_20261216T0350Z.parquet"
    meta = {"dib_attached": False, "files": {}}
    if snaps.exists() and roster.exists() and injury.exists():
        from .three_mechanism_validation import attach_dib

        d = attach_dib(d, pd.read_parquet(snaps), pd.read_parquet(roster), pd.read_parquet(injury))
        meta = {
            "dib_attached": True,
            "files": {p.name: sha256(p) for p in (snaps, roster, injury)},
        }
        return d, meta
    for c in DIB:
        if c not in d.columns:
            d[c] = 0.0
    meta["note"] = "DIB caches absent; champion scored as BASE+VOL+EFF with zero DIB (not exact 31/60 parity)"
    return d, meta


def champion_week(train: pd.DataFrame, test: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    p, mean = predict(train, test, feats)
    return test.assign(p_breakout=p, mean_ppr=mean)


def position_normalized_score(frame: pd.DataFrame, score_col: str) -> pd.Series:
    """Within-week percentile rank by position.

    Model A and Model C live on different absolute probability scales with fixed
    priors. Ranking within WR/TE/RB then merging avoids scale bias without fitting
    any parameter to W9-14 outcomes.
    """
    if "pos" not in frame.columns:
        return frame[score_col].rank(method="average", pct=True)
    return frame.groupby("pos", group_keys=False)[score_col].rank(method="average", pct=True)


def topk_hits(frame: pd.DataFrame, score_col: str, k: int = TOP_K, *, normalize_by_pos: bool = False) -> dict:
    scored = frame.copy()
    use_col = score_col
    if normalize_by_pos:
        scored["_norm_score"] = position_normalized_score(scored, score_col)
        use_col = "_norm_score"
    top = scored.sort_values(
        [use_col, "game_id", "team", "player_id"],
        ascending=[False, True, True, True],
    ).head(k)
    cols = KEY + ["pos", "breakout", score_col]
    if "name" in top.columns:
        cols = KEY + ["pos", "name", "breakout", score_col]
    return {
        "hits": int(top.breakout.sum()),
        "calls": int(len(top)),
        "precision_at_k": float(top.breakout.mean()) if len(top) else float("nan"),
        "picks": top[cols].to_dict("records"),
    }


def evaluate_weeks(
    d: pd.DataFrame,
    weeks: list[int],
    *,
    champion_feats: list[str],
    n_sims: int,
    label: str,
) -> dict:
    auditor = FeatureCoverageAuditor(0.85)
    weekly = []
    all_picks_champ, all_picks_chall = [], []
    coverage_logs = []

    for w in weeks:
        train, test = d[d.week < w], d[d.week == w]
        if test.empty or len(train) < 100:
            continue

        mapped = map_matchup12_inputs(test)
        cov = auditor.audit(
            mapped,
            list(CHARTING_FEATURES) + list(DIB) + ["exp_targets", "exp_carries", "catch_prob"],
        )
        coverage_logs.append({
            "week": int(w),
            "coverage": cov,
            "gate_ok": auditor.gate_passes(cov, ["exp_catch_rate_prior", "air_yard_share"]),
            "note": (
                "Charting/route/pressure columns gated when coverage < 0.85; "
                "aliases from matchup12 usage (expl_rate_l7, air_share_l7, snap_pct_l3) are mapped first."
            ),
        })

        champ = champion_week(train, test, champion_feats)
        ch = topk_hits(champ, "p_breakout")
        all_picks_champ.extend(ch["picks"])

        scored = score_slate(test, n_sims=n_sims)
        # Align probabilities back onto test rows
        te = test.copy()
        te["challenger_breakout_prob"] = scored["challenger_breakout_prob"].to_numpy()
        te["challenger_model"] = scored["challenger_model"].to_numpy()
        te["challenger_mean_stat"] = scored["challenger_mean_stat"].to_numpy()
        # Fill any unscored positions with champion probability so top-10 is always defined
        miss = te.challenger_breakout_prob.isna()
        te.loc[miss, "challenger_breakout_prob"] = champ.loc[miss, "p_breakout"].to_numpy()

        # Continuous prediction for MAE/RMSE: WR/TE use rec_yds mean, RB combined; fall back to mean_ppr scale
        pred_cont = te.challenger_mean_stat.to_numpy(dtype=float)
        y_cont = np.where(
            te.pos.eq("RB"),
            te.rec_yds.to_numpy(float) + te.rush_yds.to_numpy(float),
            te.rec_yds.to_numpy(float),
        )
        # Where challenger mean missing, use champion mean_ppr vs actual ppr
        miss_m = ~np.isfinite(pred_cont)
        pred_cont = np.where(miss_m, champ.mean_ppr.to_numpy(float), pred_cont)
        y_cont = np.where(miss_m, te.ppr.to_numpy(float), y_cont)

        cl = topk_hits(te, "challenger_breakout_prob", normalize_by_pos=True)
        all_picks_chall.extend(cl["picks"])

        bundle_c = metric_bundle(
            te.breakout.to_numpy(float),
            champ.p_breakout.to_numpy(float),
            te.ppr.to_numpy(float),
            champ.mean_ppr.to_numpy(float),
        )
        bundle_a = metric_bundle(
            te.breakout.to_numpy(float),
            te.challenger_breakout_prob.to_numpy(float),
            y_cont,
            pred_cont,
        )
        weekly.append({
            "week": int(w),
            "champion": {**{k: ch[k] for k in ("hits", "calls", "precision_at_k")}, **bundle_c},
            "challenger_hurdle_joint": {
                **{k: cl[k] for k in ("hits", "calls", "precision_at_k")},
                **bundle_a,
                "models_used": sorted({m for m in te.challenger_model.dropna().unique()}),
            },
        })

    def _sum_hits(picks):
        if not picks:
            return {"hits": 0, "calls": 0, "precision_at_k": float("nan")}
        q = pd.DataFrame(picks)
        return {
            "hits": int(q.breakout.sum()),
            "calls": int(len(q)),
            "precision_at_k": float(q.breakout.mean()),
            "by_pos": {
                str(p): {"hits": int(g.breakout.sum()), "calls": int(len(g))}
                for p, g in q.groupby("pos")
            },
        }

    def _mean_metric(side: str, key: str) -> float:
        vals = [row[side][key] for row in weekly if key in row[side]]
        return float(np.mean(vals)) if vals else float("nan")

    summary = {
        "label": label,
        "weeks": weeks,
        "champion_feats": champion_feats,
        "champion_topk": _sum_hits(all_picks_champ),
        "challenger_topk": _sum_hits(all_picks_chall),
        "mean_weekly": {
            "champion": {k: _mean_metric("champion", k) for k in (
                "brier", "logloss", "calibration_error_ece", "mae", "rmse", "precision_at_k"
            )},
            "challenger_hurdle_joint": {k: _mean_metric("challenger_hurdle_joint", k) for k in (
                "brier", "logloss", "calibration_error_ece", "mae", "rmse", "precision_at_k"
            )},
        },
        "weekly": weekly,
        "feature_coverage_logs": coverage_logs,
    }
    return summary


def run(cache: Path, out: Path, end: int, n_sims: int) -> dict:
    out.mkdir(parents=True, exist_ok=False)
    d, hashes = load(cache, 2026)
    d, dib_meta = try_attach_dib(d, cache)
    champ_feats = CHAMPION_FEATS if dib_meta.get("dib_attached") else CHAMPION_FEATS_NO_DIB

    # Ensure volume columns exist
    for c in V.VOL + V.EFF:
        if c not in d.columns:
            raise ValueError(f"missing volume/efficiency column {c}")

    retro = [w for w in RETRO_WEEKS if w <= end]
    prosp = [w for w in PROSPECTIVE_WEEKS if w <= end]

    report = {
        **RESEARCH,
        "status": "research_challenger_definitions",
        "frozen_champion": {
            "definition": "BASE + VOL + EFF + DIB (31/60 on 2026 W9-14)",
            "feats_used": champ_feats,
            "dib": dib_meta,
            "note": (
                "Champion coefficients are walk-forward refit on weeks < w only; "
                "challenger simulation priors are fixed and not tuned on W9-14."
            ),
        },
        "input_sha256": hashes,
        "n_sims": n_sims,
        "prospective_protocol": {
            "weeks": PROSPECTIVE_WEEKS,
            "selections_per_week": TOP_K,
            "rule": (
                "Score each final week once with pre-kick features only; "
                "do not retune Model A/C priors on retrospective W9-14 hits."
            ),
        },
        "limitations": [
            "W9-14 already examined; retrospective metrics are diagnostics, not promotion evidence",
            "historical eligibility uses same-game offensive snaps",
            "charting/route/pressure features gated; missing never imputed as observed 0",
            "RB combined exceedance is joint-sim only (no independent marginal product)",
            "challenger top-10 uses within-position percentile ranks to merge A/C scales "
            "(no outcome-fitting on W9-14)",
            "projection_ready remains false; production_weight remains 0.0",
        ],
    }

    if retro:
        report["retrospective_wk9_14"] = evaluate_weeks(
            d, retro, champion_feats=champ_feats, n_sims=n_sims, label="retrospective_diagnostic"
        )
    if prosp:
        report["prospective_wk15_18"] = evaluate_weeks(
            d, prosp, champion_feats=champ_feats, n_sims=n_sims, label="prospective_holdout"
        )
    else:
        report["prospective_wk15_18"] = {
            "label": "prospective_holdout",
            "weeks": PROSPECTIVE_WEEKS,
            "status": "not_yet_scored",
            "selections_per_week": TOP_K,
        }

    # Frozen scoreboard reference if available
    board = Path("research/breakout_3160_audit_2026-12-16/scoreboard/scoreboard_2026.json")
    if board.exists():
        report["frozen_scoreboard_reference"] = json.loads(board.read_text())

    (out / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    # Compact picks for prospective scaffolding
    if "retrospective_wk9_14" in report:
        picks = []
        for row in report["retrospective_wk9_14"]["weekly"]:
            # re-score once for export is expensive; store precision summary only
            picks.append({
                "week": row["week"],
                "champion_hits": row["champion"]["hits"],
                "challenger_hits": row["challenger_hurdle_joint"]["hits"],
            })
        pd.DataFrame(picks).to_csv(out / "weekly_hits_retrospective.csv", index=False)

    readme = out / "README.md"
    readme.write_text(
        "# Ghost6 hurdle + joint RB challengers (research only)\n\n"
        f"- `research_only={RESEARCH['research_only']}`, "
        f"`production_weight={RESEARCH['production_weight']}`, "
        f"`projection_ready={RESEARCH['projection_ready']}`\n"
        "- Challenger A: two-stage hurdle receiving exceedance (WR/TE)\n"
        "- Challenger C: joint paired RB rush+rec simulation\n"
        "- Frozen champion: BASE+VOL+EFF+DIB (31/60) — untouched\n"
        "- W9-14 metrics are retrospective diagnostics; do not tune to them\n"
        "- Prospective protocol: Weeks 15-18, 10 selections/week\n"
        "- See `results.json` for Precision@10, Brier, log loss, ECE, MAE/RMSE, coverage logs\n"
    )
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--end", type=int, default=14)
    ap.add_argument("--n-sims", type=int, default=2000, help="sims/player for eval (lower = faster)")
    args = ap.parse_args(argv)
    report = run(args.cache_dir, args.out, args.end, args.n_sims)
    summary = {
        "retrospective": report.get("retrospective_wk9_14", {}).get("challenger_topk"),
        "champion": report.get("retrospective_wk9_14", {}).get("champion_topk"),
        "prospective": report.get("prospective_wk15_18", {}).get("status")
        or report.get("prospective_wk15_18", {}).get("challenger_topk"),
        **RESEARCH,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
