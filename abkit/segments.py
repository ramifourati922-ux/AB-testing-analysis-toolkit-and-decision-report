"""Segment effects: corrected p-values, hierarchical shrinkage and a Simpson's paradox detector.

Everything here is exploratory. A segment finding must be confirmed with a new test.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from abkit.config import ExperimentConfig
from abkit.frequentist import Effect, analyse_metric, benjamini_hochberg, holm

MIN_USERS = 100


@dataclass(frozen=True)
class Shrinkage:
    mean: np.ndarray
    low: np.ndarray
    high: np.ndarray
    tau: float
    """Posterior mean of the between-segment standard deviation of the effect."""


def shrink(
    diff: np.ndarray,
    se: np.ndarray,
    tau_scale: float,
    alpha: float = 0.05,
    n_draws: int = 40_000,
    seed: int = 0,
) -> Shrinkage:
    """Hierarchical Normal model: effect_j ~ N(mu, tau^2), flat prior on mu, half-Normal prior on tau.

    tau is integrated on a grid, and everything else is conjugate given tau, so sampling is exact.
    """
    y, v = np.asarray(diff, dtype=float), np.asarray(se, dtype=float) ** 2
    if len(y) < 2:
        raise ValueError("at least two segments are needed")
    tau = np.linspace(0, 4 * tau_scale, 400)
    total = v[None, :] + tau[:, None] ** 2
    precision = (1 / total).sum(axis=1)
    mu_hat = (y / total).sum(axis=1) / precision
    log_post = (
        stats.norm.logpdf(tau, 0, tau_scale)
        - 0.5 * np.log(precision)
        - 0.5 * np.log(total).sum(axis=1)
        - 0.5 * ((y - mu_hat[:, None]) ** 2 / total).sum(axis=1)
    )
    weight = np.exp(log_post - log_post.max())
    weight /= weight.sum()
    rng = np.random.default_rng(seed)
    index = rng.choice(len(tau), n_draws, p=weight)
    t2 = tau[index, None] ** 2
    mu = rng.normal(mu_hat[index], np.sqrt(1 / precision[index]))[:, None]
    pull = t2 / (t2 + v)  # 0 = fully pooled, 1 = no shrinkage
    draws = mu + pull * (y - mu) + np.sqrt(pull * v) * rng.standard_normal((n_draws, len(y)))
    low, high = np.quantile(draws, [alpha / 2, 1 - alpha / 2], axis=0)
    return Shrinkage(draws.mean(axis=0), low, high, float(weight @ tau))


@dataclass(frozen=True)
class SegmentAnalysis:
    column: str
    table: pd.DataFrame
    """One row per segment: raw effect, corrected p-values, shrunken effect."""
    pooled: Effect
    stratified: float
    """Effect averaged over segments with overall segment weights: free of mix differences."""
    heterogeneity_p: float
    """Cochran's Q test: is there any sign that the effect differs between segments?"""
    simpson: bool
    """The pooled effect and the within-segment effect point in opposite directions."""
    opposite: list[str]
    """Segments with an effect opposite to the pooled one, significant after Holm correction."""
    skipped: list[str]


def analyse_segment(frame: pd.DataFrame, config: ExperimentConfig, column: str) -> SegmentAnalysis:
    pooled = analyse_metric(frame, config, config.primary)
    rows, skipped = [], []
    for value, part in frame.groupby(column, observed=True):
        sizes = part[config.columns.group].value_counts()
        effect = (
            analyse_metric(part, config, config.primary)
            if len(sizes) == 2 and sizes.min() >= MIN_USERS
            else None
        )
        if effect is None or effect.se == 0:
            skipped.append(str(value))
            continue
        rows.append(
            {
                "segment": str(value),
                "n": len(part),
                "control": effect.control,
                "treatment": effect.treatment,
                "diff": effect.diff,
                "se": effect.se,
                "ci_low": effect.ci_low,
                "ci_high": effect.ci_high,
                "p_value": effect.p_value,
            }
        )
    if not rows:
        raise ValueError(f"no segment of '{column}' has at least {MIN_USERS} users per group")
    table = pd.DataFrame(rows)
    table["p_holm"] = holm(table["p_value"].to_numpy())
    table["p_bh"] = benjamini_hochberg(table["p_value"].to_numpy())
    d, se = table["diff"].to_numpy(), table["se"].to_numpy()
    if len(table) > 1:
        fit = shrink(d, se, config.design.mde_abs, config.design.alpha)
        table["shrunk"], table["shrunk_low"], table["shrunk_high"] = fit.mean, fit.low, fit.high
        w = 1 / se**2
        q = float((w * (d - (w * d).sum() / w.sum()) ** 2).sum())
        heterogeneity = float(stats.chi2.sf(q, len(table) - 1))
    else:
        table["shrunk"], table["shrunk_low"], table["shrunk_high"] = d, table["ci_low"], table["ci_high"]
        heterogeneity = 1.0
    weights = table["n"].to_numpy() / table["n"].sum()
    stratified = float(weights @ d)
    stratified_se = float(np.sqrt((weights**2) @ se**2))
    alpha = config.design.alpha
    # A reversal only counts when both estimates are clearly away from zero, otherwise it is noise.
    crit = stats.norm.ppf(1 - alpha / 2)
    simpson = (
        pooled.diff * stratified < 0
        and pooled.significant
        and stratified_se > 0
        and abs(stratified) / stratified_se > crit
    )
    against = (table["diff"] * pooled.diff < 0) & (table["p_holm"] < alpha)
    return SegmentAnalysis(
        column, table, pooled, stratified, heterogeneity, bool(simpson),
        table.loc[against, "segment"].tolist(), skipped,
    )  # fmt: skip


def analyse_segments(frame: pd.DataFrame, config: ExperimentConfig) -> list[SegmentAnalysis]:
    """All configured segments, with p-values corrected across every segment of every column."""
    results = [analyse_segment(frame, config, column) for column in config.columns.segments]
    if len(results) > 1:
        p = np.concatenate([r.table["p_value"].to_numpy() for r in results])
        p_holm, p_bh = holm(p), benjamini_hochberg(p)
        start = 0
        for i, r in enumerate(results):
            stop = start + len(r.table)
            r.table["p_holm"], r.table["p_bh"] = p_holm[start:stop], p_bh[start:stop]
            start = stop
            against = (r.table["diff"] * r.pooled.diff < 0) & (r.table["p_holm"] < config.design.alpha)
            results[i] = SegmentAnalysis(
                r.column, r.table, r.pooled, r.stratified, r.heterogeneity_p, r.simpson,
                r.table.loc[against, "segment"].tolist(), r.skipped,
            )  # fmt: skip
    return results
