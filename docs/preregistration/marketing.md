# Experiment plan: Marketing campaign: ads vs public service announcement

**Retrospective.** This plan was written after the data was public, so it is not a true pre-registration. It shows how the plan would have been written.

## 1. Hypotheses
- **H1:** Showing the ad campaign increases the share of users who buy.
- **H0:** The ad campaign does not change the conversion rate.

## 2. Variants
- **Control:** `psa`
- **Treatment:** `ad`, planned share 96%
- **Unit of randomisation and analysis:** user (`user_id`)

## 3. Metrics
**Primary (a single one):** Conversion rate (binary, `converted`, good direction: increase)

**Secondary (Holm and Benjamini-Hochberg corrections):**
- none

**Guardrails:**
- none available in the data

## 4. Sample size
| Parameter | Value |
|---|---|
| Expected control value | 2.00% |
| Minimum useful effect (MDE) | 0.30 pp |
| Alpha (two-sided) / power | 5% / 80% |
| Users needed: control / treatment | 19,573 / 469,745 |
| Duration | unknown: the daily traffic is not documented |

## 5. Analysis plan
- **Primary test:** two-proportion z-test
- **Pre-period covariate (CUPED):** none available
- **Looks:** a single look at the planned sample size, O'Brien-Fleming alpha spending. An unplanned early look pays the same price.
- **Bayesian analysis:** prior worth 2 observations (binary metrics) or a Normal prior of 10 MDEs (means); ROPE ±0.15 pp
- **Segments (exploratory only):** none

## 6. Validity checks before reading any result
Sample ratio mismatch (threshold p < 0.001), users in both groups, duplicates, missing values,
enrolment dates, drift of the effect, A/A test.

## 7. Decision rules
- **Redesign** if a critical check fails, or if the planned sample is reached and the result is inconclusive.
- **Don't ship** if a guardrail is harmed beyond its margin, if the primary metric is worse, or if an effect as
  large as the MDE is excluded.
- **Keep running** if the sample is not reached, if a guardrail is not cleared, or if the expected loss is above
  0.015 pp.
- **Ship** if the primary metric is significantly better and none of the above applies.
