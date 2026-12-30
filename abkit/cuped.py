"""CUPED: variance reduction with a pre-period covariate (Deng, Xu, Kohavi, Walker, 2013)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from abkit.config import ExperimentConfig, Metric
from abkit.frequentist import Effect, split_groups, welch_ttest


@dataclass(frozen=True)
class CupedResult:
    effect: Effect
    theta: float
    correlation: float
    variance_reduction: float
    """Share of the variance of the estimated effect that was removed."""
    ci_width_ratio: float
    """Width of the adjusted interval divided by the width of the raw one."""
    covariate_p: float
    """Test of covariate balance. A tiny value suggests a broken assignment or a leaked covariate."""


def cuped(
    y_control: np.ndarray,
    y_treatment: np.ndarray,
    x_control: np.ndarray,
    x_treatment: np.ndarray,
    alpha: float = 0.05,
    name: str = "",
) -> CupedResult:
    """Welch's test on y - theta * (x - mean(x)).

    theta uses within-group covariances, so the treatment effect itself never influences it. Missing
    covariates (new users with no history) are set to the overall mean and get no adjustment.
    """
    y_c, y_t = np.asarray(y_control, dtype=float), np.asarray(y_treatment, dtype=float)
    x_c, x_t = np.asarray(x_control, dtype=float), np.asarray(x_treatment, dtype=float)
    pooled = np.concatenate([x_c, x_t])
    if np.isnan(pooled).all():
        raise ValueError("the covariate is empty")
    center = float(np.nanmean(pooled))
    x_c, x_t = np.where(np.isnan(x_c), center, x_c), np.where(np.isnan(x_t), center, x_t)

    def within(a: np.ndarray, b: np.ndarray) -> float:
        return float((a - a.mean()) @ (b - b.mean()))

    sxx = within(x_c, x_c) + within(x_t, x_t)
    sxy = within(x_c, y_c) + within(x_t, y_t)
    syy = within(y_c, y_c) + within(y_t, y_t)
    if sxx == 0:
        raise ValueError("the covariate is constant")
    theta = sxy / sxx
    raw = welch_ttest(y_c, y_t, alpha, name)
    effect = welch_ttest(
        y_c - theta * (x_c - center), y_t - theta * (x_t - center), alpha, name, "Welch t-test + CUPED"
    )
    return CupedResult(
        effect=effect,
        theta=theta,
        correlation=sxy / float(np.sqrt(sxx * syy)) if syy > 0 else 0.0,
        variance_reduction=1 - (effect.se / raw.se) ** 2 if raw.se > 0 else 0.0,
        ci_width_ratio=effect.se / raw.se if raw.se > 0 else 1.0,
        covariate_p=welch_ttest(x_c, x_t).p_value,
    )


def cuped_metric(
    frame: pd.DataFrame, config: ExperimentConfig, metric: Metric, alpha: float | None = None
) -> CupedResult | None:
    """CUPED for a configured metric; None without a covariate, or for ratio metrics (not supported)."""
    column = config.columns.covariate
    if column is None or metric.type == "ratio":
        return None
    c, t = split_groups(frame, config)
    return cuped(
        c[metric.column].to_numpy(dtype=float),
        t[metric.column].to_numpy(dtype=float),
        c[column].to_numpy(dtype=float),
        t[column].to_numpy(dtype=float),
        config.design.alpha if alpha is None else alpha,
        metric.name,
    )
