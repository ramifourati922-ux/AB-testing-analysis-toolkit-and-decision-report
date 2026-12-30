"""Decision rules: ship / don't ship / keep running / redesign.

Rules are applied in this order, and the first one that matches wins:

1. A critical sanity check failed                                       -> redesign
2. A guardrail is significantly harmed, beyond its tolerated margin     -> don't ship
3. The primary metric is significantly worse                            -> don't ship
4. The primary metric is significantly better, and
   a. the whole interval is below the MDE (real but too small)          -> don't ship
   b. the expected loss is above the threshold                          -> keep running
   c. a guardrail cannot be cleared yet                                 -> keep running
   d. otherwise                                                         -> ship
5. The primary metric is inconclusive, and
   a. the whole interval is below the MDE (useful effect ruled out)     -> don't ship
   b. the planned sample is not reached                                 -> keep running
   c. the planned sample is reached                                     -> redesign

"Significant" uses the interval at the sequential critical value, so stopping early costs more evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from abkit.analysis import Analysis, MetricResult

Verdict = Literal["ship", "dont_ship", "keep_running", "redesign"]
GuardrailStatus = Literal["safe", "unclear", "harmed"]
CRITICAL = {"srm", "assignment_mismatch", "both_groups", "duplicates", "missing_values", "dates"}


@dataclass(frozen=True)
class GuardrailResult:
    result: MetricResult
    status: GuardrailStatus
    margin: float
    """Tolerated harm in absolute units."""
    worst_case: float
    """Largest harm compatible with the interval (0 when harm is excluded)."""


@dataclass(frozen=True)
class BusinessImpact:
    users: float
    monthly: bool
    """True: per month at the configured traffic. False: per 100,000 users (traffic unknown)."""
    units: float
    units_low: float
    units_high: float
    value: float | None
    value_low: float | None
    value_high: float | None


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    rule: str
    """Identifier of the rule that decided, e.g. 'primary_worse'."""
    failed_checks: list[str]
    guardrails: list[GuardrailResult]
    impact: BusinessImpact


def guardrail_status(result: MetricResult) -> GuardrailResult:
    """Non-inferiority test against the tolerated margin.

    Safe: even the worst case of the interval stays within the margin. Harmed: significantly worse, and
    the estimated harm is above the margin. Unclear: anything else.
    """
    e, sign = result.used, result.sign
    margin = result.metric.margin_rel * abs(e.control)
    worst = max(0.0, -e.ci_low if sign > 0 else e.ci_high)
    harm = -sign * e.diff
    if worst <= margin:
        status: GuardrailStatus = "safe"
    elif e.significant and harm > margin:
        status = "harmed"
    else:
        status = "unclear"
    return GuardrailResult(result, status, margin, worst)


def business_impact(analysis: Analysis) -> BusinessImpact:
    settings, p = analysis.config.impact, analysis.progress
    monthly = settings.monthly_users is not None
    users = settings.monthly_users or 100_000.0
    diff, low, high = (users * v for v in (analysis.primary.used.diff, p.ci_low, p.ci_high))
    price = settings.value_per_unit
    values = (None, None, None) if price is None else (diff * price, low * price, high * price)
    return BusinessImpact(users, monthly, diff, low, high, *values)


def decide(analysis: Analysis) -> Decision:
    config, primary, progress = analysis.config, analysis.primary, analysis.progress
    failed = [c.name for c in analysis.checks if c.status == "fail" and c.name in CRITICAL]
    guardrails = [guardrail_status(g) for g in analysis.guardrails]
    low, high = progress.ci_low, progress.ci_high
    if primary.sign < 0:
        low, high = -high, -low
    mde = config.design.mde_abs

    def result(verdict: Verdict, rule: str) -> Decision:
        return Decision(verdict, rule, failed, guardrails, business_impact(analysis))

    if failed:
        return result("redesign", "failed_checks")
    if any(g.status == "harmed" for g in guardrails):
        return result("dont_ship", "guardrail_harmed")
    if high < 0:
        return result("dont_ship", "primary_worse")
    if low > 0:
        if high < mde:
            return result("dont_ship", "too_small")
        if primary.bayes.loss_treatment > config.loss_threshold:
            return result("keep_running", "loss_too_high")
        if any(g.status == "unclear" for g in guardrails):
            return result("keep_running", "guardrail_unclear")
        return result("ship", "primary_better")
    if high < mde:
        return result("dont_ship", "useful_effect_excluded")
    if progress.early:
        return result("keep_running", "sample_not_reached")
    return result("redesign", "inconclusive_at_full_sample")
