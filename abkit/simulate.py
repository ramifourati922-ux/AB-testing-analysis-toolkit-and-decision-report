"""Experiment simulator with a known true effect. Every method in abkit is validated against it.

Metrics and the pre-period covariate are linked with a Gaussian copula: each user has a latent
"activity" score that drives both the covariate and the outcome.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from scipy import stats

SimMetric = Literal["binary", "continuous", "revenue"]


@dataclass(frozen=True)
class RevenueModel:
    """Zero-inflated lognormal revenue: P(buy) = conversion, amount ~ LogNormal(mu, sigma)."""

    conversion: float = 0.10
    mu: float = 3.0
    sigma: float = 1.0

    @property
    def mean(self) -> float:
        return float(self.conversion * np.exp(self.mu + self.sigma**2 / 2))

    @property
    def sd(self) -> float:
        second = self.conversion * np.exp(2 * self.mu + 2 * self.sigma**2)
        return float(np.sqrt(second - self.mean**2))


@dataclass(frozen=True)
class SimulatedExperiment:
    data: pd.DataFrame
    true_effect: float
    """True absolute difference in means, treatment minus control."""


def correlated_normals(n: int, rho: float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    x = rng.standard_normal(n)
    return x, rho * x + np.sqrt(1 - rho**2) * rng.standard_normal(n)


def assign(n: int, treatment_share: float, rng: np.random.Generator) -> np.ndarray:
    """Independent coin flips, as a real assignment service does. True = treatment."""
    return rng.random(n) < treatment_share


def simulate(
    n: int,
    metric: SimMetric = "binary",
    effect: float = 0.0,
    *,
    baseline: float = 0.10,
    sd: float = 1.0,
    revenue: RevenueModel | None = None,
    treatment_share: float = 0.5,
    covariate_corr: float = 0.0,
    days: int = 14,
    seed: int | np.random.Generator = 0,
) -> SimulatedExperiment:
    """Simulate one experiment with one row per user.

    ``effect`` is absolute for binary and continuous metrics (added to ``baseline``) and relative for
    revenue (0.05 = +5% on every order amount, hence +5% on the mean). ``covariate_corr`` is the latent
    correlation between the pre-period covariate and the outcome; it equals the observed correlation for
    continuous metrics and is larger than it for binary and revenue metrics.
    """
    if not -1 < covariate_corr < 1:
        raise ValueError("covariate_corr must be in (-1, 1)")
    rng = np.random.default_rng(seed)
    treated = assign(n, treatment_share, rng)
    x, z = correlated_normals(n, covariate_corr, rng)

    if metric == "binary":
        rate = np.where(treated, baseline + effect, baseline)
        if rate.min() < 0 or rate.max() > 1:
            raise ValueError("baseline + effect must stay in [0, 1]")
        y = (stats.norm.cdf(z) > 1 - rate).astype(int)
        covariate, true_effect = x, effect
    elif metric == "continuous":
        y = baseline + sd * z + effect * treated
        covariate, true_effect = baseline + sd * x, effect
    elif metric == "revenue":
        model = revenue or RevenueModel()
        y = _revenue(z, model, rng) * np.where(treated, 1 + effect, 1.0)
        covariate, true_effect = _revenue(x, model, rng), model.mean * effect
    else:
        raise ValueError(f"unknown metric type: {metric}")

    data = pd.DataFrame(
        {
            "user_id": np.arange(n),
            "group": np.where(treated, "treatment", "control"),
            "date": pd.Timestamp("2026-01-05") + pd.to_timedelta(rng.integers(0, days, n), unit="D"),
            "metric": y,
            "covariate": covariate,
        }
    )
    return SimulatedExperiment(data, float(true_effect))


def _revenue(latent: np.ndarray, model: RevenueModel, rng: np.random.Generator) -> np.ndarray:
    """The latent score decides who buys; order amounts are independent of it."""
    buys = stats.norm.cdf(latent) > 1 - model.conversion
    return np.where(buys, rng.lognormal(model.mu, model.sigma, latent.size), 0.0)


CHECKOUT_TRUTH = {"conversion_lift": 0.010, "aov_lift": 0.0, "refund_lift": 0.0}


def simulate_checkout(n: int = 80_000, seed: int = 2026) -> pd.DataFrame:
    """Synthetic 'one-page checkout' experiment with every feature the toolkit handles.

    Truth: +1.0 pp conversion for everybody (no segment heterogeneity), no change in order value,
    refunds per order or latency. Pre-period spend is correlated with conversion and revenue.
    """
    rng = np.random.default_rng(seed)
    treated = assign(n, 0.5, rng)
    device = rng.choice(["mobile", "desktop", "tablet"], n, p=[0.60, 0.33, 0.07])
    country = rng.choice(["FR", "DE", "ES", "IT"], n, p=[0.45, 0.25, 0.18, 0.12])
    returning = rng.random(n) < 0.45
    activity, z = correlated_normals(n, 0.75, rng)
    base = 0.10 + 0.03 * (device == "desktop") + 0.02 * returning
    converted = stats.norm.cdf(z) > 1 - (base + CHECKOUT_TRUTH["conversion_lift"] * treated)
    amount = np.exp(3.6 + 0.35 * activity + rng.normal(0, 0.6, n))
    revenue = np.where(converted, amount, 0.0)
    refunded = converted & (rng.random(n) < 0.08)
    return pd.DataFrame(
        {
            "user_id": np.arange(1, n + 1),
            "variant": np.where(treated, "one_page", "current"),
            "date": (pd.Timestamp("2026-03-02") + pd.to_timedelta(rng.integers(0, 28, n), unit="D")),
            "converted": converted.astype(int),
            "revenue": revenue.round(2),
            "sessions": 1 + rng.poisson(0.8, n),
            "refunded": refunded.astype(int),
            "latency_ms": rng.lognormal(6.0, 0.35, n).round(0),
            "pre_spend": np.exp(2.0 + 0.9 * activity + rng.normal(0, 0.3, n)).round(2),
            "device": device,
            "country": country,
            "customer": np.where(returning, "returning", "new"),
        }
    )
