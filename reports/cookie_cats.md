# Cookie Cats: first gate at level 30 vs level 40

## Decision: DON'T SHIP

We compared 'gate_40' with 'gate_30' on 90,189 users. Day-7 retention went from 19.02% to 18.20%: a change of −0.82 pp (95% interval −1.33 pp to −0.31 pp), or −4.3% in relative terms. The probability that 'gate_40' is better is < 0.1%. Recommendation: keep the current version.

### Why

- The primary metric is significantly worse: the whole interval is on the wrong side of zero.
- Expected loss: choosing 'gate_40' costs 0.82 pp on average over the possible true effects (accepted threshold: 0.050 pp).
- Guardrail 'Day-1 retention': safe (worst case 1.24 pp, tolerated 1.34 pp).
- Estimated impact per 100,000 users (monthly traffic is unknown): −820 on 'Day-7 retention' (−1,328 to −312).
- Warnings to keep in mind: Sample ratio (SRM) (see the sanity checks).

### Next step

Keep 'gate_30'. Look for the reason before testing a new variant.

## Context and plan

Cookie Cats is a mobile puzzle game. A gate forces players to wait or pay before going on. The studio tested whether a later first gate (level 40 instead of level 30) keeps more players in the game. Day-7 retention is the primary metric because it is closer to long-term value than day-1 retention.

Game rounds are counts with many zeros and a very long tail. One control player has an implausibly high number of rounds. It is kept in the data, which is why the mean is reported next to the median, the rank test and the bootstrap. The metric uses the "revenue" type, which means "zero-inflated and heavy-tailed" and does not mean money.

| Item | Value |
|---|---|
| Hypothesis | Moving the first gate from level 30 to level 40 increases 7-day retention. |
| Null hypothesis | Moving the gate does not change 7-day retention. |
| Primary metric | Day-7 retention |
| Secondary metrics | Game rounds (14 days) |
| Guardrails | Day-1 retention |
| Minimum useful effect (MDE) | 1.00 pp |
| Alpha / power | 5% / 80% |
| Planned share of 'gate_40' | 50% |
| Required users | 49,282 |
| Analysed users | 90,189 |
| Information collected vs plan | 183% |

## Sanity checks

| Check | Status | Detail |
|---|---|---|
| Sample ratio (SRM) | Warning | 50.44% of users in 'gate_40', 50.00% planned (p = 0.009) |
| Users in both groups | OK | none found |
| Duplicate users | OK | none found |
| Missing values | OK | none found |
| Enrolment dates | Not possible | the data has no column for it |
| Drift of the effect (novelty) | Not possible | the data has no column for it |
| A/A test on the control group | OK | 5.0% false positives over 500 random splits (5.0% expected) |

The split is a little unusual (p = 0.009). It passes the usual threshold for sample ratio mismatch (0.001) but would fail a stricter one (0.01). The assignment should be investigated.

## Primary metric

| Day-7 retention | Frequentist | Bayesian |
|---|---|---|
| Method | two-proportion z-test | Beta-Binomial, prior Beta(1, 1) (weak) |
| Absolute effect | −0.82 pp | −0.82 pp |
| 95% interval | −1.33 pp to −0.31 pp | −1.33 pp to −0.31 pp |
| Relative effect | −4.3% (−6.9% to −1.7%) | −4.3% (−6.9% to −1.7%) |
| Evidence | p = 0.002 | P(better) < 0.1% |
| Risk of choosing 'gate_40' | not defined | expected loss 0.82 pp |
| Decision rule | significant at 5% | undecided (ROPE ±0.50 pp) |

Both approaches agree. With this much data and a weak prior, the two intervals are almost the same. The p-value answers: how surprising is this difference if there is no effect? The posterior answers: given the data and the prior, how likely is each effect size?

![Posterior distribution of the effect](images/cookie_cats/posterior.png)

## Effect over time

The test collected 183% of the planned information. The extra data only narrows the interval.

## Sensitivity to the prior

| Prior | Effect | P(better) | Expected loss |
|---|---|---|---|
| Weak: Beta(1, 1) | −0.82 pp (−1.33 pp to −0.31 pp) | < 0.1% | 0.82 pp |
| Moderate: Beta(190, 810) | −0.80 pp (−1.31 pp to −0.30 pp) | < 0.1% | 0.80 pp |
| Informative: Beta(3800, 16200) | −0.57 pp (−0.99 pp to −0.15 pp) | 0.4% | 0.57 pp |

The conclusion does not depend on the prior.

## Other metrics

| Metric | Role | Effect | Relative effect | p-value | Holm | BH | P(better) |
|---|---|---|---|---|---|---|---|
| Game rounds (14 days) | Secondary | 52.46 → 51.30 | −2.2% (−6.9% to +2.7%) | 0.376 | 0.376 | 0.376 | 18.8% |
| Day-1 retention | Guardrail | 44.82% → 44.23% | −1.3% (−2.7% to +0.1%) | 0.074 | – | – | 3.7% |

Secondary p-values are corrected together: Holm limits the risk of any false positive, Benjamini-Hochberg (BH) limits the share of false discoveries. Guardrails are not corrected, so that harm is not hidden.

![Relative effect by metric](images/cookie_cats/metrics.png)

## Checks for skewed metrics

| Metric | Method | Effect | 95% interval |
|---|---|---|---|
| Game rounds (14 days) | Mean, t interval | −1.16 | −3.72 to +1.40 |
| Game rounds (14 days) | Mean, percentile bootstrap | −1.16 | −4.08 to +0.934 |
| Game rounds (14 days) | Mean, BCa bootstrap | −1.16 | −5.50 to +0.568 |
| Game rounds (14 days) | Median, percentile bootstrap | −1 | −1 to 0 |
| Game rounds (14 days) | Median, BCa bootstrap | −1 | −1 to 0 |
| Game rounds (14 days) | Mean, zero-inflated lognormal model | −0.095 | −1.83 to +1.64 |

- Game rounds (14 days): a random 'gate_40' user is above a random 'gate_30' user 49.62% of the time, ties counted as half (Mann-Whitney p = 0.050). 50% means no difference.
- Posterior predictive checks for Game rounds (14 days): the model does NOT reproduce the mean, the 99th percentile. Ignore the model row and use the bootstrap.

## Business impact

Estimated impact per 100,000 users (monthly traffic is unknown): −820 on 'Day-7 retention' (−1,328 to −312). The estimate assumes that all users get 'gate_40' and that the effect stays the same after the test.

## What this case teaches

- A plausible idea can hurt. The later gate gives more free play, but fewer players are still there after a week.
- The sample ratio deserves a question to the engineering team. The decision does not depend on it, because it keeps the existing version.
- For very skewed counts, the mean alone is fragile. The report shows several estimates, and the predictive checks show when the parametric model must be ignored.

## Limitations

- Installation dates are not recorded, so novelty, seasonality and the duration of the test cannot be checked.
- Many players never reached level 30 and never saw any gate. This dilutes the measured effect.
- The file has no revenue, although the gate also exists to sell. The financial effect is unknown.
- The design parameters were written after the data was public. This is a retrospective exercise.

*Report generated by abkit. All numbers come from the code, and the text from fixed templates.*
