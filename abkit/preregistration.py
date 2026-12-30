"""Fill the pre-registration template (docs/experiment_template.md) from an experiment config."""

from __future__ import annotations

from abkit.analysis import required_sample
from abkit.config import ExperimentConfig, Metric
from abkit.design import duration_days
from abkit.i18n import Formatter


def _metric(m: Metric) -> str:
    column = f"`{m.column}`" + (f" / `{m.denominator}`" if m.denominator else "")
    return f"{m.name} ({m.type}, {column}, good direction: {m.direction})"


def preregistration(config: ExperimentConfig) -> str:
    c, d, f = config, config.design, Formatter("en")
    size = required_sample(c)
    duration = (
        f"{duration_days(size.total, d.daily_users)} days (whole weeks) at {f.number(d.daily_users)} users per day"
        if d.daily_users
        else "unknown: the daily traffic is not documented"
    )
    kind = (
        "Simulated experiment."
        if c.simulated
        else "**Retrospective.** This plan was written after the data was public, so it is not a true "
        "pre-registration. It shows how the plan would have been written."
    )
    secondary = "\n".join(f"- {_metric(m)}" for m in c.secondary) or "- none"
    guardrails = (
        "\n".join(f"- {_metric(m)}, tolerated harm: {f.percent(m.margin_rel)} relative" for m in c.guardrails)
        or "- none available in the data"
    )
    segments = ", ".join(f"`{s}`" for s in c.columns.segments) or "none"
    covariate = f"`{c.columns.covariate}`" if c.columns.covariate else "none available"
    test = "two-proportion z-test" if c.primary.type == "binary" else "Welch's t-test"
    adjusted = "Welch's t-test on CUPED-adjusted values" if c.columns.covariate else test
    looks = "a single look at the planned sample size" if d.planned_looks == 1 else f"{d.planned_looks} looks"
    return f"""# Experiment plan: {c.title}

{kind}

## 1. Hypotheses
- **H1:** {c.hypothesis}
- **H0:** {c.null_hypothesis}

## 2. Variants
- **Control:** `{c.control}`
- **Treatment:** `{c.treatment}`, planned share {f.percent(d.treatment_share, digits=0)}
- **Unit of randomisation and analysis:** user (`{c.columns.user_id}`)

## 3. Metrics
**Primary (a single one):** {_metric(c.primary)}

**Secondary (Holm and Benjamini-Hochberg corrections):**
{secondary}

**Guardrails:**
{guardrails}

## 4. Sample size
| Parameter | Value |
|---|---|
| Expected control value | {f.level(c.primary, d.baseline)} |
| Minimum useful effect (MDE) | {f.diff(c.primary, d.mde_abs, signed=False)} |
| Alpha (two-sided) / power | {f.percent(d.alpha, digits=0)} / {f.percent(d.power, digits=0)} |
| Users needed: control / treatment | {f.number(size.control)} / {f.number(size.treatment)} |
| Duration | {duration} |

## 5. Analysis plan
- **Primary test:** {adjusted}
- **Pre-period covariate (CUPED):** {covariate}
- **Looks:** {looks}, O'Brien-Fleming alpha spending. An unplanned early look pays the same price.
- **Bayesian analysis:** prior worth {f.number(c.bayes.prior_strength)} observations (binary metrics) or a \
Normal prior of 10 MDEs (means); ROPE ±{f.diff(c.primary, c.rope, signed=False)}
- **Segments (exploratory only):** {segments}

## 6. Validity checks before reading any result
Sample ratio mismatch (threshold p < {c.srm_alpha:g}), users in both groups, duplicates, missing values,
enrolment dates, drift of the effect, A/A test.

## 7. Decision rules
- **Redesign** if a critical check fails, or if the planned sample is reached and the result is inconclusive.
- **Don't ship** if a guardrail is harmed beyond its margin, if the primary metric is worse, or if an effect as
  large as the MDE is excluded.
- **Keep running** if the sample is not reached, if a guardrail is not cleared, or if the expected loss is above
  {f.diff(c.primary, c.loss_threshold, signed=False)}.
- **Ship** if the primary metric is significantly better and none of the above applies.
"""
