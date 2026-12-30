# Methods

## Frequentist
| Method | Use it for | Notes |
|---|---|---|
| Two-proportion z-test | Conversion, retention | Pooled variance for the test, unpooled for the interval |
| Welch's t-test | Means | Does not assume equal variances |
| Mann-Whitney U | Skewed metrics | Tests whether one group tends to be higher. Says nothing about the mean, so it cannot price a change |
| Bootstrap (percentile, BCa) | Means of skewed metrics, medians | BCa corrects bias and skewness |
| Delta method | Ratios such as revenue per session | Needed when users are randomised but the denominator is not the user |
| Holm / Benjamini-Hochberg | Several secondary metrics or segments | Holm: any false positive. BH: share of false discoveries |

Relative effects use a delta-method interval on the log ratio.

## CUPED
`y_adj = y − θ (x − mean(x))`, where `x` is measured **before** the assignment and `θ = cov(x, y) / var(x)` inside the
groups. The effect stays the same on average, and its variance is multiplied by `1 − ρ²`. A covariate measured after the
assignment can absorb a part of the effect and bias the result.

## Sequential testing
Checking a test every day and stopping at the first p < 0.05 gives far more than 5% of false positives.
- **O'Brien-Fleming alpha spending** (Lan-DeMets): very strict at first, almost the normal threshold at the end. The
  boundaries are computed by numerical integration and match the published tables. This is what the decision uses.
  A test stopped before 95% of its planned information pays this price even if no early look was planned.
- **mSPRT:** valid at any time, without a planned end. It needs more data for the same power.

## Bayesian
| Model | Use it for | Prior |
|---|---|---|
| Beta-Binomial | Rates | Beta(1, 1) by default, the same for both variants |
| Normal-Normal on the effect | Means, ratios, CUPED estimates | Normal(0, 10 × MDE) for the primary metric |
| Zero-inflated lognormal | Revenue | Beta(1, 1) for buying, weak Normal-Inverse-Gamma for log amounts |

All models are conjugate, so PyMC is not needed. P(better) and the expected loss of the Beta-Binomial model are computed
by one-dimensional integration, without Monte Carlo noise.

- **P(better):** probability that the treatment is better than the control.
- **Expected loss:** average harm of choosing the treatment, counting zero when it is in fact better.
- **ROPE:** zone of effects too small to matter (default ± half of the MDE). The result is "better", "worse",
  "equivalent" or "undecided", depending on where the credible interval lies.
- **Prior sensitivity:** weak, moderate (1,000 past users per variant) and informative (20,000) priors.
- **Posterior predictive checks:** the revenue model simulates new data. If the real data does not look like it, the
  report tells you to ignore the model.

A technical detail: with an inverse-gamma prior, the exact posterior mean of a lognormal mean is infinite. The intervals
are not affected, and with thousands of buyers the problem never shows in practice, but the model should not be used
with very few buyers. The code refuses fewer than 10 per group.

## Segments
Effects are shown raw (with Holm and BH corrections over all segments of all columns) and shrunken by a hierarchical
Normal model, which pulls noisy segments towards the average. The between-segment variance is integrated on a grid.

**Simpson's paradox** is reported when the pooled effect and the average within-segment effect are both clearly non-zero
and have opposite signs. In a randomised test this points to a broken assignment.

## Decision rules
Applied in this order, and the first match wins (`abkit/decision.py`):

1. A critical check failed → **redesign**
2. A guardrail is significantly worse, beyond its margin → **don't ship**
3. The primary metric is significantly worse → **don't ship**
4. The primary metric is significantly better, and:
   the interval is entirely below the MDE → **don't ship**;
   the expected loss is above the threshold → **keep running**;
   a guardrail is not cleared → **keep running**;
   otherwise → **ship**
5. The primary metric is inconclusive, and:
   the interval excludes the MDE → **don't ship**;
   the planned sample is not reached → **keep running**;
   otherwise → **redesign**

## References
- Deng, Xu, Kohavi, Walker (2013), *Improving the Sensitivity of Online Controlled Experiments by Utilizing
  Pre-Experiment Data*
- Deng, Knoblich, Lu (2018), *Applying the Delta Method in Metric Analytics*
- Lan, DeMets (1983), *Discrete Sequential Boundaries for Clinical Trials*
- Johari, Pekelis, Walsh (2015), *Always Valid Inference*
- Fabijan et al. (2019), *Diagnosing Sample Ratio Mismatch in Online Controlled Experiments*
- Kohavi, Tang, Xu (2020), *Trustworthy Online Controlled Experiments*
