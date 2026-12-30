# Experiment plan: Simulated demo: one-page checkout

Simulated experiment.

## 1. Hypotheses
- **H1:** A one-page checkout increases the share of visitors who buy.
- **H0:** The one-page checkout does not change the conversion rate.

## 2. Variants
- **Control:** `current`
- **Treatment:** `one_page`, planned share 50%
- **Unit of randomisation and analysis:** user (`user_id`)

## 3. Metrics
**Primary (a single one):** Conversion rate (binary, `converted`, good direction: increase)

**Secondary (Holm and Benjamini-Hochberg corrections):**
- Revenue per user (revenue, `revenue`, good direction: increase)
- Revenue per session (ratio, `revenue` / `sessions`, good direction: increase)

**Guardrails:**
- Refunds per order (ratio, `refunded` / `converted`, good direction: decrease), tolerated harm: 20.0% relative
- Page latency (ms) (continuous, `latency_ms`, good direction: decrease), tolerated harm: 2.0% relative

## 4. Sample size
| Parameter | Value |
|---|---|
| Expected control value | 12.00% |
| Minimum useful effect (MDE) | 0.70 pp |
| Alpha (two-sided) / power | 5% / 80% |
| Users needed: control / treatment | 34,678 / 34,678 |
| Duration | 28 days (whole weeks) at 2,850 users per day |

## 5. Analysis plan
- **Primary test:** Welch's t-test on CUPED-adjusted values
- **Pre-period covariate (CUPED):** `pre_spend`
- **Looks:** 4 looks, O'Brien-Fleming alpha spending. An unplanned early look pays the same price.
- **Bayesian analysis:** prior worth 2 observations (binary metrics) or a Normal prior of 10 MDEs (means); ROPE ±0.35 pp
- **Segments (exploratory only):** `device`, `country`, `customer`

## 6. Validity checks before reading any result
Sample ratio mismatch (threshold p < 0.001), users in both groups, duplicates, missing values,
enrolment dates, drift of the effect, A/A test.

## 7. Decision rules
- **Redesign** if a critical check fails, or if the planned sample is reached and the result is inconclusive.
- **Don't ship** if a guardrail is harmed beyond its margin, if the primary metric is worse, or if an effect as
  large as the MDE is excluded.
- **Keep running** if the sample is not reached, if a guardrail is not cleared, or if the expected loss is above
  0.035 pp.
- **Ship** if the primary metric is significantly better and none of the above applies.
