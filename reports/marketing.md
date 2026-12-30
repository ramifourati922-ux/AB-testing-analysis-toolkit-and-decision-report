# Marketing campaign: ads vs public service announcement

## Decision: SHIP

We compared 'ad' with 'psa' on 588,101 users. Conversion rate went from 1.79% to 2.55%: a change of +0.77 pp (95% interval +0.60 pp to +0.94 pp), or +43.1% in relative terms. The probability that 'ad' is better is > 99.9%. Recommendation: ship it.

### Why

- The primary metric is significantly better: the whole interval is above zero.
- Practical significance: the whole interval is above the minimum useful effect (0.30 pp).
- Expected loss: choosing 'ad' costs < 0.001 pp on average over the possible true effects (accepted threshold: 0.015 pp).
- Guardrails: none is available in this dataset, so side effects were not measured.
- Estimated impact per 100,000 users (monthly traffic is unknown): +769 on 'Conversion rate' (+595 to +943).

### Next step

Roll out, and keep a small holdout group for a few weeks to confirm the effect.

## Context and plan

A company showed its ads to most users, and a public service announcement (PSA) of the same size and in the same place to a small control group. The comparison measures how many purchases the ads caused, and does not count people who would have bought anyway.

The planned split is not documented. The observed split is almost exactly 96/4, so 96/4 is used as the plan. The sample ratio check is therefore weaker here than in a test with a documented split. The columns "total ads", "most ads day" and "most ads hour" are measured after assignment, so they are not used as segments: slicing by them would compare groups that are no longer comparable.

| Item | Value |
|---|---|
| Hypothesis | Showing the ad campaign increases the share of users who buy. |
| Null hypothesis | The ad campaign does not change the conversion rate. |
| Primary metric | Conversion rate |
| Secondary metrics | none |
| Guardrails | none |
| Minimum useful effect (MDE) | 0.30 pp |
| Alpha / power | 5% / 80% |
| Planned share of 'ad' | 96% |
| Required users | 489,318 |
| Analysed users | 588,101 |
| Information collected vs plan | 120% |

## Sanity checks

| Check | Status | Detail |
|---|---|---|
| Sample ratio (SRM) | OK | 96.00% of users in 'ad', 96.00% planned (p = 1.000) |
| Users in both groups | OK | none found |
| Duplicate users | OK | none found |
| Missing values | OK | none found |
| Enrolment dates | Not possible | the data has no column for it |
| Drift of the effect (novelty) | Not possible | the data has no column for it |
| A/A test on the control group | OK | 5.6% false positives over 500 random splits (5.0% expected) |

## Primary metric

| Conversion rate | Frequentist | Bayesian |
|---|---|---|
| Method | two-proportion z-test | Beta-Binomial, prior Beta(1, 1) (weak) |
| Absolute effect | +0.77 pp | +0.77 pp |
| 95% interval | +0.60 pp to +0.94 pp | +0.59 pp to +0.94 pp |
| Relative effect | +43.1% (+30.0% to +57.5%) | +42.8% (+30.0% to +57.6%) |
| Evidence | p < 0.001 | P(better) > 99.9% |
| Risk of choosing 'ad' | not defined | expected loss < 0.001 pp |
| Decision rule | significant at 5% | better than the ROPE (±0.15 pp) |

Both approaches agree. With this much data and a weak prior, the two intervals are almost the same. The p-value answers: how surprising is this difference if there is no effect? The posterior answers: given the data and the prior, how likely is each effect size?

![Posterior distribution of the effect](images/marketing/posterior.png)

## Effect over time

The test collected 120% of the planned information. The extra data only narrows the interval.

## Sensitivity to the prior

| Prior | Effect | P(better) | Expected loss |
|---|---|---|---|
| Weak: Beta(1, 1) | +0.77 pp (+0.59 pp to +0.94 pp) | > 99.9% | < 0.001 pp |
| Moderate: Beta(20, 980) | +0.76 pp (+0.58 pp to +0.93 pp) | > 99.9% | < 0.001 pp |
| Informative: Beta(400, 19600) | +0.65 pp (+0.52 pp to +0.78 pp) | > 99.9% | < 0.001 pp |

The conclusion does not depend on the prior.

## Business impact

Estimated impact per 100,000 users (monthly traffic is unknown): +769 on 'Conversion rate' (+595 to +943). The estimate assumes that all users get 'ad' and that the effect stays the same after the test.

## What this case teaches

- An uneven split is fine if it is planned. The precision is then limited by the smaller group.
- With an effect this clear, the frequentist and Bayesian results are the same for any practical purpose, whatever the prior.
- A test measures the average effect of being shown the ads. Finding the best number of ads per user needs another experiment, with exposure assigned at random.

## Limitations

- The cost of the campaign is not in the file. "Ship" means the ads work, not that they are profitable.
- Dates are not recorded, so novelty, ad fatigue and the duration of the test cannot be checked.
- The file has no guardrail metric (unsubscribes, complaints).
- Heavy exposure and buying are correlated in the file. This is not evidence that more ads cause more sales.
- The design parameters were written after the data was public. This is a retrospective exercise.

*Report generated by abkit. All numbers come from the code, and the text from fixed templates.*
