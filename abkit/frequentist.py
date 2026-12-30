"""Frequentist tests: proportions, means, ratio metrics, ranks, bootstrap, multiple testing."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import ndtr, ndtri

from abkit.config import ExperimentConfig, Metric


@dataclass(frozen=True)
class Effect:
    """Treatment minus control, with confidence intervals. ``rel`` is the relative lift (0.05 = +5%)."""

    metric: str
    method: str
    n_control: int
    n_treatment: int
    control: float
    treatment: float
    diff: float
    se: float
    ci_low: float
    ci_high: float
    rel: float
    rel_low: float
    rel_high: float
    p_value: float
    alpha: float

    @property
    def significant(self) -> bool:
        return self.p_value < self.alpha

    @property
    def z(self) -> float:
        return self.diff / self.se if self.se > 0 else 0.0


def _relative_ci(m_c: float, m_t: float, v_c: float, v_t: float, crit: float) -> tuple[float, float, float]:
    """Relative lift with a delta-method interval on the log ratio. ``v_*`` are variances of the means."""
    if m_c <= 0 or m_t <= 0:
        return (m_t / m_c - 1 if m_c != 0 else float("nan")), float("nan"), float("nan")
    log_ratio = np.log(m_t / m_c)
    se = np.sqrt(v_c / m_c**2 + v_t / m_t**2)
    if se > 1:  # a mean is too close to zero: a relative effect has no useful interval
        return float(np.expm1(log_ratio)), float("nan"), float("nan")
    return (
        float(np.expm1(log_ratio)),
        float(np.expm1(log_ratio - crit * se)),
        float(np.expm1(log_ratio + crit * se)),
    )


def two_proportion_ztest(
    x_control: int, n_control: int, x_treatment: int, n_treatment: int, alpha: float = 0.05, name: str = ""
) -> Effect:
    """Pooled z-test; the interval uses the unpooled standard error (Wald)."""
    p_c, p_t = x_control / n_control, x_treatment / n_treatment
    pooled = (x_control + x_treatment) / (n_control + n_treatment)
    se0 = np.sqrt(pooled * (1 - pooled) * (1 / n_control + 1 / n_treatment))
    v_c, v_t = p_c * (1 - p_c) / n_control, p_t * (1 - p_t) / n_treatment
    se = float(np.sqrt(v_c + v_t))
    diff = p_t - p_c
    p = float(2 * stats.norm.sf(abs(diff) / se0)) if se0 > 0 else 1.0
    crit = float(stats.norm.ppf(1 - alpha / 2))
    rel = _relative_ci(p_c, p_t, v_c, v_t, crit)
    return Effect(
        name, "two-proportion z-test", n_control, n_treatment, p_c, p_t, diff, se,
        diff - crit * se, diff + crit * se, *rel, p, alpha,
    )  # fmt: skip


def welch_ttest(
    control: np.ndarray,
    treatment: np.ndarray,
    alpha: float = 0.05,
    name: str = "",
    method: str = "Welch t-test",
) -> Effect:
    control, treatment = np.asarray(control, dtype=float), np.asarray(treatment, dtype=float)
    n_c, n_t = len(control), len(treatment)
    m_c, m_t = float(control.mean()), float(treatment.mean())
    v_c, v_t = control.var(ddof=1) / n_c, treatment.var(ddof=1) / n_t
    se = float(np.sqrt(v_c + v_t))
    diff = m_t - m_c
    if se == 0:
        return Effect(name, method, n_c, n_t, m_c, m_t, diff, 0.0, diff, diff,
                      *_relative_ci(m_c, m_t, 0, 0, 0), 1.0 if diff == 0 else 0.0, alpha)  # fmt: skip
    df = (v_c + v_t) ** 2 / (v_c**2 / (n_c - 1) + v_t**2 / (n_t - 1))
    crit = float(stats.t.ppf(1 - alpha / 2, df))
    p = float(2 * stats.t.sf(abs(diff) / se, df))
    rel = _relative_ci(m_c, m_t, v_c, v_t, crit)
    return Effect(
        name, method, n_c, n_t, m_c, m_t, diff, se, diff - crit * se, diff + crit * se, *rel, p, alpha
    )


def ratio_moments(numerator: np.ndarray, denominator: np.ndarray) -> tuple[float, float]:
    """Ratio of means and its delta-method variance, with the user as the unit of randomisation."""
    x, y = np.asarray(numerator, dtype=float), np.asarray(denominator, dtype=float)
    if y.mean() == 0:
        raise ValueError("the denominator of the ratio metric is zero")
    r = x.mean() / y.mean()
    # Var(x - r*y) / (n * mean(y)^2) is the delta method written in linearised form.
    return float(r), float((x - r * y).var(ddof=1) / (len(x) * y.mean() ** 2))


def ratio_test(
    num_control: np.ndarray,
    den_control: np.ndarray,
    num_treatment: np.ndarray,
    den_treatment: np.ndarray,
    alpha: float = 0.05,
    name: str = "",
) -> Effect:
    """Test for a ratio of sums, such as revenue per session, when users have several sessions."""
    r_c, v_c = ratio_moments(num_control, den_control)
    r_t, v_t = ratio_moments(num_treatment, den_treatment)
    diff, se = r_t - r_c, float(np.sqrt(v_c + v_t))
    crit = float(stats.norm.ppf(1 - alpha / 2))
    p = float(2 * stats.norm.sf(abs(diff) / se)) if se > 0 else 1.0
    return Effect(
        name, "delta method", len(num_control), len(num_treatment), r_c, r_t, diff, se,
        diff - crit * se, diff + crit * se, *_relative_ci(r_c, r_t, v_c, v_t, crit), p, alpha,
    )  # fmt: skip


@dataclass(frozen=True)
class RankTest:
    p_value: float
    prob_superiority: float
    """P(treatment > control) + 0.5 P(tie) for two random users. 0.5 means no difference."""


def mann_whitney(control: np.ndarray, treatment: np.ndarray) -> RankTest:
    """Tests a shift of the whole distribution. It does not test the mean, so it cannot price a change."""
    result = stats.mannwhitneyu(treatment, control, alternative="two-sided", method="asymptotic")
    return RankTest(float(result.pvalue), float(result.statistic / (len(control) * len(treatment))))


# --- Bootstrap -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BootstrapCI:
    statistic: str
    estimate: float
    ci_low: float
    ci_high: float
    method: str
    n_boot: int


Statistic = Literal["mean", "median"]


def _resample(values: np.ndarray, statistic: Statistic, n_boot: int, rng: np.random.Generator) -> np.ndarray:
    """Bootstrap distribution of a mean or a median, with exact shortcuts for metrics with many ties."""
    n = len(values)
    unique, counts = np.unique(values, return_counts=True)
    if counts[0] >= 0.3 * n and len(unique) > 500:
        return _resample_atom(values, float(unique[0]), statistic, n_boot, rng)
    out = np.empty(n_boot)
    if len(unique) <= n / 4:
        # Resampling n values is the same as drawing multinomial counts over the distinct values.
        for start in range(0, n_boot, 500):
            size = min(500, n_boot - start)
            draws = rng.multinomial(n, counts / n, size=size)
            if statistic == "mean":
                out[start : start + size] = draws @ unique / n
            else:
                cumulative = draws.cumsum(axis=1)
                low = unique[(cumulative > (n - 1) // 2).argmax(axis=1)]
                high = unique[(cumulative > n // 2).argmax(axis=1)]
                out[start : start + size] = (low + high) / 2
        return out
    chunk = max(1, min(n_boot, 5_000_000 // n))
    function: Callable[..., np.ndarray] = np.mean if statistic == "mean" else np.median
    for start in range(0, n_boot, chunk):
        size = min(chunk, n_boot - start)
        out[start : start + size] = function(values[rng.integers(0, n, (size, n))], axis=1)
    return out


def _resample_atom(
    values: np.ndarray, atom: float, statistic: Statistic, n_boot: int, rng: np.random.Generator
) -> np.ndarray:
    """Metrics with a big mass at their minimum (zero revenue): only the other values are resampled."""
    n = len(values)
    rest = values[values > atom]
    out = np.empty(n_boot)
    for i, k in enumerate(rng.binomial(n, len(rest) / n, n_boot)):
        sample = rest[rng.integers(0, len(rest), k)]
        n_atom = n - k
        if statistic == "mean":
            out[i] = (sample.sum() + n_atom * atom) / n
        elif n // 2 < n_atom:
            out[i] = atom
        else:
            ranks = [max((n - 1) // 2 - n_atom, 0), n // 2 - n_atom]
            part = np.partition(sample, ranks)
            low = atom if (n - 1) // 2 < n_atom else part[ranks[0]]
            out[i] = (low + part[ranks[1]]) / 2
    return out


def _jackknife(values: np.ndarray, statistic: Statistic) -> np.ndarray:
    """Leave-one-out estimates in closed form."""
    n = len(values)
    if statistic == "mean":
        return (values.sum() - values) / (n - 1)
    ordered = np.sort(values)
    index = np.arange(n)
    m = n - 1
    lo, hi = (m - 1) // 2, m // 2
    return (ordered[lo + (index <= lo)] + ordered[hi + (index <= hi)]) / 2


def bootstrap_cis(
    control: np.ndarray,
    treatment: np.ndarray,
    statistic: Statistic = "mean",
    alpha: float = 0.05,
    n_boot: int = 4000,
    seed: int = 0,
) -> tuple[BootstrapCI, BootstrapCI]:
    """Percentile and BCa intervals for the difference in means or medians, from the same resamples."""
    c, t = np.asarray(control, dtype=float), np.asarray(treatment, dtype=float)
    rng = np.random.default_rng(seed)
    function = np.mean if statistic == "mean" else np.median
    estimate = float(function(t) - function(c))
    boot = _resample(t, statistic, n_boot, rng) - _resample(c, statistic, n_boot, rng)
    levels = np.array([alpha / 2, 1 - alpha / 2])
    # Ties count for one half, so that discrete statistics are not pushed to one side.
    below = ((boot < estimate).sum() + 0.5 * (boot == estimate).sum()) / n_boot
    z0 = ndtri(np.clip(below, 1 / (n_boot + 1), n_boot / (n_boot + 1)))
    num, den = 0.0, 0.0
    for values, sign in ((t, 1.0), (c, -1.0)):
        jack = _jackknife(values, statistic)
        influence = sign * (jack.mean() - jack) * (len(values) - 1)
        num += (influence**3).sum() / len(values) ** 3
        den += (influence**2).sum() / len(values) ** 2
    accel = num / (6 * den**1.5) if den > 0 else 0.0
    z = ndtri(levels)
    adjusted = ndtr(z0 + (z0 + z) / (1 - accel * (z0 + z)))
    p_low, p_high = np.quantile(boot, levels)
    b_low, b_high = np.quantile(boot, adjusted)
    return (
        BootstrapCI(statistic, estimate, float(p_low), float(p_high), "percentile", n_boot),
        BootstrapCI(statistic, estimate, float(b_low), float(b_high), "bca", n_boot),
    )


# --- Multiple testing ------------------------------------------------------------------------------


def holm(pvalues: Sequence[float] | np.ndarray) -> np.ndarray:
    """Holm adjusted p-values: controls the chance of any false positive in the family."""
    p = np.asarray(pvalues, dtype=float)
    order = np.argsort(p)
    adjusted = np.maximum.accumulate(p[order] * (len(p) - np.arange(len(p))))
    out = np.empty_like(p)
    out[order] = np.minimum(adjusted, 1)
    return out


def benjamini_hochberg(pvalues: Sequence[float] | np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values: controls the expected share of false discoveries."""
    p = np.asarray(pvalues, dtype=float)
    order = np.argsort(p)[::-1]
    ranks = np.arange(len(p), 0, -1)
    out = np.empty_like(p)
    out[order] = np.minimum(np.minimum.accumulate(p[order] * len(p) / ranks), 1)
    return out


# --- Dispatcher ------------------------------------------------------------------------------------


def split_groups(frame: pd.DataFrame, config: ExperimentConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    group = frame[config.columns.group]
    return frame[group == config.control], frame[group == config.treatment]


def analyse_metric(
    frame: pd.DataFrame, config: ExperimentConfig, metric: Metric, alpha: float | None = None
) -> Effect:
    """The right test for the metric type."""
    level = config.design.alpha if alpha is None else alpha
    c, t = split_groups(frame, config)
    y_c, y_t = c[metric.column].to_numpy(dtype=float), t[metric.column].to_numpy(dtype=float)
    if metric.type == "binary":
        return two_proportion_ztest(int(y_c.sum()), len(y_c), int(y_t.sum()), len(y_t), level, metric.name)
    if metric.type == "ratio":
        d_c, d_t = c[metric.denominator].to_numpy(dtype=float), t[metric.denominator].to_numpy(dtype=float)
        return ratio_test(y_c, d_c, y_t, d_t, level, metric.name)
    return welch_ttest(y_c, y_t, level, metric.name)
