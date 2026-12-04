"""Research-only correlated receiver tails using conserved team target budgets."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np


@dataclass(frozen=True)
class PlayerPrior:
    player_id: str
    availability: str
    target_weight: float | None
    catch_probability: float | None = None
    yards_per_catch_mean: float | None = None
    yards_per_catch_sd: float | None = None


@dataclass(frozen=True)
class PlayerDraws:
    targets: np.ndarray
    receptions: np.ndarray | None
    yards: np.ndarray | None


@dataclass(frozen=True)
class BreakoutResult:
    team_target_budgets: np.ndarray
    no_target_attempts: np.ndarray | None
    baseline: Mapping[str, PlayerDraws]
    counterfactual: Mapping[str, PlayerDraws] | None
    player_status: Mapping[str, str]


def _counts(values, label):
    arr = np.asarray(values)
    if (arr.ndim != 1 or not arr.size or arr.dtype.kind not in 'iuf'
            or not np.all(np.isfinite(arr)) or np.any(arr < 0)
            or np.any(arr >= 10**9) or np.any(np.floor(arr) != arr)):
        raise ValueError(f'{label} must be a nonempty vector of nonnegative integer counts below 1e9')
    return arr.astype(np.int64)


def _multinomial(rng, totals, weights):
    """Sequential conditional binomials, equivalent to independent multinomials."""
    remain = totals.copy()
    if weights.ndim == 1:
        weights = np.broadcast_to(weights, (len(totals), len(weights)))
    cols = []
    for i in range(weights.shape[1] - 1):
        denom = weights[:, i:].sum(axis=1)
        frac = np.divide(weights[:, i], denom, out=np.zeros(len(totals)), where=denom > 0)
        counts = rng.binomial(remain, np.clip(frac, 0, 1))
        cols.append(counts)
        remain -= counts
    return np.column_stack([*cols, remain])


def _production(rng, prior, targets):
    catches = rng.binomial(targets, prior.catch_probability)
    mean, sd = prior.yards_per_catch_mean, prior.yards_per_catch_sd
    # Positive-support catch-yard approximation, not an exact play/lateral model.
    # Negative catch yards are not represented; decline unsupported production.
    if sd == 0:
        return catches, catches * mean
    yards = np.zeros(len(catches))
    active = catches > 0
    with np.errstate(over='ignore', divide='ignore', under='ignore', invalid='ignore'):
        shape = np.square(np.divide(mean, sd))
        scale = np.square(sd) / mean
        shapes = catches[active] * shape
    if not np.isfinite(shape) or not np.isfinite(scale) or shape <= 0 or scale <= 0 or not np.all(np.isfinite(shapes)):
        raise ValueError(f'unstable gamma yard parameters: {prior.player_id}')
    yards[active] = rng.gamma(shapes, scale)
    if not np.all(np.isfinite(yards)):
        raise ValueError(f'nonfinite simulated receiving yards: {prior.player_id}')
    return catches, yards


def simulate_breakout(
    players: Sequence[PlayerPrior],
    *,
    seed: int,
    team_target_budgets=None,
    team_attempts=None,
    no_target_attempts=None,
    concentration: float,
    suppress_player_id: str | None = None,
    suppress_fraction: float = 0.0,
    redistribution_weights: Mapping[str, float] | None = None,
) -> BreakoutResult:
    """Run paired target/reception/yard scenarios on an explicitly defined budget.

    Use player targets directly, or pass attempts minus consistently counted
    non-target attempts (e.g. throwaways/spikes). Laterals are not independent
    targets and should not appear in either count as a separate event. Sacks
    and scrambles are not attempts. Unknown players are not zero: they have no
    named draws, and an explicit positive OTHER must represent unallocated team
    target weight. No target assignment is inferred from injury participation.
    Counterfactual suppression is a sensitivity, not a probability or a fitted
    defense effect. Released targets go to explicitly supported recipients only.
    """
    if team_target_budgets is not None:
        if team_attempts is not None or no_target_attempts is not None:
            raise ValueError('supply target budgets or attempts with non-target counts, not both')
        totals, residual_attempts = _counts(team_target_budgets, 'team_target_budgets'), None
    else:
        if team_attempts is None or no_target_attempts is None:
            raise ValueError('explicit target budget or explicit non-target attempts required')
        attempts = _counts(team_attempts, 'team_attempts')
        residual_attempts = _counts(no_target_attempts, 'no_target_attempts')
        if attempts.shape != residual_attempts.shape or np.any(residual_attempts > attempts):
            raise ValueError('non-target counts must align with and not exceed attempts')
        totals = attempts - residual_attempts
    if not np.isfinite(concentration) or concentration <= 0:
        raise ValueError('concentration must be positive and finite')
    if not np.isfinite(suppress_fraction) or not 0 <= suppress_fraction <= 1:
        raise ValueError('suppress_fraction must lie within [0, 1]')

    status, priors, weights = {}, {}, []
    zero = []
    for p in players:
        if not isinstance(p.player_id, str) or not p.player_id.strip() or p.player_id in status:
            raise ValueError('player IDs must be nonempty and unique')
        if p.availability not in ('available', 'conditional_available', 'unavailable', 'unknown'):
            raise ValueError(f'invalid availability: {p.player_id}')
        if p.target_weight is not None and (not np.isfinite(p.target_weight) or p.target_weight < 0):
            raise ValueError(f'invalid target weight: {p.player_id}')
        if p.player_id == 'OTHER' and (
            p.availability != 'available' or p.target_weight is None or p.target_weight <= 0
            or any(x is not None for x in (
                p.catch_probability, p.yards_per_catch_mean, p.yards_per_catch_sd
            ))
        ):
            raise ValueError('OTHER requires a positive supported target weight and no production')
        if p.availability == 'unavailable':
            status[p.player_id] = 'unavailable_zero'
            zero.append(p.player_id)
            continue
        if p.availability == 'unknown' or p.target_weight is None or p.target_weight == 0:
            status[p.player_id] = ('availability_unknown' if p.availability == 'unknown'
                                   else 'role_unknown')
            continue
        data = (p.catch_probability, p.yards_per_catch_mean, p.yards_per_catch_sd)
        if all(x is not None for x in data):
            cp, mean, sd = data
            if (not all(np.isfinite(x) for x in data) or not 0 <= cp <= 1
                    or mean < 0 or sd < 0 or (mean == 0 and sd > 0)):
                raise ValueError(f'invalid production parameters: {p.player_id}')
        elif any(x is not None for x in data):
            raise ValueError(f'partial production parameters: {p.player_id}')
        status[p.player_id] = ('team_target_residual' if p.player_id == 'OTHER'
                               else 'modeled_conditional' if p.availability == 'conditional_available'
                               else 'modeled')
        if data[0] is None and p.player_id != 'OTHER':
            status[p.player_id] += '_targets_only'
        priors[p.player_id] = p
        weights.append(p.target_weight)
    if any(s in ('availability_unknown', 'role_unknown') for s in status.values()) and 'OTHER' not in priors:
        raise ValueError('explicit OTHER target weight required for unknown players')
    if not priors:
        raise ValueError('at least one supported modeled role required')

    ids = list(priors)
    rng_targets, rng_counterfactual, rng_production, rng_alt_production = (
        np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(4)
    )
    weights = np.array(weights)
    with np.errstate(over='ignore', invalid='ignore'):
        alphas = concentration * (weights / weights.sum())
    if np.any(~np.isfinite(alphas)) or np.any(alphas <= 0):
        raise ValueError('invalid Dirichlet parameters from target weights')
    share = rng_targets.dirichlet(alphas, size=len(totals))
    if not np.all(np.isfinite(share)):
        raise ValueError('Dirichlet parameters numerically unstable')
    original = _multinomial(rng_targets, totals, share)
    altered = None
    if suppress_player_id is not None:
        if suppress_player_id not in priors or suppress_player_id == 'OTHER':
            raise ValueError('suppressed player must be supported and modeled')
        if not redistribution_weights:
            raise ValueError('explicit supported redistribution weights required')
        transfer = np.zeros(len(ids))
        for pid, weight in redistribution_weights.items():
            if pid not in priors or pid == suppress_player_id or not np.isfinite(weight) or weight <= 0:
                raise ValueError('invalid redistribution recipient or weight')
            transfer[ids.index(pid)] = weight
        if not np.isfinite(transfer.sum()):
            raise ValueError('invalid redistribution weight sum')
        idx = ids.index(suppress_player_id)
        released = rng_counterfactual.binomial(original[:, idx], suppress_fraction)
        recipients = np.flatnonzero(transfer)
        altered = original.copy()
        altered[:, recipients] += _multinomial(rng_counterfactual, released, transfer[recipients])
        altered[:, idx] -= released
    elif suppress_fraction != 0 or redistribution_weights is not None:
        raise ValueError('declare a suppressed player before specifying suppression')

    # Keep the baseline unchanged when adding or changing a sensitivity. A
    # random subset of original catches stays when targets are removed; the
    # gamma sum splits by its conditional beta law. Added targets draw new
    # catches/yards and share all the unchanged events on the same trial.
    base, alternate = {}, {} if altered is not None else None
    for i, (pid, p) in enumerate(priors.items()):
        initial = original[:, i]
        changed = initial if altered is None else altered[:, i]
        if p.catch_probability is None:
            base[pid] = PlayerDraws(initial, None, None)
            if alternate is not None:
                alternate[pid] = PlayerDraws(changed, None, None)
            continue
        catches, yards = _production(rng_production, p, initial)
        base[pid] = PlayerDraws(initial, catches, yards)
        if alternate is None:
            continue
        new_catches, new_yards = catches.copy(), yards.copy()
        removed = changed < initial
        if np.any(removed):
            new_catches[removed] = rng_alt_production.hypergeometric(
                catches[removed], initial[removed] - catches[removed], changed[removed]
            )
            new_yards[removed & (new_catches == 0)] = 0
            split = removed & (new_catches > 0) & (new_catches < catches)
            if np.any(split):
                if p.yards_per_catch_sd == 0:
                    new_yards[split] = new_catches[split] * p.yards_per_catch_mean
                else:
                    shape = (p.yards_per_catch_mean / p.yards_per_catch_sd) ** 2
                    new_yards[split] *= rng_alt_production.beta(
                        shape * new_catches[split], shape * (catches[split] - new_catches[split])
                    )
        extra_catches, extra_yards = _production(
            rng_alt_production, p, np.maximum(changed - initial, 0)
        )
        alternate[pid] = PlayerDraws(changed, new_catches + extra_catches, new_yards + extra_yards)
    for pid in zero:
        counts = np.zeros_like(totals)
        base[pid] = PlayerDraws(counts, counts.copy(), np.zeros(len(totals)))
        if alternate is not None:
            alternate[pid] = base[pid]
    return BreakoutResult(totals, residual_attempts, base, alternate, status)


def conditional_tail(
    draws: PlayerDraws, *, min_targets: int, min_yards: float
) -> dict[str, float | int | None]:
    """Expose denominators; no production or empty conditioning is not zero."""
    if (not isinstance(min_targets, (int, np.integer)) or min_targets < 0
            or not np.isfinite(min_yards)):
        raise ValueError('invalid thresholds')
    condition = draws.targets >= min_targets
    count = int(condition.sum())
    probability = (None if draws.yards is None or not count
                   else float(np.mean(draws.yards[condition] >= min_yards)))
    return {'total_draws': len(draws.targets), 'conditioning_draws': count,
            'target_tail': float(condition.mean()), 'yards_given_target_tail': probability}
