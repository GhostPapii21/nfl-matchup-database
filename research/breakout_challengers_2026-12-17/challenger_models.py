"""Research-only challengers: Model A (WR/TE hurdle breakout) and Model C (joint RB rushing and receiving).

Pasted by the user on Dec 17, 2026. One behavioural change from the paste, marked CHANGE below: numeric input columns are
read through `_num`, so a missing column falls back to its default instead of raising AttributeError
('float' object has no attribute 'fillna'). Nothing else was altered. Governance is unchanged: research_only,
production_weight 0.0, projection_ready False. Not wired into the board, the brief, any lock or any betting rule.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Dict, Optional

import numpy as np
import pandas as pd


def _sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _num(df: pd.DataFrame, col: str, default: float) -> np.ndarray:
    """CHANGE: numeric column as a float array, `default` where the column is missing or a value is not numeric."""
    if col not in df.columns:
        return np.full(len(df), default, dtype=float)
    return pd.to_numeric(df[col], errors="coerce").fillna(default).to_numpy(dtype=float)


def _negbin_sample(
    rng: np.random.Generator,
    mean: np.ndarray,
    dispersion: float,
) -> np.ndarray:
    """
    Parameterize Negative Binomial by mean mu and dispersion phi where:
    Var(Y) = mu + phi * mu^2  =>  r = 1 / phi, p = r / (r + mu).
    """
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
    n_sims: int = 10_000
    seed: int = 42
    target_dispersion: float = 0.18
    # Hurdle & explosive catch logits
    hurdle_intercept: float = -1.35
    exp_intercept: float = -2.45
    w_exp_prior: float = 1.40
    w_air_share: float = 1.15
    w_def_exp_allowed: float = 1.10
    w_dib_sec: float = 0.95
    w_pressure_deep: float = 0.65
    # Yardage distributions (log-space)
    exp_catch_yds_mu: float = 3.24      # exp(3.24) ~ 25.5 yds
    exp_catch_yds_sigma: float = 0.32
    base_catch_yds_mu: float = 2.15      # exp(2.15) ~ 8.6 yds
    base_catch_yds_sigma: float = 0.55
    td_per_exp_catch: float = 0.22
    td_per_base_catch: float = 0.045
    governance: ChallengerGovernance = field(default_factory=ChallengerGovernance)


@dataclass
class ModelCJointRBConfig:
    n_sims: int = 10_000
    seed: int = 108
    carry_dispersion: float = 0.14
    rb_target_dispersion: float = 0.35
    # Correlation matrix across [z_rush, z_rec, z_script]
    corr_matrix: tuple[tuple[float, float, float], ...] = (
        (1.00, -0.18, 0.45),
        (-0.18, 1.00, -0.35),
        (0.45, -0.35, 1.00),
    )
    w_script_carry: float = 0.16
    w_script_target: float = -0.18
    w_dib_front_carry: float = 0.14
    w_dib_lb_checkdown: float = 0.85
    # Yardage & TD parameters
    rush_expl_rate: float = 0.11
    rush_expl_yds_mu: float = 3.05        # ~21.1 yds
    rush_expl_yds_sigma: float = 0.30
    rush_base_yds_mu: float = 1.25        # ~3.5 yds
    rush_base_yds_sigma: float = 0.50
    rb_rec_yds_mu: float = 1.92           # ~6.8 yds/rec
    rb_rec_yds_sigma: float = 0.52
    rush_td_rate: float = 0.042
    rec_td_rate: float = 0.030
    fumble_rate: float = 0.008
    governance: ChallengerGovernance = field(default_factory=ChallengerGovernance)


class FeatureCoverageAuditor:
    """Enforces explicit coverage checks without silently replacing missing rates with 0."""

    def __init__(self, min_coverage: float = 0.85) -> None:
        self.min_coverage = min_coverage

    def audit(self, df: pd.DataFrame, columns: list[str]) -> Dict[str, float]:
        report: Dict[str, float] = {}
        for col in columns:
            if col not in df.columns:
                report[col] = 0.0
                continue
            cov = float(df[col].notna().mean())
            report[col] = cov
        return report

    def apply_gated_feature(
        self,
        df: pd.DataFrame,
        col: str,
        fallback_neutral: float = 0.0,
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Returns (values, missing_mask).
        Never fabricates values; if missing, flags missing_mask=True and sets
        the feature term to fallback_neutral (typically 0.0 in centered/logit space).
        """
        if col not in df.columns:
            n = len(df)
            return np.full(n, fallback_neutral, dtype=float), np.ones(n, dtype=bool)
        series = pd.to_numeric(df[col], errors="coerce")
        missing = series.isna().to_numpy()
        values = series.fillna(fallback_neutral).to_numpy(dtype=float)
        return values, missing


class ModelAHurdleBreakoutChallenger:
    """
    Model A: Two-stage hurdle simulation for WR/TE receiving yards & breakout exceedance.
    Breakout label: rec_yds > 110 OR ppr > 22.
    """

    def __init__(self, config: Optional[ModelAHurdleConfig] = None) -> None:
        self.config = config or ModelAHurdleConfig()
        self.auditor = FeatureCoverageAuditor(self.config.governance.min_feature_coverage)

    def predict_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        cfg = self.config
        rng = np.random.default_rng(cfg.seed)
        n_rows = len(df)
        n_sims = cfg.n_sims

        dropbacks = _num(df, "exp_team_dropbacks", 34.0)
        route_share = _num(df, "route_participation", 0.75)
        tpr = _num(df, "targets_per_route_shrunk", 0.20)
        catch_prob = np.clip(_num(df, "catch_prob", 0.65), 0.10, 0.95)

        exp_prior, _ = self.auditor.apply_gated_feature(df, "exp_catch_rate_prior", 0.0)
        air_share, _ = self.auditor.apply_gated_feature(df, "air_yard_share", 0.0)
        def_exp, _ = self.auditor.apply_gated_feature(df, "opp_20plus_rec_rate_allowed", 0.0)
        dib_sec, _ = self.auditor.apply_gated_feature(df, "dib_secondary", 0.0)
        press_deep, _ = self.auditor.apply_gated_feature(df, "pressure_deep_interaction", 0.0)

        mu_targets = np.maximum(dropbacks * route_share * tpr, 0.05)

        hurdle_logit = cfg.hurdle_intercept + 0.8 * exp_prior + 0.7 * air_share + 0.6 * dib_sec
        p_hurdle = np.clip(_sigmoid(hurdle_logit), 0.02, 0.98)

        exp_logit = (
            cfg.exp_intercept
            + cfg.w_exp_prior * exp_prior
            + cfg.w_air_share * air_share
            + cfg.w_def_exp_allowed * def_exp
            + cfg.w_dib_sec * dib_sec
            + cfg.w_pressure_deep * press_deep
        )
        p_exp_target = np.clip(_sigmoid(exp_logit), 0.005, 0.60)

        # Simulate (n_rows, n_sims)
        # To keep memory bounded for large evaluation frames, chunk by row blocks
        chunk_size = 250
        out_records = []

        for start in range(0, n_rows, chunk_size):
            end = min(start + chunk_size, n_rows)
            m = end - start

            mu_t_b = mu_targets[start:end, None]
            cp_b = catch_prob[start:end, None]
            ph_b = p_hurdle[start:end, None]
            pe_b = p_exp_target[start:end, None]

            t_draws = _negbin_sample(rng, np.broadcast_to(mu_t_b, (m, n_sims)), cfg.target_dispersion)
            rec_draws = rng.binomial(t_draws, cp_b)

            hurdle_open = rng.random((m, n_sims)) < ph_b
            raw_exp_draws = rng.binomial(rec_draws, pe_b)
            exp_rec_draws = np.where(hurdle_open, raw_exp_draws, 0)
            base_rec_draws = np.maximum(rec_draws - exp_rec_draws, 0)

            # Expected yardage per draw via central/lognormal mean for fast vectorized scoring
            exp_yds_mean_per_rec = math.exp(cfg.exp_catch_yds_mu + 0.5 * cfg.exp_catch_yds_sigma**2)
            base_yds_mean_per_rec = math.exp(cfg.base_catch_yds_mu + 0.5 * cfg.base_catch_yds_sigma**2)

            # Add draw-level noise on yardage per reception
            exp_mult = rng.lognormal(0.0, 0.15, size=(m, n_sims))
            base_mult = rng.lognormal(0.0, 0.15, size=(m, n_sims))

            rec_yds_draws = (
                exp_rec_draws * exp_yds_mean_per_rec * exp_mult
                + base_rec_draws * base_yds_mean_per_rec * base_mult
            )
            td_prob_draw = np.clip(
                cfg.td_per_exp_catch * (exp_rec_draws / np.maximum(rec_draws, 1))
                + cfg.td_per_base_catch * (base_rec_draws / np.maximum(rec_draws, 1)),
                0.0,
                0.85,
            )
            td_draws = rng.binomial(rec_draws, td_prob_draw)
            ppr_draws = rec_draws + 0.1 * rec_yds_draws + 6.0 * td_draws

            breakout_hits = (rec_yds_draws > 110.0) | (ppr_draws > 22.0)

            for idx in range(m):
                row_idx = start + idx
                out_records.append(
                    {
                        "player_game_id": df.iloc[row_idx].get("player_game_id", row_idx),
                        "model_a_breakout_prob": float(breakout_hits[idx].mean()),
                        "model_a_exp_rec_yds": float(rec_yds_draws[idx].mean()),
                        "model_a_exp_receptions": float(rec_draws[idx].mean()),
                        "model_a_exp_20plus_rec": float(exp_rec_draws[idx].mean()),
                        "model_a_p90_rec_yds": float(np.percentile(rec_yds_draws[idx], 90)),
                        "research_only": cfg.governance.research_only,
                        "production_weight": cfg.governance.production_weight,
                        "projection_ready": cfg.governance.projection_ready,
                    }
                )

        return pd.DataFrame(out_records)


class ModelCJointRBChallenger:
    """
    Model C: Joint paired simulation of RB rushing and receiving outcomes.
    Breakout label: (combined_yds > 130 AND td_total >= 1) OR ppr > 22.
    """

    def __init__(self, config: Optional[ModelCJointRBConfig] = None) -> None:
        self.config = config or ModelCJointRBConfig()
        self.auditor = FeatureCoverageAuditor(self.config.governance.min_feature_coverage)

    def predict_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        cfg = self.config
        rng = np.random.default_rng(cfg.seed)
        n_rows = len(df)
        n_sims = cfg.n_sims
        cov_mat = np.asarray(cfg.corr_matrix, dtype=float)

        team_rush_att = _num(df, "exp_team_carries", 26.0)
        carry_share = np.clip(_num(df, "carry_share", 0.45), 0.02, 0.95)
        team_dropbacks = _num(df, "exp_team_dropbacks", 34.0)
        rb_target_share = np.clip(_num(df, "rb_target_share", 0.12), 0.01, 0.45)
        catch_prob = np.clip(_num(df, "catch_prob", 0.75), 0.25, 0.95)
        script_shift = _num(df, "game_script_shift", 0.0)
        dib_front, _ = self.auditor.apply_gated_feature(df, "dib_front", 0.0)
        dib_lb, _ = self.auditor.apply_gated_feature(df, "dib_lb_checkdown", 0.0)

        out_records = []
        chunk_size = 200

        for start in range(0, n_rows, chunk_size):
            end = min(start + chunk_size, n_rows)
            m = end - start

            # Draw correlated latent factors: shape (m, n_sims, 3)
            z = rng.multivariate_normal(mean=np.zeros(3), cov=cov_mat, size=(m, n_sims))
            z_rush = z[:, :, 0]
            z_rec = z[:, :, 1]
            z_script = z[:, :, 2]

            script_b = script_shift[start:end, None]
            c_share_b = carry_share[start:end, None]
            t_att_b = team_rush_att[start:end, None]
            t_share_b = rb_target_share[start:end, None]
            t_db_b = team_dropbacks[start:end, None]
            cp_b = catch_prob[start:end, None]
            front_b = dib_front[start:end, None]
            lb_b = dib_lb[start:end, None]

            mu_carries = np.maximum(
                t_att_b
                * c_share_b
                * np.exp(0.22 * z_rush + cfg.w_script_carry * (z_script + script_b) + cfg.w_dib_front_carry * front_b),
                0.1,
            )
            carries = _negbin_sample(rng, mu_carries, cfg.carry_dispersion)

            exp_runs = rng.binomial(carries, cfg.rush_expl_rate)
            base_runs = np.maximum(carries - exp_runs, 0)

            rush_expl_mean = math.exp(cfg.rush_expl_yds_mu + 0.5 * cfg.rush_expl_yds_sigma**2)
            rush_base_mean = math.exp(cfg.rush_base_yds_mu + 0.5 * cfg.rush_base_yds_sigma**2)
            rush_yds = (
                exp_runs * rush_expl_mean * rng.lognormal(0.0, 0.14, size=(m, n_sims))
                + base_runs * rush_base_mean * rng.lognormal(0.0, 0.14, size=(m, n_sims))
            )

            mu_targets = np.maximum(
                t_db_b
                * t_share_b
                * np.exp(0.28 * z_rec + cfg.w_script_target * (z_script + script_b) + cfg.w_dib_lb_checkdown * lb_b),
                0.05,
            )
            targets = _negbin_sample(rng, mu_targets, cfg.rb_target_dispersion)
            receptions = rng.binomial(targets, cp_b)

            rb_rec_mean = math.exp(cfg.rb_rec_yds_mu + 0.5 * cfg.rb_rec_yds_sigma**2)
            rec_yds = receptions * rb_rec_mean * rng.lognormal(0.0, 0.18, size=(m, n_sims))

            combined_yds = rush_yds + rec_yds
            rush_tds = rng.binomial(carries, cfg.rush_td_rate)
            rec_tds = rng.binomial(receptions, cfg.rec_td_rate)
            total_tds = rush_tds + rec_tds
            fumbles = rng.binomial(carries + receptions, cfg.fumble_rate)

            ppr = receptions + 0.1 * combined_yds + 6.0 * total_tds - 2.0 * fumbles
            breakout_hits = ((combined_yds > 130.0) & (total_tds >= 1)) | (ppr > 22.0)

            for idx in range(m):
                row_idx = start + idx
                out_records.append(
                    {
                        "player_game_id": df.iloc[row_idx].get("player_game_id", row_idx),
                        "model_c_breakout_prob": float(breakout_hits[idx].mean()),
                        "model_c_exp_combined_yds": float(combined_yds[idx].mean()),
                        "model_c_exp_rush_yds": float(rush_yds[idx].mean()),
                        "model_c_exp_rec_yds": float(rec_yds[idx].mean()),
                        "model_c_exp_ppr": float(ppr[idx].mean()),
                        "research_only": cfg.governance.research_only,
                        "production_weight": cfg.governance.production_weight,
                        "projection_ready": cfg.governance.projection_ready,
                    }
                )

        return pd.DataFrame(out_records)
