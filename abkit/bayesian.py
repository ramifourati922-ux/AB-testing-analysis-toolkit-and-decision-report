"""Bayesian analysis with conjugate models. No MCMC is needed.

* Binary: Beta-Binomial. P(B > A) and the expected loss are computed exactly (one-dimensional
  integral), the interval of the lift from Monte Carlo draws.
* Means, ratios, CUPED estimates: Normal prior on the lift, Normal likelihood (central limit theorem).
* Revenue: zero-inflated lognormal (Beta for buying, Normal-Inverse-Gamma for the log amount), with
  posterior predictive checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy import stats
from scipy.integrate import simpson

RopeDecision = Literal["better", "worse", "equivalent", "undecided"]
N_DRAWS = 200_000


@dataclass(frozen=True)
class BayesResult:
    metric: str
    model: str
    prior: str
    control: float
    treatment: float
    diff: float
    ci_low: float
    ci_high: float
    """95% equal-tailed credible interval of the lift (level = 1 - alpha)."""
    rel: float
    rel_low: float
    rel_high: float
    prob_better: float
    """P(treatment is better), taking the good direction of the metric into account."""
    loss_treatment: float
    """Expected loss of choosing the treatment: average harm if it is in fact worse, else zero."""
    loss_control: float
    rope: float
    prob_rope: float
    rope_decision: RopeDecision
    draws: np.ndarray
    """Posterior draws of the absolute lift."""


@dataclass(frozen=True)
class BetaPrior:
    a: float = 1.0
    b: float = 1.0
    label: str = "weak"

    @classmethod
    def from_mean(cls, mean: float, strength: float, label: str = "custom") -> BetaPrior:
        return cls(mean * strength, (1 - mean) * strength, label)

    def __str__(self) -> str:
        return f"Beta({self.a:g}, {self.b:g})"


@dataclass(frozen=True)
class NormalPrior:
    mean: float
    sd: float
    label: str = "weak"

    def __str__(self) -> str:
        return f"Normal({self.mean:g}, {self.sd:.3g})"


def rope_decision(low: float, high: float, rope: float, sign: int = 1) -> RopeDecision:
    """Compare the credible interval of the lift with the zone [-rope, rope]."""
    if -rope <= low and high <= rope:
        return "equivalent"
    if low > rope:
        return "better" if sign > 0 else "worse"
    if high < -rope:
        return "worse" if sign > 0 else "better"
    return "undecided"


def prob_beta_greater(a1: float, b1: float, a2: float, b2: float) -> float:
    """P(X > Y) for independent X ~ Beta(a1, b1) and Y ~ Beta(a2, b2)."""
    x = np.linspace(stats.beta.ppf(1e-13, a1, b1), stats.beta.isf(1e-13, a1, b1), 8001)
    # Integrating CDFs by parts avoids infinite densities at 0 or 1.
    survival = stats.beta.sf(x, a1, b1)
    cdf_y = stats.beta.cdf(x, a2, b2)
    mid = (cdf_y[1:] + cdf_y[:-1]) / 2
    value = float((mid * -np.diff(survival)).sum())
    return min(max(value, 0.0), 1.0)


def beta_expected_loss(a_ref: float, b_ref: float, a_new: float, b_new: float) -> float:
    """E[max(ref - new, 0)]: expected loss of choosing ``new``."""
    lo = min(stats.beta.ppf(1e-13, a_ref, b_ref), stats.beta.ppf(1e-13, a_new, b_new))
    hi = max(stats.beta.isf(1e-13, a_ref, b_ref), stats.beta.isf(1e-13, a_new, b_new))
    x = np.linspace(lo, hi, 8001)
    # E[(R - N)+] is the integral of P(N < x < R).
    return float(simpson(stats.beta.cdf(x, a_new, b_new) * stats.beta.sf(x, a_ref, b_ref), x=x))


def _summary(
    metric: str,
    model: str,
    prior: str,
    control: np.ndarray,
    treatment: np.ndarray,
    rope: float,
    alpha: float,
    sign: int,
    prob_better: float | None = None,
    losses: tuple[float, float] | None = None,
) -> BayesResult:
    """Summaries from joint draws; exact values replace Monte Carlo ones when they are provided."""
    lift = treatment - control
    q = [alpha / 2, 1 - alpha / 2]
    low, high = np.quantile(lift, q)
    with np.errstate(divide="ignore", invalid="ignore"):
        rel = treatment / control - 1
    rel_low, rel_high = np.quantile(rel, q) if (control > 0).all() else (np.nan, np.nan)
    gain = sign * lift
    if losses is None:
        losses = float(np.maximum(-gain, 0).mean()), float(np.maximum(gain, 0).mean())
    return BayesResult(
        metric=metric,
        model=model,
        prior=prior,
        control=float(np.mean(control)),
        treatment=float(np.mean(treatment)),
        diff=float(np.mean(lift)),
        ci_low=float(low),
        ci_high=float(high),
        rel=float(np.median(rel)),
        rel_low=float(rel_low),
        rel_high=float(rel_high),
        prob_better=float((gain > 0).mean()) if prob_better is None else prob_better,
        loss_treatment=losses[0],
        loss_control=losses[1],
        rope=rope,
        prob_rope=float((np.abs(lift) <= rope).mean()),
        rope_decision=rope_decision(float(low), float(high), rope, sign),
        draws=lift[:20_000],
    )


def beta_binomial(
    x_control: int,
    n_control: int,
    x_treatment: int,
    n_treatment: int,
    rope: float,
    prior: BetaPrior | None = None,
    alpha: float = 0.05,
    sign: int = 1,
    metric: str = "",
    seed: int = 0,
    n_draws: int = N_DRAWS,
) -> BayesResult:
    """Both variants get the same prior, so the prior itself never favours one of them."""
    prior = prior or BetaPrior()
    a_c, b_c = prior.a + x_control, prior.b + n_control - x_control
    a_t, b_t = prior.a + x_treatment, prior.b + n_treatment - x_treatment
    rng = np.random.default_rng(seed)
    higher = prob_beta_greater(a_t, b_t, a_c, b_c)
    if_lower = beta_expected_loss(a_c, b_c, a_t, b_t)
    if_higher = beta_expected_loss(a_t, b_t, a_c, b_c)
    return _summary(
        metric,
        "Beta-Binomial",
        f"{prior.label}: {prior}",
        rng.beta(a_c, b_c, n_draws),
        rng.beta(a_t, b_t, n_draws),
        rope,
        alpha,
        sign,
        higher if sign > 0 else 1 - higher,
        (if_lower, if_higher) if sign > 0 else (if_higher, if_lower),
    )


def normal_lift(
    control: float,
    diff: float,
    se: float,
    rope: float,
    prior: NormalPrior,
    alpha: float = 0.05,
    sign: int = 1,
    metric: str = "",
    seed: int = 0,
) -> BayesResult:
    """Normal-Normal model on the lift, in closed form.

    The control mean is treated as known when the lift is expressed as a percentage.
    """
    if se <= 0:
        raise ValueError("the standard error must be positive")
    precision = 1 / se**2 + 1 / prior.sd**2
    mean = (diff / se**2 + prior.mean / prior.sd**2) / precision
    sd = float(np.sqrt(1 / precision))
    crit = stats.norm.ppf(1 - alpha / 2)
    low, high = mean - crit * sd, mean + crit * sd
    gain = sign * mean
    z = gain / sd
    loss = float(sd * stats.norm.pdf(z) - gain * stats.norm.sf(z))
    draws = np.random.default_rng(seed).normal(mean, sd, 20_000)
    scale = control if control > 0 else float("nan")
    return BayesResult(
        metric=metric,
        model="Normal-Normal",
        prior=f"{prior.label}: {prior}",
        control=control,
        treatment=control + mean,
        diff=mean,
        ci_low=low,
        ci_high=high,
        rel=mean / scale,
        rel_low=low / scale,
        rel_high=high / scale,
        prob_better=float(stats.norm.cdf(z)),
        loss_treatment=loss,
        loss_control=loss + gain,
        rope=rope,
        prob_rope=float(stats.norm.cdf((rope - mean) / sd) - stats.norm.cdf((-rope - mean) / sd)),
        rope_decision=rope_decision(low, high, rope, sign),
        draws=draws,
    )


# --- Zero-inflated lognormal revenue ---------------------------------------------------------------


@dataclass(frozen=True)
class RevenuePosterior:
    """Posterior draws of the three parameters for one variant."""

    conversion: np.ndarray
    mu: np.ndarray
    sigma2: np.ndarray

    @property
    def mean(self) -> np.ndarray:
        return self.conversion * np.exp(self.mu + self.sigma2 / 2)


def revenue_posterior(values: np.ndarray, n_draws: int, rng: np.random.Generator) -> RevenuePosterior:
    """Beta(1, 1) prior for buying; weak Normal-Inverse-Gamma(0, 0.001, 0.001, 0.001) for log amounts."""
    values = np.asarray(values, dtype=float)
    logs = np.log(values[values > 0])
    n, k = len(values), len(logs)
    if k < 10:
        raise ValueError("fewer than 10 positive values in a group: the revenue model is not reliable")
    m0 = 0.0
    k0 = a0 = b0 = 0.001
    kn = k0 + k
    mn = (k0 * m0 + logs.sum()) / kn
    an = a0 + k / 2
    bn = b0 + ((logs - logs.mean()) ** 2).sum() / 2 + k0 * k * (logs.mean() - m0) ** 2 / (2 * kn)
    sigma2 = bn / rng.gamma(an, 1.0, n_draws)
    return RevenuePosterior(rng.beta(1 + k, 1 + n - k, n_draws), rng.normal(mn, np.sqrt(sigma2 / kn)), sigma2)


def zero_inflated_lognormal(
    control: np.ndarray,
    treatment: np.ndarray,
    rope: float,
    alpha: float = 0.05,
    sign: int = 1,
    metric: str = "",
    seed: int = 0,
    n_draws: int = N_DRAWS,
) -> BayesResult:
    rng = np.random.default_rng(seed)
    c = revenue_posterior(control, n_draws, rng).mean
    t = revenue_posterior(treatment, n_draws, rng).mean
    return _summary(metric, "zero-inflated lognormal", "weak", c, t, rope, alpha, sign)


@dataclass(frozen=True)
class PredictiveCheck:
    statistic: str
    observed: float
    low: float
    high: float
    p_value: float
    """Posterior predictive p-value: share of replicated samples above the observed value."""

    @property
    def ok(self) -> bool:
        return self.low <= self.observed <= self.high


def posterior_predictive(values: np.ndarray, n_rep: int = 300, seed: int = 0) -> list[PredictiveCheck]:
    """Simulate new samples from the fitted revenue model and compare them with the observed one."""
    values = np.asarray(values, dtype=float)
    n = len(values)
    rng = np.random.default_rng(seed)
    post = revenue_posterior(values, n_rep, rng)

    def describe(sample: np.ndarray) -> list[float]:
        positive = sample[sample > 0]
        if not len(positive):
            return [1.0, 0.0, 0.0, 0.0]
        return [
            1 - len(positive) / n,
            float(sample.mean()),
            float(np.median(positive)),
            float(np.quantile(positive, 0.99)),
        ]

    replicated = np.empty((n_rep, 4))
    for i in range(n_rep):
        buyers = rng.binomial(n, post.conversion[i])
        sample = np.zeros(n)
        sample[:buyers] = rng.lognormal(post.mu[i], np.sqrt(post.sigma2[i]), buyers)
        replicated[i] = describe(sample)
    names = ["share_zero", "mean", "median_positive", "p99_positive"]
    observed = describe(values)
    low, high = np.quantile(replicated, [0.005, 0.995], axis=0)
    return [
        PredictiveCheck(
            name, observed[j], float(low[j]), float(high[j]), float((replicated[:, j] >= observed[j]).mean())
        )
        for j, name in enumerate(names)
    ]


# --- Prior sensitivity -----------------------------------------------------------------------------


def beta_priors(baseline: float) -> list[BetaPrior]:
    """Weak: uniform. Moderate / informative: worth 1,000 / 20,000 past users per variant."""
    return [
        BetaPrior(1, 1, "weak"),
        BetaPrior.from_mean(baseline, 1_000, "moderate"),
        BetaPrior.from_mean(baseline, 20_000, "informative"),
    ]


def normal_priors(mde: float) -> list[NormalPrior]:
    """All centred on "no effect". Informative: effects larger than half of the MDE are rare (2 sd)."""
    return [
        NormalPrior(0, 10 * mde, "weak"),
        NormalPrior(0, mde, "moderate"),
        NormalPrior(0, mde / 4, "informative"),
    ]
