# Data card: simulated experiments

| | |
|---|---|
| **Source** | `abkit/simulate.py`, seeded |
| **Licence** | Same as the code |
| **Demo file** | `data/demo/checkout.parquet`: 80,000 users, 28 days (`simulate_checkout()`, seed 2026) |

## Demo: one-page checkout
**True effects:** conversion +1.0 pp for every user type. Order value, refunds per order and latency do not change.

`variant`, `date`, `converted`, `revenue` (zero or lognormal), `sessions`, `refunded`, `latency_ms`,
`pre_spend` (before the test), `device`, `country`, `customer` (new/returning).

## Generator used for validation: `simulate()`
| Metric | Model |
|---|---|
| binary | Bernoulli, absolute effect on the rate |
| continuous | Normal, absolute effect on the mean |
| revenue | zero-inflated lognormal, relative effect on the order value |

The covariate and the outcome are linked with a Gaussian copula: a hidden "activity" score drives both. Users are
assigned by independent coin flips, so group sizes vary as in a real test.

## Limits
Simulated users are independent, the effect is the same for all of them, and there is no novelty effect, no bot traffic
and no logging error, unless a test adds them on purpose.
