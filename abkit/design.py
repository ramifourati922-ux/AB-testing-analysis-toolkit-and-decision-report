"""Power, sample size, minimum detectable effect and duration for two-arm experiments.

Everything uses the normal approximation for a two-sided test, with arms of unequal size allowed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from scipy import stats
from scipy.optimize import brentq


@dataclass(frozen=True)
class SampleSize:
    control: int
    treatment: int
    alpha: float
    power: float
    effect: float

    @property
    def total(self) -> int:
        return self.control + self.treatment


def _check(alpha: float, power: float | None, treatment_share: float) -> None:
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    if power is not None and not alpha < power < 1:
        raise ValueError("power must be between alpha and 1")
    if not 0 < treatment_share < 1:
        raise ValueError("treatment_share must be in (0, 1)")


def _standard_errors(
    n_total: float, var_control: float, var_treatment: float, var_null: float, share: float
) -> tuple[float, float]:
    """Standard error of the difference under H0 and under H1."""
    n_t, n_c = n_total * share, n_total * (1 - share)
    return math.sqrt(var_null * (1 / n_c + 1 / n_t)), math.sqrt(var_control / n_c + var_treatment / n_t)


def _variances(baseline: float, effect: float, share: float) -> tuple[float, float, float]:
    p1, p2 = baseline, baseline + effect
    if not (0 < p1 < 1 and 0 < p2 < 1):
        raise ValueError("baseline and baseline + effect must be in (0, 1)")
    pooled = (1 - share) * p1 + share * p2
    return p1 * (1 - p1), p2 * (1 - p2), pooled * (1 - pooled)


def _power(effect: float, se0: float, se1: float, alpha: float) -> float:
    crit = stats.norm.ppf(1 - alpha / 2) * se0
    return float(stats.norm.sf((crit - effect) / se1) + stats.norm.cdf((-crit - effect) / se1))


def _sample_size(
    effect: float, v_c: float, v_t: float, v_0: float, alpha: float, power: float, share: float
) -> SampleSize:
    if effect == 0:
        raise ValueError("the effect must be different from zero")
    z_a, z_b = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    unit0, unit1 = _standard_errors(1.0, v_c, v_t, v_0, share)
    total = ((z_a * unit0 + z_b * unit1) / effect) ** 2
    return SampleSize(math.ceil(total * (1 - share)), math.ceil(total * share), alpha, power, effect)


def sample_size_proportions(
    baseline: float, effect: float, alpha: float = 0.05, power: float = 0.8, treatment_share: float = 0.5
) -> SampleSize:
    """Users needed to detect an absolute change ``effect`` in a rate (pooled two-proportion z-test)."""
    _check(alpha, power, treatment_share)
    return _sample_size(effect, *_variances(baseline, effect, treatment_share), alpha, power, treatment_share)


def sample_size_means(
    sd: float,
    effect: float,
    alpha: float = 0.05,
    power: float = 0.8,
    treatment_share: float = 0.5,
    cuped_correlation: float = 0.0,
) -> SampleSize:
    """Users needed to detect a difference in means. CUPED multiplies the variance by 1 - rho^2."""
    _check(alpha, power, treatment_share)
    if sd <= 0:
        raise ValueError("sd must be positive")
    var = sd**2 * (1 - cuped_correlation**2)
    return _sample_size(effect, var, var, var, alpha, power, treatment_share)


def power_proportions(
    baseline: float, effect: float, n_total: float, alpha: float = 0.05, treatment_share: float = 0.5
) -> float:
    _check(alpha, None, treatment_share)
    se0, se1 = _standard_errors(n_total, *_variances(baseline, effect, treatment_share), treatment_share)
    return _power(effect, se0, se1, alpha)


def power_means(
    sd: float, effect: float, n_total: float, alpha: float = 0.05, treatment_share: float = 0.5
) -> float:
    _check(alpha, None, treatment_share)
    se0, se1 = _standard_errors(n_total, sd**2, sd**2, sd**2, treatment_share)
    return _power(effect, se0, se1, alpha)


def mde_means(
    sd: float, n_total: float, alpha: float = 0.05, power: float = 0.8, treatment_share: float = 0.5
) -> float:
    """Smallest absolute difference in means detectable with the given sample."""
    _check(alpha, power, treatment_share)
    se, _ = _standard_errors(n_total, sd**2, sd**2, sd**2, treatment_share)
    return float((stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)) * se)


def mde_proportions(
    baseline: float, n_total: float, alpha: float = 0.05, power: float = 0.8, treatment_share: float = 0.5
) -> float:
    """Smallest absolute increase in a rate detectable with the given sample."""
    _check(alpha, power, treatment_share)
    top = 1 - baseline - 1e-9

    def gap(effect: float) -> float:
        return power_proportions(baseline, effect, n_total, alpha, treatment_share) - power

    if gap(top) < 0:
        raise ValueError("the sample is too small to detect any increase from this baseline")
    return float(brentq(gap, 1e-12, top))


def duration_days(n_total: int, daily_users: float, min_days: int = 7) -> int:
    """Days needed, rounded up to whole weeks so that every weekday is covered equally."""
    if daily_users <= 0:
        raise ValueError("daily_users must be positive")
    days = max(math.ceil(n_total / daily_users), min_days)
    return math.ceil(days / 7) * 7
