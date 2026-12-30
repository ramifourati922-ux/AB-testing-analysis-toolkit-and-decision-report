"""Peeking, and two valid ways to look at results early.

* Group sequential design: Lan-DeMets alpha spending (O'Brien-Fleming or Pocock type). The number of
  looks is planned and the boundary at each look is known in advance.
* mSPRT: a mixture sequential probability ratio test. Always valid, any number of looks, less power.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

import numpy as np
from scipy import stats
from scipy.integrate import simpson
from scipy.optimize import brentq
from scipy.special import ndtr

Spending = Literal["obrien_fleming", "pocock"]
_Z_CAP = 8.0
_SQRT_2PI = np.sqrt(2 * np.pi)


def alpha_spent(t: float, alpha: float = 0.05, spending: Spending = "obrien_fleming") -> float:
    """Two-sided type I error that may be used once a fraction ``t`` of the sample is collected."""
    side, t = alpha / 2, min(t, 1.0)
    if spending == "obrien_fleming":
        return float(2 * 2 * stats.norm.sf(stats.norm.ppf(1 - side / 2) / np.sqrt(t)))
    return float(2 * side * np.log(1 + (np.e - 1) * t))


@lru_cache(maxsize=256)
def _boundaries(fractions: tuple[float, ...], alpha: float, spending: Spending) -> tuple[float, ...]:
    grid_size = 801
    bounds: list[float] = []
    spent = 0.0
    grid = density = np.empty(0)
    for k, t in enumerate(fractions):
        target = alpha_spent(t, alpha, spending) - spent
        step = np.sqrt(t - (fractions[k - 1] if k else 0.0))

        def crossing(
            z: float, t: float = t, step: float = step, grid: np.ndarray = grid, density: np.ndarray = density
        ) -> float:
            """P(|Z_k| > z and no earlier crossing), by symmetry twice the upper tail."""
            limit = z * np.sqrt(t)
            if density.size == 0:
                return float(2 * stats.norm.sf(limit / step))
            return float(2 * simpson(density * ndtr((grid - limit) / step), x=grid))

        # Early O'Brien-Fleming looks spend almost nothing: the boundary is capped at |z| = 8.
        def gap(z: float, target: float = target, crossing: Callable[[float], float] = crossing) -> float:
            return crossing(z) - target

        z = _Z_CAP if gap(_Z_CAP) >= 0 else float(brentq(gap, 0, _Z_CAP))
        spent += crossing(z)
        bounds.append(z)
        limit = z * np.sqrt(t)
        new_grid = np.linspace(-limit, limit, grid_size)
        if density.size == 0:
            new_density = np.exp(-0.5 * (new_grid / step) ** 2) / (step * _SQRT_2PI)
        else:
            kernel = np.exp(-0.5 * ((new_grid[:, None] - grid[None, :]) / step) ** 2) / (step * _SQRT_2PI)
            new_density = simpson(kernel * density, x=grid, axis=1)
        grid, density = new_grid, new_density
    return tuple(bounds)


def boundaries(
    fractions: Sequence[float], alpha: float = 0.05, spending: Spending = "obrien_fleming"
) -> np.ndarray:
    """Two-sided |z| boundaries at the given information fractions (share of the planned sample)."""
    f = tuple(float(x) for x in fractions)
    if not f or f[0] <= 0 or f[-1] > 1 or any(b <= a for a, b in zip(f, f[1:], strict=False)):
        raise ValueError("information fractions must increase and lie in (0, 1]")
    return np.array(_boundaries(f, alpha, spending))


def critical_value(fraction: float, planned_looks: int, alpha: float = 0.05) -> float:
    """O'Brien-Fleming critical |z| for an analysis at ``fraction`` of the planned sample.

    Earlier planned looks are assumed to have taken place. A single-look plan analysed early still pays
    the alpha-spending price: it was not meant to stop there.
    """
    fraction = min(fraction, 1.0)
    planned = np.arange(1, planned_looks + 1) / planned_looks
    path = [t for t in planned if t < fraction - 1e-9] + [fraction]
    return float(boundaries(path, alpha)[-1])


# --- mSPRT -----------------------------------------------------------------------------------------


def msprt_pvalue(diff: np.ndarray | float, se: np.ndarray | float, tau: float) -> np.ndarray:
    """p-value of one look for a N(0, tau^2) mixture. Use the running minimum over the looks."""
    v = np.asarray(se, dtype=float) ** 2
    d = np.asarray(diff, dtype=float)
    log_lr = 0.5 * np.log(v / (v + tau**2)) + tau**2 * d**2 / (2 * v * (v + tau**2))
    return np.minimum(1.0, np.exp(-np.maximum(log_lr, 0)))


def always_valid_ci(diff: float, se: float, tau: float, alpha: float = 0.05) -> tuple[float, float]:
    """Confidence sequence: covers the truth at all looks simultaneously with probability 1 - alpha."""
    v = se**2
    half = np.sqrt(v * (v + tau**2) / tau**2 * (2 * np.log(1 / alpha) + np.log((v + tau**2) / v)))
    return float(diff - half), float(diff + half)


# --- Peeking simulation ----------------------------------------------------------------------------


@dataclass(frozen=True)
class PeekingResult:
    looks: int
    n_sims: int
    alpha: float
    rejection_rate: dict[str, float]
    """Share of experiments declared significant: false positive rate if effect = 0, else power."""
    average_sample: dict[str, float]
    """Average share of the planned sample used when stopping at the first significant look."""
    naive_by_look: np.ndarray
    """Cumulative rejection rate of naive peeking after each look."""
    example_z: np.ndarray
    """z-score paths of a few experiments, for the charts."""


def simulate_peeking(
    looks: int = 14,
    users_per_look: int = 1000,
    baseline: float = 0.10,
    effect: float = 0.0,
    alpha: float = 0.05,
    n_sims: int = 5000,
    tau: float | None = None,
    seed: int = 0,
) -> PeekingResult:
    """Run many A/B tests on a binary metric, analysed after each look (``users_per_look`` per arm)."""
    if not (0 < baseline < 1 and 0 < baseline + effect < 1):
        raise ValueError("baseline and baseline + effect must be in (0, 1)")
    rng = np.random.default_rng(seed)
    n = users_per_look * np.arange(1, looks + 1)
    p_c = rng.binomial(users_per_look, baseline, (n_sims, looks)).cumsum(axis=1) / n
    p_t = rng.binomial(users_per_look, baseline + effect, (n_sims, looks)).cumsum(axis=1) / n
    pooled = (p_c + p_t) / 2
    se = np.maximum(np.sqrt(2 * pooled * (1 - pooled) / n), 1e-12)
    z = (p_t - p_c) / se
    fractions = n / n[-1]
    crit = stats.norm.ppf(1 - alpha / 2)
    fixed = np.zeros_like(z, dtype=bool)
    fixed[:, -1] = np.abs(z[:, -1]) > crit
    rejected = {
        "fixed": fixed,
        "naive": np.abs(z) > crit,
        "obrien_fleming": np.abs(z) > boundaries(fractions, alpha),
        "msprt": msprt_pvalue(p_t - p_c, se, tau or 0.1 * baseline) < alpha,
    }
    rate, sample = {}, {}
    for name, hits in rejected.items():
        any_hit = hits.any(axis=1)
        rate[name] = float(any_hit.mean())
        sample[name] = float(np.where(any_hit, fractions[hits.argmax(axis=1)], 1.0).mean())
    by_look = np.logical_or.accumulate(rejected["naive"], axis=1).mean(axis=0)
    return PeekingResult(looks, n_sims, alpha, rate, sample, by_look, z[:30])
