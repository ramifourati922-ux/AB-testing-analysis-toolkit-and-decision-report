# E-commerce landing page: old page vs new page

## Decision: DON'T SHIP

We compared 'treatment' with 'control' on 290,584 users. Conversion rate went from 12.04% to 11.88%: a change of −0.16 pp (95% interval −0.39 pp to +0.078 pp), or −1.3% in relative terms. The probability that 'treatment' is better is 9.5%. Recommendation: keep the current version.

### Why

- No significant effect was found, and the interval excludes the minimum useful effect (0.60 pp). More data would not change the decision.
- Expected loss: choosing 'treatment' costs 0.16 pp on average over the possible true effects (accepted threshold: 0.030 pp).
- Guardrails: none is available in this dataset, so side effects were not measured.
- Estimated impact per month, for 400,000 users: −631 on 'Conversion rate' (−1,575 to +313).
- Warnings to keep in mind: Assignment vs exposure, Users in both groups, Duplicate users (see the sanity checks).

### Next step

Keep 'control'. Look for the reason before testing a new variant.

## Context and plan

An e-commerce site tested a redesigned landing page. Visitors were assigned to the old page (control) or the new page (treatment), and the file records whether each visitor converted.

Some rows contradict themselves: a control user who saw the new page, or a treatment user who saw the old one. We cannot know which field is wrong, so these rows are removed before the analysis instead of being reassigned.

| Item | Value |
|---|---|
| Hypothesis | The new landing page increases the share of visitors who convert. |
| Null hypothesis | The new landing page does not change the conversion rate. |
| Primary metric | Conversion rate |
| Secondary metrics | none |
| Guardrails | none |
| Minimum useful effect (MDE) | 0.60 pp |
| Alpha / power | 5% / 80% |
| Planned share of 'treatment' | 50% |
| Required users | 94,072 |
| Analysed users | 290,584 |
| Information collected vs plan | 309% |
| Planned duration | 14 days |

## Sanity checks

| Check | Status | Detail |
|---|---|---|
| Sample ratio (SRM) | OK | 50.01% of users in 'treatment', 50.00% planned (p = 0.947) |
| Assignment vs exposure | Warning | 3,893 rows removed (1.32%) |
| Users in both groups | Warning | 1,895 users seen in both groups (0.65%). 0 still in both after the other rules, removed |
| Duplicate users | Warning | 1 rows removed (0.00%) |
| Missing values | OK | none found |
| Enrolment dates | OK | 2017-01-02 to 2017-01-24, 23 days. Stability of the split over time: p = 0.921 |
| Drift of the effect (novelty) | OK | trend of −0.006 pp per day (p = 0.759) |
| A/A test on the control group | OK | 4.4% false positives over 500 random splits (5.0% expected) |

## Primary metric

| Conversion rate | Frequentist | Bayesian |
|---|---|---|
| Method | two-proportion z-test | Beta-Binomial, prior Beta(1, 1) (weak) |
| Absolute effect | −0.16 pp | −0.16 pp |
| 95% interval | −0.39 pp to +0.078 pp | −0.39 pp to +0.078 pp |
| Relative effect | −1.3% (−3.2% to +0.7%) | −1.3% (−3.2% to +0.7%) |
| Evidence | p = 0.190 | P(better) = 9.5% |
| Risk of choosing 'treatment' | not defined | expected loss 0.16 pp |
| Decision rule | not significant at 5% | undecided (ROPE ±0.30 pp) |

Both approaches agree that the direction of the effect is not established. The p-value answers: how surprising is this difference if there is no effect? The posterior answers: given the data and the prior, how likely is each effect size?

![Posterior distribution of the effect](images/landing_page/posterior.png)

## Effect over time

The test collected 309% of the planned information. The extra data only narrows the interval. The wide band stays valid if the result is checked every day. The narrow band is only valid once, at the planned end.

![Cumulative effect on Conversion rate](images/landing_page/cumulative.png)

## Sensitivity to the prior

| Prior | Effect | P(better) | Expected loss |
|---|---|---|---|
| Weak: Beta(1, 1) | −0.16 pp (−0.39 pp to +0.078 pp) | 9.5% | 0.16 pp |
| Moderate: Beta(120, 880) | −0.16 pp (−0.39 pp to +0.079 pp) | 9.6% | 0.16 pp |
| Informative: Beta(2400, 17600) | −0.14 pp (−0.36 pp to +0.083 pp) | 11.0% | 0.14 pp |

The conclusion does not depend on the prior.

## Segments (exploratory)

**Exploratory: confirm any segment finding with a new test.**

| Segment | Users | Effect | Holm | BH | Shrunken effect |
|---|---|---|---|---|---|
| day_type: weekday | 211,000 | −0.037 pp (−0.31 pp to +0.24 pp) | 1.000 | 0.795 | −0.079 pp (−0.35 pp to +0.20 pp) |
| day_type: weekend | 79,584 | −0.48 pp (−0.93 pp to −0.028 pp) | 0.224 | 0.224 | −0.37 pp (−0.82 pp to +0.027 pp) |
| day_part: afternoon | 72,752 | −0.13 pp (−0.61 pp to +0.34 pp) | 1.000 | 0.700 | −0.15 pp (−0.52 pp to +0.23 pp) |
| day_part: evening | 72,646 | +0.27 pp (−0.21 pp to +0.74 pp) | 0.810 | 0.405 | +0.043 pp (−0.35 pp to +0.53 pp) |
| day_part: morning | 72,583 | −0.38 pp (−0.85 pp to +0.097 pp) | 0.516 | 0.238 | −0.26 pp (−0.68 pp to +0.096 pp) |
| day_part: night | 72,603 | −0.39 pp (−0.85 pp to +0.079 pp) | 0.516 | 0.238 | −0.27 pp (−0.69 pp to +0.086 pp) |

- day_type: no evidence that the effect differs between segments (heterogeneity p = 0.101).
- day_part: no evidence that the effect differs between segments (heterogeneity p = 0.183).

![Effect by segment (exploratory)](images/landing_page/segments.png)

## Business impact

Estimated impact per month, for 400,000 users: −631 on 'Conversion rate' (−1,575 to +313). The estimate assumes that all users get 'treatment' and that the effect stays the same after the test.

## What this case teaches

- "Not significant" is not the end of the analysis. Because the sample is large, the interval also excludes an effect big enough to matter, and that is what justifies stopping.
- Cleaning before testing matters. Users seen in both groups, or shown the wrong page, would have blurred the comparison.
- Two segments with opposite signs are expected when the true effect is close to zero. The corrected p-values and the shrunken effects protect against reading a story into them.

## Limitations

- The file has no guardrail metric (revenue, bounce rate, latency), so harm elsewhere cannot be excluded.
- The file has no pre-period covariate, so CUPED cannot be applied.
- Segments are limited to the time of the visit. Device and country are not recorded.
- The design parameters were written after the data was public. This is a retrospective exercise.

*Report generated by abkit. All numbers come from the code, and the text from fixed templates.*
