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
from . import position_calibration_slate as PCS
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


def topk_hits(frame: pd.DataFrame, score_col: str, k: int = TOP_K) -> dict:
    """Top-k by raw score. No position-normalized merge (that path stuffed TEs)."""
    top = frame.sort_values(
        [score_col, "game_id", "team", "player_id"],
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
        "position_mix": {str(p): int(n) for p, n in top.pos.value_counts().items()}
        if "pos" in top.columns
        else {},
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

        cl = topk_hits(te, "challenger_breakout_prob")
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
            return {"hits": 0, "calls": 0, "precision_at_k": float("nan"), "position_mix": {}}
        q = pd.DataFrame(picks)
        return {
            "hits": int(q.breakout.sum()),
            "calls": int(len(q)),
            "precision_at_k": float(q.breakout.mean()),
            "position_mix": {str(p): int(n) for p, n in q.pos.value_counts().items()},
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


def _board_summary(picks: list[dict], weekly_metrics: list[dict]) -> dict:
    if not picks:
        return {
            "hits": 0,
            "calls": 0,
            "precision_at_k": float("nan"),
            "position_mix": {},
            "brier": float("nan"),
            "logloss": float("nan"),
            "calibration_error_ece": float("nan"),
        }
    q = pd.DataFrame(picks)
    return {
        "hits": int(q.breakout.sum()),
        "calls": int(len(q)),
        "precision_at_k": float(q.breakout.mean()),
        "position_mix": {str(p): int(n) for p, n in q.pos.value_counts().items()},
        "brier": float(np.mean([m["brier"] for m in weekly_metrics])) if weekly_metrics else float("nan"),
        "logloss": float(np.mean([m["logloss"] for m in weekly_metrics])) if weekly_metrics else float("nan"),
        "calibration_error_ece": float(np.mean([m["calibration_error_ece"] for m in weekly_metrics]))
        if weekly_metrics
        else float("nan"),
    }


def evaluate_position_calibration_boards(
    d: pd.DataFrame,
    weeks: list[int],
    *,
    n_sims: int,
) -> dict:
    """Compare (a) raw, (b) PAVA uncapped, (c) PAVA structural-capped boards.

    Board-construction only. Does not retune Model A/C equations. Fits calibrators
    on week < w only; prospective Weeks 15-18 labels are masked to NaN before fit.
    """
    variants = {
        "a_raw": {"score_col": PCS.RAW_SCORE, "caps": None, "calibrate": False},
        "b_pava_uncapped": {"score_col": PCS.CAL_SCORE, "caps": PCS.CAPS_NONE, "calibrate": True},
        "c_pava_capped": {"score_col": PCS.CAL_SCORE, "caps": PCS.CAPS_STRUCTURAL, "calibrate": True},
    }
    picks_by: dict[str, list] = {k: [] for k in variants}
    metrics_by: dict[str, list] = {k: [] for k in variants}
    weekly = []
    rank_ok_all = True

    # History for calibration carries scored probs + labels; build incrementally
    # so each week fits only on prior scored rows (week < w). Seed with weeks
    # before the evaluation slate so the first eval week is not an identity map.
    scored_history: list[pd.DataFrame] = []
    seed_weeks = sorted(int(w) for w in d.week.unique() if int(w) < min(weeks))
    for sw in seed_weeks:
        seed = d[d.week == sw]
        if seed.empty:
            continue
        scored_seed = score_slate(seed, n_sims=n_sims)
        se = seed.copy()
        se["challenger_breakout_prob"] = scored_seed["challenger_breakout_prob"].to_numpy()
        se = se[se.challenger_breakout_prob.notna()].copy()
        if not se.empty:
            scored_history.append(se[KEY + ["pos", "challenger_breakout_prob", "breakout"]].copy())

    for w in weeks:
        train, test = d[d.week < w], d[d.week == w]
        if test.empty or len(train) < 100:
            continue

        scored = score_slate(test, n_sims=n_sims)
        te = test.copy()
        te["challenger_breakout_prob"] = scored["challenger_breakout_prob"].to_numpy()
        te["challenger_model"] = scored["challenger_model"].to_numpy()
        # Drop unscored positions from board comparison (A/C pool only)
        te = te[te.challenger_breakout_prob.notna()].copy()
        if te.empty:
            continue

        hist = pd.concat(scored_history, ignore_index=True) if scored_history else te.iloc[0:0].copy()
        # Fit uses week < w only; mask prospective labels inside PCS
        cals = PCS.fit_position_calibrators(hist, week=w)
        cal = PCS.apply_position_calibration(te, cals)
        ranks_ok = PCS.within_pool_ranks_preserved(cal)
        rank_ok_all = rank_ok_all and ranks_ok
        if not ranks_ok:
            raise AssertionError(f"week {w}: calibration changed within-position rank order")

        week_row: dict = {
            "week": int(w),
            "calibrator_fit_weeks": list(cals.fit_weeks),
            "calibrator_fit_counts": cals.fit_counts,
            "ranks_preserved": ranks_ok,
            "boards": {},
        }

        y = te.breakout.to_numpy(float)
        for name, spec in variants.items():
            score_col = spec["score_col"]
            if spec["calibrate"]:
                frame = cal
                p = frame[PCS.CAL_SCORE].to_numpy(float)
            else:
                frame = te
                p = frame[PCS.RAW_SCORE].to_numpy(float)

            if spec["caps"] is None:
                sort_cols = [score_col]
                ascending = [False]
                if score_col != PCS.RAW_SCORE and PCS.RAW_SCORE in frame.columns:
                    sort_cols.append(PCS.RAW_SCORE)
                    ascending.append(False)
                sort_cols.extend(["game_id", "team", "player_id"])
                ascending.extend([True, True, True])
                top = frame.sort_values(
                    sort_cols,
                    ascending=ascending,
                    kind="mergesort",
                ).head(TOP_K)
            else:
                top = PCS.select_topk_with_caps(frame, score_col=score_col, k=TOP_K, caps=spec["caps"])

            cols = KEY + ["pos", "breakout", score_col]
            if "name" in top.columns:
                cols = KEY + ["pos", "name", "breakout", score_col]
            pick_recs = top[cols].to_dict("records")
            picks_by[name].extend(pick_recs)

            bundle = {
                "brier": float(np.mean((y - np.clip(p, 0, 1)) ** 2)),
                "logloss": float(
                    np.mean(
                        -(
                            y * np.log(np.clip(p, 1e-6, 1 - 1e-6))
                            + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))
                        )
                    )
                ),
                "calibration_error_ece": calibration_error(y, p),
            }
            metrics_by[name].append(bundle)
            week_row["boards"][name] = {
                "hits": int(top.breakout.sum()),
                "calls": int(len(top)),
                "precision_at_k": float(top.breakout.mean()) if len(top) else float("nan"),
                "position_mix": PCS.position_mix(top),
                **bundle,
            }

        weekly.append(week_row)
        # Append this week's scored rows for subsequent fits (labels kept; PCS masks W15-18)
        scored_history.append(te[KEY + ["pos", "challenger_breakout_prob", "breakout"]].copy())

    comparison = {
        name: {
            **_board_summary(picks_by[name], metrics_by[name]),
            "caps": None if variants[name]["caps"] is None else dict(variants[name]["caps"]),
            "calibrated": variants[name]["calibrate"],
        }
        for name in variants
    }
    return {
        "label": "position_calibration_board_comparison",
        "weeks": weeks,
        "governance": dict(RESEARCH),
        "caps_none": dict(PCS.CAPS_NONE),
        "caps_structural": dict(PCS.CAPS_STRUCTURAL),
        "within_pool_ranks_preserved": rank_ok_all,
        "comparison": comparison,
        "weekly": weekly,
        "note": (
            "Diagnostic only. Per-position PAVA fit on week < w; prospective W15-18 labels NaN; "
            "no A/C equation changes; no W9-14 parameter tuning."
        ),
    }


def run(
    cache: Path,
    out: Path,
    end: int,
    n_sims: int,
    *,
    calibration_compare: bool = False,
    calibration_only: bool = False,
) -> dict:
    out.mkdir(parents=True, exist_ok=True)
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
            "challenger top-10 ranks by raw Model A/C breakout probability "
            "(position-normalized merge removed; it forced TE share)",
            "projection_ready remains false; production_weight remains 0.0",
        ],
    }

    if not calibration_only:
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

    if (calibration_compare or calibration_only) and retro:
        report["position_calibration_boards"] = evaluate_position_calibration_boards(
            d, retro, n_sims=n_sims
        )

    # Frozen scoreboard reference if available
    board = Path("research/breakout_3160_audit_2026-12-16/scoreboard/scoreboard_2026.json")
    if board.exists():
        report["frozen_scoreboard_reference"] = json.loads(board.read_text())

    if not calibration_only:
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

    if "position_calibration_boards" in report:
        cmp = report["position_calibration_boards"]["comparison"]
        rows = []
        for key, label in (
            ("a_raw", "a_raw"),
            ("b_pava_uncapped", "b_pava_uncapped"),
            ("c_pava_capped", "c_pava_capped"),
        ):
            r = cmp[key]
            mix = r.get("position_mix", {})
            rows.append({
                "board": label,
                "hits": r["hits"],
                "calls": r["calls"],
                "precision_at_10": r["precision_at_k"],
                "WR": mix.get("WR", 0),
                "RB": mix.get("RB", 0),
                "TE": mix.get("TE", 0),
                "brier": r["brier"],
                "logloss": r["logloss"],
                "ece": r["calibration_error_ece"],
            })
        pd.DataFrame(rows).to_csv(out / "position_calibration_comparison.csv", index=False)
        (out / "position_calibration_boards.json").write_text(
            json.dumps(report["position_calibration_boards"], indent=2, allow_nan=False) + "\n"
        )

    if not calibration_only:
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
            "- Optional `--calibration-compare` / `--calibration-only`: raw vs per-position PAVA boards\n"
        )
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--end", type=int, default=14)
    ap.add_argument("--n-sims", type=int, default=2000, help="sims/player for eval (lower = faster)")
    ap.add_argument(
        "--calibration-compare",
        action="store_true",
        help="Also run research-only raw vs PAVA uncapped vs PAVA capped board comparison",
    )
    ap.add_argument(
        "--calibration-only",
        action="store_true",
        help="Run only the position-calibration board comparison (research diagnostic)",
    )
    args = ap.parse_args(argv)
    report = run(
        args.cache_dir,
        args.out,
        args.end,
        args.n_sims,
        calibration_compare=args.calibration_compare,
        calibration_only=args.calibration_only,
    )
    summary = {
        "retrospective": report.get("retrospective_wk9_14", {}).get("challenger_topk"),
        "champion": report.get("retrospective_wk9_14", {}).get("champion_topk"),
        "prospective": report.get("prospective_wk15_18", {}).get("status")
        or report.get("prospective_wk15_18", {}).get("challenger_topk"),
        "position_calibration": report.get("position_calibration_boards", {}).get("comparison"),
        **RESEARCH,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
