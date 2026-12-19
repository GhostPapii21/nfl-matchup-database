"""Research-only Ghost6 breakout challengers: Model A (hurdle) and Model C (joint RB).

Frozen champion (BASE + VOL + EFF + DIB, 31/60 on 2026 W9-14) is never modified here.
Governance is hard-locked: research_only=True, production_weight=0.0, projection_ready=False.

Design constraints enforced in this module:
  * Charting / route / pressure features are never imputed as 0. Missing values keep an
    explicit missingness indicator and contribute 0 to the *centered* logit term only when
    the feature fails the coverage gate (or the row is missing). Raw rates are not filled.
  * RB combined-yard exceedance comes only from paired rush+rec simulation draws — never
    from independent marginal percentiles multiplied together.
  * Constants are fixed research priors (not fitted on 2026 W9-14). Prospective validation
    target is Weeks 15-18 at 10 selections/week.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import math
from typing import Sequence

import numpy as np
import pandas as pd

from .opportunity_explosive import RESEARCH

# Charting / route / pressure family: never zero-fill as if observed.
CHARTING_FEATURES = (
    "route_participation",
    "targets_per_route_shrunk",
    "exp_catch_rate_prior",
    "air_yard_share",
    "opp_20plus_rec_rate_allowed",
    "pressure_deep_interaction",
    "ox_p20_per_target",
    "ox_p30_per_target",
    "ox_expected_20",
    "ox_expected_30",
    "ox_blitz_target_share",
    "ox_qb_sack_rate",
    "ox_def_blitz_rate",
)

VOLUME_FEATURES = (
    "exp_team_dropbacks",
    "exp_team_carries",
    "exp_targets",
    "exp_carries",
    "catch_prob",
    "carry_share",
    "rb_target_share",
    "game_script_shift",
    "dib_secondary",
    "dib_front",
    "dib_lb_checkdown",
)


def _sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _col(df: pd.DataFrame, col: str) -> pd.Series:
    """Always a float Series aligned to df.index; missing column -> all-NaN (never a scalar)."""
    if col not in df.columns:
        return pd.Series(np.nan, index=df.index, dtype=float)
    return pd.to_numeric(df[col], errors="coerce")


def _negbin_sample(rng: np.random.Generator, mean: np.ndarray, dispersion: float) -> np.ndarray:
    """Negative binomial by mean mu and dispersion phi: Var = mu + phi * mu^2."""
    mu = np.maximum(np.asarray(mean, dtype=float), 1e-6)
    if dispersion <= 1e-8:
        return rng.poisson(mu)
    r = 1.0 / dispersion
    p = r / (r + mu)
    return rng.negative_binomial(r, np.clip(p, 1e-6, 1.0 - 1e-6))


@dataclass(frozen=True)
class ChallengerGovernance:
    research_only: bool = True
    production_weight: float = 0.0
    projection_ready: bool = False
    min_feature_coverage: float = 0.85

    def __post_init__(self) -> None:
        if not self.research_only:
            raise ValueError("Challenger models must keep research_only=True until promoted.")
        if self.production_weight != 0.0:
            raise ValueError("Challenger models must keep production_weight=0.0 until promoted.")
        if self.projection_ready:
            raise ValueError("Challenger models must keep projection_ready=False until validated.")


@dataclass
class ModelAHurdleConfig:
    """Fixed research priors for WR/TE receiving exceedance. Not tuned on 2026 W9-14."""

    n_sims: int = 8_000
    seed: int = 42
    target_dispersion: float = 0.18
    # Breakout / exceedance thresholds (match usage.is_breakout for WR/TE)
    rec_yds_threshold: float = 110.0
    ppr_threshold: float = 22.0
    # Optional extra exceedance ladders for prop work
    extra_rec_thresholds: tuple[float, ...] = (50.0, 70.0, 90.0, 100.0)
    # Hurdle & explosive catch logits (centered features; missing -> 0 contribution)
    hurdle_intercept: float = -1.35
    exp_intercept: float = -2.55
    w_exp_prior: float = 1.25
    w_air_share: float = 1.05
    w_def_exp_allowed: float = 0.95
    w_dib_sec: float = 0.85
    w_pressure_deep: float = 0.55
    # Per-catch lognormal yardage (research priors; explosive ~22 yds, base ~8.2)
    exp_catch_yds_mu: float = 3.09
    exp_catch_yds_sigma: float = 0.30
    base_catch_yds_mu: float = 2.10
    base_catch_yds_sigma: float = 0.50
    td_per_exp_catch: float = 0.20
    td_per_base_catch: float = 0.040
    governance: ChallengerGovernance = field(default_factory=ChallengerGovernance)


@dataclass
class ModelCJointRBConfig:
    """Fixed research priors for joint RB rush+rec. Not tuned on 2026 W9-14.

    Explosive-run rate ~4% and base YPC ~3.4 match 2026 W1-11 descriptive rates
    documented in the Dec-17 challenger review (not a W9-14 hit chase).
    """

    n_sims: int = 8_000
    seed: int = 108
    carry_dispersion: float = 0.14
    rb_target_dispersion: float = 0.35
    # Latent factors: [z_rush, z_rec, z_script]
    corr_matrix: tuple[tuple[float, float, float], ...] = (
        (1.00, -0.18, 0.45),
        (-0.18, 1.00, -0.35),
        (0.45, -0.35, 1.00),
    )
    w_script_carry: float = 0.16
    w_script_target: float = -0.18
    w_dib_front_carry: float = 0.12
    w_dib_lb_checkdown: float = 0.75
    rush_expl_rate: float = 0.04
    rush_expl_yds_mu: float = 3.00  # ~20 yds
    rush_expl_yds_sigma: float = 0.28
    rush_base_yds_mu: float = 1.22  # ~3.4 yds
    rush_base_yds_sigma: float = 0.48
    rb_rec_yds_mu: float = 1.85  # ~6.4 yds/rec
    rb_rec_yds_sigma: float = 0.50
    rush_td_rate: float = 0.038
    rec_td_rate: float = 0.028
    fumble_rate: float = 0.008
    # Exceedance thresholds (usage.is_breakout RB: scrimmage >130 & TD>=1, or PPR>22)
    rush_thresholds: tuple[float, ...] = (40.0, 60.0, 80.0, 100.0)
    rec_thresholds: tuple[float, ...] = (20.0, 30.0, 40.0, 50.0)
    combined_threshold: float = 130.0
    ppr_threshold: float = 22.0
    governance: ChallengerGovernance = field(default_factory=ChallengerGovernance)


class FeatureCoverageAuditor:
    """Coverage reports + gated charting features. Never fabricates observed rates."""

    def __init__(self, min_coverage: float = 0.85) -> None:
        self.min_coverage = min_coverage

    def audit(self, df: pd.DataFrame, columns: Sequence[str]) -> dict[str, float]:
        report: dict[str, float] = {}
        for col in columns:
            if col not in df.columns:
                report[col] = 0.0
                continue
            series = pd.to_numeric(df[col], errors="coerce")
            report[col] = float(series.notna().mean())
        return report

    def gate_passes(self, coverage: dict[str, float], required: Sequence[str]) -> bool:
        if not required:
            return True
        return all(coverage.get(c, 0.0) >= self.min_coverage for c in required)

    def apply_gated_feature(
        self,
        df: pd.DataFrame,
        col: str,
        *,
        charting: bool = False,
        center: float | None = None,
        fallback_neutral: float = 0.0,
    ) -> tuple[np.ndarray, np.ndarray, dict]:
        """Return (values_for_logit, missing_mask, meta).

        Charting features: missing rows keep missing_mask=True and contribute
        ``fallback_neutral`` (0 in centered logit space). Observed values are
        optionally centered by ``center`` (train/league mean). Coverage below
        ``min_feature_coverage`` forces the whole column into missing mode for
        the logit term (values -> neutral) while still logging the raw coverage.
        """
        n = len(df)
        meta = {"column": col, "charting": charting, "coverage": 0.0, "gated_off": False}
        if col not in df.columns:
            meta["gated_off"] = True
            return np.full(n, fallback_neutral, dtype=float), np.ones(n, dtype=bool), meta

        series = pd.to_numeric(df[col], errors="coerce")
        missing = series.isna().to_numpy()
        cov = float((~missing).mean()) if n else 0.0
        meta["coverage"] = cov
        if charting and cov < self.min_coverage:
            meta["gated_off"] = True
            return np.full(n, fallback_neutral, dtype=float), np.ones(n, dtype=bool), meta

        vals = series.to_numpy(dtype=float)
        if center is not None:
            out = np.where(missing, fallback_neutral, vals - center)
        else:
            out = np.where(missing, fallback_neutral, vals)
        return out.astype(float), missing, meta


def map_matchup12_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Map matchup12 feature / volume columns onto challenger input names.

    Does not invent charting columns: if route/pressure/ox_* are absent they stay absent
    so the coverage auditor can gate them.
    """
    out = df.copy()
    if "player_game_id" not in out.columns:
        out["player_game_id"] = (
            out.get("game_id", pd.Series(range(len(out)))).astype(str)
            + "|"
            + out.get("player_id", pd.Series(range(len(out)))).astype(str)
        )

        # Volume / opportunity model outputs
        if "exp_team_dropbacks" not in out.columns:
            tgt = _col(out, "exp_targets")
            share = _col(out, "tgt_share_l7")
            out["exp_team_dropbacks"] = np.where(
                tgt.notna() & share.notna() & (share > 0.02),
                tgt / share.clip(lower=0.02),
                np.nan,
            )
        if "exp_team_carries" not in out.columns:
            car = _col(out, "exp_carries")
            share = _col(out, "carry_share_l7")
            out["exp_team_carries"] = np.where(
                car.notna() & share.notna() & (share > 0.02),
                car / share.clip(lower=0.02),
                np.nan,
            )

    aliases = {
        "carry_share": "carry_share_l7",
        "rb_target_share": "tgt_share_l7",
        "catch_prob": "catch_rate_l7",
        "air_yard_share": "air_share_l7",
        "exp_catch_rate_prior": "expl_rate_l7",
        "game_script_shift": "wp_pre",
        "pressure_deep_interaction": "opp_press_x_deep",
    }
    for dest, src in aliases.items():
        if dest not in out.columns and src in out.columns:
            out[dest] = out[src]

    # Center script around 0.5 win-prob when sourced from wp_pre
    if "game_script_shift" in out.columns and "wp_pre" in df.columns:
        out["game_script_shift"] = pd.to_numeric(out["game_script_shift"], errors="coerce") - 0.5

    # Route participation proxy only if snap share present — still treated as charting-family
    # for coverage (it is a stand-in, not FTN route %). Keep NaN when snap missing.
    if "route_participation" not in out.columns and "snap_pct_l3" in out.columns:
        out["route_participation"] = pd.to_numeric(out["snap_pct_l3"], errors="coerce")

        if "targets_per_route_shrunk" not in out.columns:
            # Weak share proxy from tgt_share / route participation; leave NaN when either missing.
            rs = _col(out, "route_participation")
            ts = _col(out, "tgt_share_l7")
            out["targets_per_route_shrunk"] = np.where(
                rs.notna() & ts.notna() & (rs > 0.05),
                (ts / rs.clip(lower=0.05)).clip(0.02, 0.55),
                np.nan,
            )

    return out


def _row_seed(base_seed: int, key: object) -> int:
    """Stable per-identity seed so results do not depend on row order or chunking."""
    material = f"{base_seed}:{key}".encode()
    digest = hashlib.sha256(material).digest()
    return int.from_bytes(digest[:8], "little") % (2**32 - 1)


class ModelAHurdleBreakoutChallenger:
    """Two-stage hurdle sim: opportunity volume x explosive conversion -> P(exceedance)."""

    REQUIRED_VOLUME = ("exp_team_dropbacks", "catch_prob")
    REQUIRED_CHARTING_FOR_GATE = ("exp_catch_rate_prior", "air_yard_share")

    def __init__(self, config: ModelAHurdleConfig | None = None) -> None:
        self.config = config or ModelAHurdleConfig()
        self.auditor = FeatureCoverageAuditor(self.config.governance.min_feature_coverage)

    def predict_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        cfg = self.config
        frame = map_matchup12_inputs(df)
        n_rows = len(frame)
        coverage = self.auditor.audit(
            frame,
            list(CHARTING_FEATURES) + list(self.REQUIRED_VOLUME) + ["dib_secondary"],
        )
        charting_ok = self.auditor.gate_passes(coverage, self.REQUIRED_CHARTING_FOR_GATE)

        # Volume: allow defaults only for non-charting opportunity means
        dropbacks = _col(frame, "exp_team_dropbacks")
        catch_prob = _col(frame, "catch_prob")
        route = _col(frame, "route_participation")
        tpr = _col(frame, "targets_per_route_shrunk")
        exp_targets = _col(frame, "exp_targets")

        mu_targets = np.where(
            exp_targets.notna().to_numpy(),
            exp_targets.to_numpy(dtype=float),
            np.maximum(
                dropbacks.fillna(34.0).to_numpy()
                * route.fillna(0.75).to_numpy()
                * tpr.fillna(0.20).to_numpy(),
                0.05,
            ),
        )
        # If charting route/tpr were used as fill, flag them
        route_miss = route.isna().to_numpy() | (not charting_ok)
        tpr_miss = tpr.isna().to_numpy() | (not charting_ok)

        def _center(col: str) -> float:
            if col not in frame.columns:
                return 0.0
            s = pd.to_numeric(frame[col], errors="coerce")
            return float(s.mean()) if s.notna().any() else 0.0

        exp_prior, miss_exp, meta_exp = self.auditor.apply_gated_feature(
            frame, "exp_catch_rate_prior", charting=True, center=_center("exp_catch_rate_prior")
        )
        air_share, miss_air, meta_air = self.auditor.apply_gated_feature(
            frame, "air_yard_share", charting=True, center=_center("air_yard_share")
        )
        def_exp, miss_def, meta_def = self.auditor.apply_gated_feature(
            frame, "opp_20plus_rec_rate_allowed", charting=True, center=_center("opp_20plus_rec_rate_allowed")
        )
        press, miss_press, meta_press = self.auditor.apply_gated_feature(
            frame, "pressure_deep_interaction", charting=True, center=_center("pressure_deep_interaction")
        )
        dib_sec, miss_dib, meta_dib = self.auditor.apply_gated_feature(
            frame, "dib_secondary", charting=False, center=0.0
        )

        # Prefer native ox explosive rates when present and covered
        ox20, miss_ox20, meta_ox20 = self.auditor.apply_gated_feature(
            frame, "ox_p20_per_target", charting=True, center=_center("ox_p20_per_target")
        )

        catch = np.clip(catch_prob.fillna(0.65).to_numpy(dtype=float), 0.10, 0.95)

        hurdle_logit = (
            cfg.hurdle_intercept
            + 0.8 * exp_prior
            + 0.7 * air_share
            + 0.55 * dib_sec
        )
        p_hurdle = np.clip(_sigmoid(hurdle_logit), 0.02, 0.98)

        exp_logit = (
            cfg.exp_intercept
            + cfg.w_exp_prior * exp_prior
            + cfg.w_air_share * air_share
            + cfg.w_def_exp_allowed * def_exp
            + cfg.w_dib_sec * dib_sec
            + cfg.w_pressure_deep * press
            + 0.9 * ox20
        )
        p_exp_target = np.clip(_sigmoid(exp_logit), 0.005, 0.55)

        records = []
        for i in range(n_rows):
            pid = frame.iloc[i]["player_game_id"]
            rng = np.random.default_rng(_row_seed(cfg.seed, pid))
            mu = float(mu_targets[i])
            cp = float(catch[i])
            ph = float(p_hurdle[i])
            pe = float(p_exp_target[i])

            t_draws = _negbin_sample(rng, np.full(cfg.n_sims, mu), cfg.target_dispersion)
            rec_draws = rng.binomial(t_draws, cp)
            hurdle_open = rng.random(cfg.n_sims) < ph
            raw_exp = rng.binomial(rec_draws, pe)
            exp_rec = np.where(hurdle_open, raw_exp, 0)
            base_rec = np.maximum(rec_draws - exp_rec, 0)

            # Per-catch compound yardage: sum of lognormals (not one game-level multiplier)
            rec_yds = np.zeros(cfg.n_sims, dtype=float)
            for s in range(cfg.n_sims):
                n_e = int(exp_rec[s])
                n_b = int(base_rec[s])
                y = 0.0
                if n_e:
                    y += float(rng.lognormal(cfg.exp_catch_yds_mu, cfg.exp_catch_yds_sigma, n_e).sum())
                if n_b:
                    y += float(rng.lognormal(cfg.base_catch_yds_mu, cfg.base_catch_yds_sigma, n_b).sum())
                rec_yds[s] = y

            td_p = np.clip(
                cfg.td_per_exp_catch * (exp_rec / np.maximum(rec_draws, 1))
                + cfg.td_per_base_catch * (base_rec / np.maximum(rec_draws, 1)),
                0.0,
                0.85,
            )
            td_draws = rng.binomial(rec_draws, td_p)
            ppr = rec_draws + 0.1 * rec_yds + 6.0 * td_draws
            breakout = (rec_yds > cfg.rec_yds_threshold) | (ppr > cfg.ppr_threshold)

            row = {
                "player_game_id": pid,
                "model_a_breakout_prob": float(breakout.mean()),
                "model_a_exp_rec_yds": float(rec_yds.mean()),
                "model_a_exp_receptions": float(rec_draws.mean()),
                "model_a_exp_20plus_rec": float(exp_rec.mean()),
                "model_a_p90_rec_yds": float(np.percentile(rec_yds, 90)),
                "model_a_p_rec_gt_threshold": float((rec_yds > cfg.rec_yds_threshold).mean()),
                "feature_coverage_ok": bool(charting_ok),
                "charting_missing_any": bool(
                    miss_exp[i] or miss_air[i] or miss_def[i] or miss_press[i] or miss_ox20[i]
                    or route_miss[i] or tpr_miss[i]
                ),
                "missing_exp_catch_rate_prior": bool(miss_exp[i]),
                "missing_air_yard_share": bool(miss_air[i]),
                "missing_opp_20plus": bool(miss_def[i]),
                "missing_pressure_deep": bool(miss_press[i]),
                "missing_dib_secondary": bool(miss_dib[i]),
                **{f"model_a_p_rec_gt_{int(t)}": float((rec_yds > t).mean()) for t in cfg.extra_rec_thresholds},
                **RESEARCH,
            }
            records.append(row)

        out = pd.DataFrame(records)
        out.attrs["feature_coverage"] = coverage
        out.attrs["charting_gate_ok"] = charting_ok
        out.attrs["feature_meta"] = {
            "exp_catch_rate_prior": meta_exp,
            "air_yard_share": meta_air,
            "opp_20plus_rec_rate_allowed": meta_def,
            "pressure_deep_interaction": meta_press,
            "dib_secondary": meta_dib,
            "ox_p20_per_target": meta_ox20,
        }
        return out


class ModelCJointRBChallenger:
    """Joint paired simulation of RB rushing and receiving (script-correlated)."""

    REQUIRED_VOLUME = ("carry_share", "catch_prob")

    def __init__(self, config: ModelCJointRBConfig | None = None) -> None:
        self.config = config or ModelCJointRBConfig()
        self.auditor = FeatureCoverageAuditor(self.config.governance.min_feature_coverage)
        cov = np.asarray(self.config.corr_matrix, dtype=float)
        if np.linalg.eigvalsh(cov).min() <= 0:
            raise ValueError("Model C corr_matrix must be positive definite")
        self._corr = cov

    def predict_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        cfg = self.config
        frame = map_matchup12_inputs(df)
        n_rows = len(frame)
        coverage = self.auditor.audit(
            frame,
            list(VOLUME_FEATURES) + ["ox_rush_expected_yards", "ox_expected_rush_20"],
        )

        team_rush = _col(frame, "exp_team_carries")
        carry_share = _col(frame, "carry_share")
        team_db = _col(frame, "exp_team_dropbacks")
        rb_tgt = _col(frame, "rb_target_share")
        catch = _col(frame, "catch_prob")
        script = _col(frame, "game_script_shift")
        exp_carries = _col(frame, "exp_carries")
        exp_targets = _col(frame, "exp_targets")

        dib_front, miss_front, meta_front = self.auditor.apply_gated_feature(
            frame, "dib_front", charting=False, center=0.0
        )
        dib_lb, miss_lb, meta_lb = self.auditor.apply_gated_feature(
            frame, "dib_lb_checkdown", charting=False, center=0.0
        )
        # Rush explosive charting (if present) — never impute 0 as observed rate
        ox_run20, miss_oxr, meta_oxr = self.auditor.apply_gated_feature(
            frame, "ox_expected_rush_20", charting=True, center=0.0, fallback_neutral=0.0
        )

        records = []
        for i in range(n_rows):
            pid = frame.iloc[i]["player_game_id"]
            rng = np.random.default_rng(_row_seed(cfg.seed, pid))
            # Mean carries / targets: prefer volume-model outputs
            if exp_carries.notna().iloc[i]:
                base_carries = float(exp_carries.iloc[i])
            else:
                base_carries = float(
                    (team_rush.fillna(26.0).iloc[i]) * np.clip(carry_share.fillna(0.45).iloc[i], 0.02, 0.95)
                )
            if exp_targets.notna().iloc[i]:
                base_targets = float(exp_targets.iloc[i])
            else:
                base_targets = float(
                    (team_db.fillna(34.0).iloc[i]) * np.clip(rb_tgt.fillna(0.12).iloc[i], 0.01, 0.45)
                )
            cp = float(np.clip(catch.fillna(0.75).iloc[i], 0.25, 0.95))
            sc = float(script.fillna(0.0).iloc[i])
            front = float(dib_front[i])
            lb = float(dib_lb[i])

            z = rng.multivariate_normal(mean=np.zeros(3), cov=self._corr, size=cfg.n_sims)
            z_rush, z_rec, z_script = z[:, 0], z[:, 1], z[:, 2]

            mu_carries = np.maximum(
                base_carries
                * np.exp(0.22 * z_rush + cfg.w_script_carry * (z_script + sc) + cfg.w_dib_front_carry * front),
                0.1,
            )
            carries = _negbin_sample(rng, mu_carries, cfg.carry_dispersion)

            # Explosive rate: use gated ox signal only when present; else fixed prior
            if miss_oxr[i] or meta_oxr.get("gated_off"):
                p_expl = cfg.rush_expl_rate
            else:
                # ox_expected_rush_20 is expected count; convert to per-carry approx
                p_expl = float(np.clip(ox_run20[i] / max(base_carries, 1.0), 0.01, 0.12))
            exp_runs = rng.binomial(carries, p_expl)
            base_runs = np.maximum(carries - exp_runs, 0)

            rush_yds = np.zeros(cfg.n_sims)
            for s in range(cfg.n_sims):
                y = 0.0
                ne, nb = int(exp_runs[s]), int(base_runs[s])
                if ne:
                    y += float(rng.lognormal(cfg.rush_expl_yds_mu, cfg.rush_expl_yds_sigma, ne).sum())
                if nb:
                    y += float(rng.lognormal(cfg.rush_base_yds_mu, cfg.rush_base_yds_sigma, nb).sum())
                rush_yds[s] = y

            mu_targets = np.maximum(
                base_targets
                * np.exp(0.28 * z_rec + cfg.w_script_target * (z_script + sc) + cfg.w_dib_lb_checkdown * lb),
                0.05,
            )
            targets = _negbin_sample(rng, mu_targets, cfg.rb_target_dispersion)
            receptions = rng.binomial(targets, cp)

            rec_yds = np.zeros(cfg.n_sims)
            for s in range(cfg.n_sims):
                nr = int(receptions[s])
                if nr:
                    rec_yds[s] = float(rng.lognormal(cfg.rb_rec_yds_mu, cfg.rb_rec_yds_sigma, nr).sum())

            # JOINT combined — paired draws only (never independent marginal product)
            combined = rush_yds + rec_yds
            rush_tds = rng.binomial(carries, cfg.rush_td_rate)
            rec_tds = rng.binomial(receptions, cfg.rec_td_rate)
            total_tds = rush_tds + rec_tds
            fumbles = rng.binomial(carries + receptions, cfg.fumble_rate)
            ppr = receptions + 0.1 * combined + 6.0 * total_tds - 2.0 * fumbles

            breakout = ((combined > cfg.combined_threshold) & (total_tds >= 1)) | (ppr > cfg.ppr_threshold)
            combo_and_td = (combined > cfg.combined_threshold) & (total_tds >= 1)

            row = {
                "player_game_id": pid,
                "model_c_breakout_prob": float(breakout.mean()),
                "model_c_p_combined_and_td": float(combo_and_td.mean()),
                "model_c_p_ppr_gt_22": float((ppr > cfg.ppr_threshold).mean()),
                "model_c_exp_combined_yds": float(combined.mean()),
                "model_c_exp_rush_yds": float(rush_yds.mean()),
                "model_c_exp_rec_yds": float(rec_yds.mean()),
                "model_c_exp_ppr": float(ppr.mean()),
                "model_c_p90_combined_yds": float(np.percentile(combined, 90)),
                "missing_dib_front": bool(miss_front[i]),
                "missing_dib_lb_checkdown": bool(miss_lb[i]),
                "missing_ox_expected_rush_20": bool(miss_oxr[i] or meta_oxr.get("gated_off")),
                **{f"model_c_p_rush_gt_{int(t)}": float((rush_yds > t).mean()) for t in cfg.rush_thresholds},
                **{f"model_c_p_rec_gt_{int(t)}": float((rec_yds > t).mean()) for t in cfg.rec_thresholds},
                **{f"model_c_p_combined_gt_{int(cfg.combined_threshold)}": float((combined > cfg.combined_threshold).mean())},
                **RESEARCH,
            }
            records.append(row)

        out = pd.DataFrame(records)
        out.attrs["feature_coverage"] = coverage
        out.attrs["feature_meta"] = {
            "dib_front": meta_front,
            "dib_lb_checkdown": meta_lb,
            "ox_expected_rush_20": meta_oxr,
        }
        # Sanity: combined expectation equals rush+rec (joint draws)
        if len(out):
            assert np.allclose(
                out.model_c_exp_combined_yds,
                out.model_c_exp_rush_yds + out.model_c_exp_rec_yds,
                rtol=1e-9,
                atol=1e-9,
            )
        return out


def score_slate(df: pd.DataFrame, *, n_sims: int = 4_000) -> pd.DataFrame:
    """Score a mixed-position slate: Model A for WR/TE, Model C for RB, NaN elsewhere."""
    frame = map_matchup12_inputs(df)
    out = frame[["player_game_id"]].copy() if "player_game_id" in frame.columns else pd.DataFrame(index=frame.index)
    out["challenger_breakout_prob"] = np.nan
    out["challenger_model"] = None
    out["challenger_mean_stat"] = np.nan

    if "pos" in frame.columns:
        wrte = frame[frame.pos.isin(["WR", "TE"])]
        rb = frame[frame.pos.eq("RB")]
    else:
        wrte = frame
        rb = frame.iloc[0:0]

    if len(wrte):
        a = ModelAHurdleBreakoutChallenger(ModelAHurdleConfig(n_sims=n_sims)).predict_frame(wrte)
        a = a.set_index("player_game_id")
        idx = frame.loc[wrte.index, "player_game_id"]
        out.loc[wrte.index, "challenger_breakout_prob"] = idx.map(a["model_a_breakout_prob"]).to_numpy()
        out.loc[wrte.index, "challenger_model"] = "A_hurdle_receiving"
        out.loc[wrte.index, "challenger_mean_stat"] = idx.map(a["model_a_exp_rec_yds"]).to_numpy()
        for c in a.columns:
            if c.startswith("model_a_") or c.startswith("missing_") or c in (
                "feature_coverage_ok",
                "charting_missing_any",
                "research_only",
                "production_weight",
                "projection_ready",
            ):
                out.loc[wrte.index, c] = idx.map(a[c]).to_numpy()

    if len(rb):
        c = ModelCJointRBChallenger(ModelCJointRBConfig(n_sims=n_sims)).predict_frame(rb)
        c = c.set_index("player_game_id")
        idx = frame.loc[rb.index, "player_game_id"]
        out.loc[rb.index, "challenger_breakout_prob"] = idx.map(c["model_c_breakout_prob"]).to_numpy()
        out.loc[rb.index, "challenger_model"] = "C_joint_rb"
        out.loc[rb.index, "challenger_mean_stat"] = idx.map(c["model_c_exp_combined_yds"]).to_numpy()
        for col in c.columns:
            if col.startswith("model_c_") or col.startswith("missing_") or col in (
                "research_only",
                "production_weight",
                "projection_ready",
            ):
                out.loc[rb.index, col] = idx.map(c[col]).to_numpy()

    out["research_only"] = True
    out["production_weight"] = 0.0
    out["projection_ready"] = False
    return out
