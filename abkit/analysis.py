"""Runs the whole analysis of one experiment: checks, effects, Bayesian results, segments."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from scipy import stats

from abkit import bayesian as by
from abkit import design
from abkit.config import ExperimentConfig, Metric
from abkit.cuped import CupedResult, cuped_metric
from abkit.frequentist import (
    BootstrapCI,
    Effect,
    RankTest,
    analyse_metric,
    benjamini_hochberg,
    bootstrap_cis,
    holm,
    mann_whitney,
    split_groups,
)
from abkit.sanity import Check, run_checks
from abkit.segments import SegmentAnalysis, analyse_segments
from abkit.sequential import boundaries, critical_value

Role = Literal["primary", "secondary", "guardrail"]


@dataclass(frozen=True)
class MetricResult:
    metric: Metric
    role: Role
    raw: Effect
    cuped: CupedResult | None
    used: Effect
    """The estimate used for decisions: CUPED when it is available and switched on, else raw."""
    bayes: by.BayesResult
    p_holm: float
    p_bh: float
    rank: RankTest | None = None
    bootstrap: tuple[BootstrapCI, ...] = ()
    revenue_model: by.BayesResult | None = None
    predictive: tuple[by.PredictiveCheck, ...] = ()

    @property
    def sign(self) -> int:
        return 1 if self.metric.direction == "increase" else -1


@dataclass(frozen=True)
class Progress:
    """How the collected sample compares with the plan."""

    required: design.SampleSize
    observed_control: int
    observed_treatment: int
    fraction: float
    """Statistical information collected, as a share of the plan (may exceed 1)."""
    critical_z: float
    """|z| needed at this point. 1.96 at the planned end, more when stopping early (alpha = 5%)."""
    ci_low: float
    ci_high: float
    """Interval of the primary effect at this critical value: the one used for the decision."""

    @property
    def early(self) -> bool:
        return self.fraction < 0.95


@dataclass(frozen=True)
class Analysis:
    config: ExperimentConfig
    frame: pd.DataFrame
    checks: list[Check]
    primary: MetricResult
    secondary: list[MetricResult]
    guardrails: list[MetricResult]
    progress: Progress
    sensitivity: list[by.BayesResult]
    segments: list[SegmentAnalysis]
    cumulative: pd.DataFrame | None

    @property
    def results(self) -> list[MetricResult]:
        return [self.primary, *self.secondary, *self.guardrails]

    @property
    def n_users(self) -> int:
        return len(self.frame)


def required_sample(config: ExperimentConfig) -> design.SampleSize:
    d = config.design
    # A decrease is the hard-to-detect side to plan for only when lower is better.
    effect = d.mde_abs if config.primary.direction == "increase" else -d.mde_abs
    if config.primary.type == "binary":
        return design.sample_size_proportions(d.baseline, effect, d.alpha, d.power, d.treatment_share)
    assert d.sd is not None
    return design.sample_size_means(d.sd, effect, d.alpha, d.power, d.treatment_share)


def _information(n_c: float, n_t: float) -> float:
    return 1 / (1 / n_c + 1 / n_t)


def _progress(config: ExperimentConfig, effect: Effect) -> Progress:
    required = required_sample(config)
    fraction = _information(effect.n_control, effect.n_treatment) / _information(
        required.control, required.treatment
    )
    d = config.design
    # Below 95% of the plan the look is "early" and pays the alpha-spending price.
    looks_done = d.planned_looks if fraction >= 0.95 else None
    crit = critical_value(1.0 if looks_done else fraction, d.planned_looks, d.alpha)
    return Progress(
        required, effect.n_control, effect.n_treatment, fraction, crit,
        effect.diff - crit * effect.se, effect.diff + crit * effect.se,
    )  # fmt: skip


def _bayes(
    frame: pd.DataFrame, config: ExperimentConfig, metric: Metric, used: Effect, adjusted: bool, primary: bool
) -> by.BayesResult:
    sign = 1 if metric.direction == "increase" else -1
    alpha = config.design.alpha
    rope = config.rope if primary else 0.01 * abs(used.control)
    if metric.type == "binary" and not adjusted:
        c, t = split_groups(frame, config)
        b = config.bayes
        label = "weak" if b.prior_strength <= 10 else "configured"
        prior = by.BetaPrior.from_mean(b.prior_mean, b.prior_strength, label)
        return by.beta_binomial(
            int(c[metric.column].sum()), len(c), int(t[metric.column].sum()), len(t),
            rope, prior, alpha, sign, metric.name,
        )  # fmt: skip
    # Weak prior: ten MDEs for the primary metric, half of the control level for the others.
    sd = 10 * config.design.mde_abs if primary else max(0.5 * abs(used.control), 10 * used.se)
    se = max(used.se, 1e-12)
    return by.normal_lift(used.control, used.diff, se, rope, by.NormalPrior(0, sd), alpha, sign, metric.name)


def _metric_result(
    frame: pd.DataFrame, config: ExperimentConfig, metric: Metric, role: Role, use_cuped: bool, n_boot: int
) -> MetricResult:
    raw = analyse_metric(frame, config, metric)
    adjusted = cuped_metric(frame, config, metric)
    used = adjusted.effect if adjusted is not None and use_cuped else raw
    bayes = _bayes(frame, config, metric, used, used is not raw, role == "primary")
    rank, revenue = None, None
    boots: tuple[BootstrapCI, ...] = ()
    predictive: tuple[by.PredictiveCheck, ...] = ()
    if metric.type in ("continuous", "revenue"):
        c, t = split_groups(frame, config)
        y_c, y_t = c[metric.column].to_numpy(dtype=float), t[metric.column].to_numpy(dtype=float)
        rank = mann_whitney(y_c, y_t)
        a = config.design.alpha
        boots = (
            *bootstrap_cis(y_c, y_t, "mean", a, n_boot),
            *bootstrap_cis(y_c, y_t, "median", a, n_boot),
        )
        if metric.type == "revenue" and min((y_c > 0).sum(), (y_t > 0).sum()) >= 10:
            sign = 1 if metric.direction == "increase" else -1
            revenue = by.zero_inflated_lognormal(y_c, y_t, bayes.rope, a, sign, metric.name)
            predictive = tuple(by.posterior_predictive(y_c))
    return MetricResult(
        metric, role, raw, adjusted, used, bayes, used.p_value, used.p_value, rank, boots, revenue, predictive
    )


def _correct(results: list[MetricResult]) -> list[MetricResult]:
    """Correct the secondary metrics as one family. The single primary metric needs no correction."""
    if not results:
        return results
    p = np.array([r.used.p_value for r in results])
    return [
        MetricResult(**{**r.__dict__, "p_holm": float(h), "p_bh": float(b)})
        for r, h, b in zip(results, holm(p), benjamini_hochberg(p), strict=True)
    ]


def _sensitivity(
    frame: pd.DataFrame, config: ExperimentConfig, primary: MetricResult
) -> list[by.BayesResult]:
    d, sign, used = config.design, primary.sign, primary.used
    if primary.metric.type == "binary" and used is primary.raw:
        c, t = split_groups(frame, config)
        col = primary.metric.column
        counts = int(c[col].sum()), len(c), int(t[col].sum()), len(t)
        return [
            by.beta_binomial(*counts, config.rope, p, d.alpha, sign, primary.metric.name)
            for p in by.beta_priors(d.baseline)
        ]
    se = max(used.se, 1e-12)
    return [
        by.normal_lift(used.control, used.diff, se, config.rope, p, d.alpha, sign, primary.metric.name)
        for p in by.normal_priors(d.mde_abs)
    ]


def cumulative_effect(frame: pd.DataFrame, config: ExperimentConfig, use_cuped: bool) -> pd.DataFrame | None:
    """Primary effect after each day, with the naive interval and the sequential (valid) one."""
    if config.columns.date is None:
        return None
    day = pd.to_datetime(frame[config.columns.date]).dt.normalize()
    required = required_sample(config)
    plan = _information(required.control, required.treatment)
    z = stats.norm.ppf(1 - config.design.alpha / 2)
    rows = []
    for current in sorted(day.unique()):
        part = frame[day <= current]
        sizes = part[config.columns.group].value_counts()
        if len(sizes) < 2 or sizes.min() < 30:
            continue
        effect = analyse_metric(part, config, config.primary)
        if use_cuped:
            adjusted = cuped_metric(part, config, config.primary)
            effect = adjusted.effect if adjusted else effect
        fraction = _information(effect.n_control, effect.n_treatment) / plan
        rows.append((current, effect.diff, effect.se, min(fraction, 1.0)))
    if len(rows) < 2:
        return None
    out = pd.DataFrame(rows, columns=["date", "diff", "se", "fraction"])
    out["low"], out["high"] = out["diff"] - z * out["se"], out["diff"] + z * out["se"]
    # Daily looks. Once the planned sample is reached the last boundary is kept.
    unique = out["fraction"].drop_duplicates().tolist()
    bound = dict(zip(unique, boundaries(unique, config.design.alpha), strict=True))
    crit = out["fraction"].map(bound)
    out["seq_low"], out["seq_high"] = out["diff"] - crit * out["se"], out["diff"] + crit * out["se"]
    return out


def analyse(
    data: pd.DataFrame, config: ExperimentConfig, use_cuped: bool = True, n_boot: int = 4000
) -> Analysis:
    frame, checks = run_checks(data, config)
    primary = _metric_result(frame, config, config.primary, "primary", use_cuped, n_boot)
    secondary = [_metric_result(frame, config, m, "secondary", use_cuped, n_boot) for m in config.secondary]
    guardrails = [_metric_result(frame, config, m, "guardrail", use_cuped, n_boot) for m in config.guardrails]
    return Analysis(
        config=config,
        frame=frame,
        checks=checks,
        primary=primary,
        secondary=_correct(secondary),
        guardrails=guardrails,
        progress=_progress(config, primary.used),
        sensitivity=_sensitivity(frame, config, primary),
        segments=analyse_segments(frame, config) if config.columns.segments else [],
        cumulative=cumulative_effect(frame, config, use_cuped),
    )
