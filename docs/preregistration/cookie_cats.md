# Experiment plan: Cookie Cats: first gate at level 30 vs level 40

**Retrospective.** This plan was written after the data was public, so it is not a true pre-registration. It shows how the plan would have been written.

## 1. Hypotheses
- **H1:** Moving the first gate from level 30 to level 40 increases 7-day retention.
- **H0:** Moving the gate does not change 7-day retention.

## 2. Variants
- **Control:** `gate_30`
- **Treatment:** `gate_40`, planned share 50%
- **Unit of randomisation and analysis:** user (`userid`)

## 3. Metrics
**Primary (a single one):** Day-7 retention (binary, `retention_7`, good direction: increase)

**Secondary (Holm and Benjamini-Hochberg corrections):**
- Game rounds (14 days) (revenue, `sum_gamerounds`, good direction: increase)

**Guardrails:**
- Day-1 retention (binary, `retention_1`, good direction: increase), tolerated harm: 3.0% relative

## 4. Sample size
| Parameter | Value |
|---|---|
| Expected control value | 19.00% |
| Minimum useful effect (MDE) | 1.00 pp |
| Alpha (two-sided) / power | 5% / 80% |
| Users needed: control / treatment | 24,641 / 24,641 |
| Duration | unknown: the daily traffic is not documented |

## 5. Analysis plan
- **Primary test:** two-proportion z-test
- **Pre-period covariate (CUPED):** none available
- **Looks:** a single look at the planned sample size, O'Brien-Fleming alpha spending. An unplanned early look pays the same price.
- **Bayesian analysis:** prior worth 2 observations (binary metrics) or a Normal prior of 10 MDEs (means); ROPE ±0.50 pp
- **Segments (exploratory only):** none

## 6. Validity checks before reading any result
Sample ratio mismatch (threshold p < 0.001), users in both groups, duplicates, missing values,
enrolment dates, drift of the effect, A/A test.

## 7. Decision rules
- **Redesign** if a critical check fails, or if the planned sample is reached and the result is inconclusive.
- **Don't ship** if a guardrail is harmed beyond its margin, if the primary metric is worse, or if an effect as
  large as the MDE is excluded.
- **Keep running** if the sample is not reached, if a guardrail is not cleared, or if the expected loss is above
  0.050 pp.
- **Ship** if the primary metric is significantly better and none of the above applies.
