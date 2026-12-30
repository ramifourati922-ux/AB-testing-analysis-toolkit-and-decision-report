# Experiment plan: <title>

Fill this in **before** the test starts, and do not change it afterwards. Put the same values in a YAML config
(see `configs/`), then run `python -m abkit plan configs/<name>.yml` to generate the filled version.

## 1. Hypotheses
- **H1:** <what changes, for whom, in which direction, and why>
- **H0:** <no effect on the primary metric>

## 2. Variants
- **Control:** <current version>
- **Treatment:** <new version>, planned share <50%>
- **Unit of randomisation and analysis:** <user, session, account>

## 3. Metrics
**Primary (a single one):** <the metric that decides>

**Secondary (Holm and Benjamini-Hochberg corrections):**
- <metrics that help to understand the result>

**Guardrails:**
- <metrics that must not get worse, each with a tolerated harm>

## 4. Sample size
| Parameter | Value |
|---|---|
| Expected control value | <from past data> |
| Minimum useful effect (MDE) | <smallest effect that is worth acting on> |
| Alpha (two-sided) / power | <5% / 80%> |
| Users needed: control / treatment | <from `python -m abkit power`> |
| Duration | <whole weeks> |

## 5. Analysis plan
- **Primary test:** <test>
- **Pre-period covariate (CUPED):** <column measured before the assignment>
- **Looks:** <number of planned analyses>
- **Bayesian analysis:** <prior and ROPE>
- **Segments (exploratory only):** <columns measured before the assignment>

## 6. Validity checks before reading any result
<sample ratio, duplicates, users in both groups, dates, A/A test>

## 7. Decision rules
- **Redesign** if <...>
- **Don't ship** if <...>
- **Keep running** if <...>
- **Ship** if <...>
