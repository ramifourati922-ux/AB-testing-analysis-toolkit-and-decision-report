# Experiment plan: E-commerce landing page: old page vs new page

**Retrospective.** This plan was written after the data was public, so it is not a true pre-registration. It shows how the plan would have been written.

## 1. Hypotheses
- **H1:** The new landing page increases the share of visitors who convert.
- **H0:** The new landing page does not change the conversion rate.

## 2. Variants
- **Control:** `control`
- **Treatment:** `treatment`, planned share 50%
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
| Expected control value | 12.00% |
| Minimum useful effect (MDE) | 0.60 pp |
| Alpha (two-sided) / power | 5% / 80% |
| Users needed: control / treatment | 47,036 / 47,036 |
| Duration | 14 days (whole weeks) at 13,300 users per day |

## 5. Analysis plan
- **Primary test:** two-proportion z-test
- **Pre-period covariate (CUPED):** none available
- **Looks:** a single look at the planned sample size, O'Brien-Fleming alpha spending. An unplanned early look pays the same price.
- **Bayesian analysis:** prior worth 2 observations (binary metrics) or a Normal prior of 10 MDEs (means); ROPE ±0.30 pp
- **Segments (exploratory only):** `day_type`, `day_part`

## 6. Validity checks before reading any result
Sample ratio mismatch (threshold p < 0.001), users in both groups, duplicates, missing values,
enrolment dates, drift of the effect, A/A test.

## 7. Decision rules
- **Redesign** if a critical check fails, or if the planned sample is reached and the result is inconclusive.
- **Don't ship** if a guardrail is harmed beyond its margin, if the primary metric is worse, or if an effect as
  large as the MDE is excluded.
- **Keep running** if the sample is not reached, if a guardrail is not cleared, or if the expected loss is above
  0.030 pp.
- **Ship** if the primary metric is significantly better and none of the above applies.
