# abkit: from A/B test data to a decision

A small Python library, a command line tool and a Streamlit app (English/French) that take an A/B test from its design to
a written decision: **ship, don't ship, keep running or redesign**.

Every statistical method is checked on thousands of simulated experiments whose true effect is known. The measured error
rates are [below](#does-it-work-measured-error-rates).

**Live demo:** _link to add after deployment_ ([how to deploy](docs/deploy.md))

![20-second demo: the peeking trap, its correction, and a "keep running" decision](docs/images/demo.gif)

![Results page](docs/images/app_results.png)

## What it does

```mermaid
flowchart LR
    A[Design<br/>hypothesis, metrics,<br/>sample size] --> B[Sanity checks<br/>SRM, duplicates,<br/>dates, A/A]
    B -->|critical failure| R[Redesign]
    B -->|OK| C[Analysis<br/>frequentist + Bayesian,<br/>CUPED, sequential]
    C --> D[Segments<br/>exploratory]
    C --> E{Decision rules}
    D -.-> E
    E --> S[Ship]
    E --> N[Don't ship]
    E --> K[Keep running]
    E --> R
```

- **Design:** one YAML file per experiment, with a primary metric, secondary metrics, guardrails and decision thresholds.
  Power, sample size and duration calculators.
- **Sanity checks before any result:** sample ratio mismatch, users in both groups, duplicates, dates, drift of the
  effect, A/A test.
- **Analysis:** frequentist and Bayesian side by side, for rates, means, revenue and ratios.
- **Decision report:** Markdown, PDF and Word. All numbers come from code and the text from templates. No LLM is involved.

## Case studies

| Experiment | Users | Effect on the primary metric (95% interval) | P(better) | Decision |
|---|---|---|---|---|
| [E-commerce landing page](reports/landing_page.md) | 290,584 | conversion −0.16 pp (−0.39 to +0.08) | 9.5% | **Don't ship** |
| [Cookie Cats, gate at level 40](reports/cookie_cats.md) | 90,189 | day-7 retention −0.82 pp (−1.33 to −0.31) | < 0.1% | **Don't ship** |
| [Marketing, ads vs PSA](reports/marketing.md) | 588,101 | conversion +0.77 pp (+0.60 to +0.94) | > 99.9% | **Ship** |
| [One-page checkout](reports/checkout.md) (simulated) | 80,000 | conversion +0.92 pp (+0.52 to +1.33) | > 99.9% | **Keep running** |

- **Landing page:** not significant, but that is not the reason to stop. The interval excludes the smallest useful effect
  (0.6 pp), so more data would not change the decision.
- **Cookie Cats:** the later gate loses players. The group sizes are also a little unusual (p = 0.009), which the report
  flags for investigation.
- **Marketing:** the ads clearly cause purchases. Their cost is not in the data, so the report does not say that they are
  profitable.
- **Checkout:** the simulated feature really works (+1 pp), but the refund guardrail looks worse by chance. The rule asks
  for more data: it neither ignores the signal nor cancels a good feature.

These are retrospective analyses. The [plans](docs/preregistration/) were written after the public data was available.

## Does it work? Measured error rates

Under "no effect", a 5% test must be wrong 5% of the time, and a 95% interval must contain the truth 95% of the time.

<!-- validation:start -->
| Method | Metric | Simulations | False positives (target 5%) | Coverage (target 95%) | Power | Power in theory |
|---|---|---|---|---|---|---|
| Two-proportion z-test | binary | 4,992 | 4.9% (±0.6) | 95.1% | 79.5% | 79.6% |
| Beta-Binomial (uniform prior) | binary | 2,496 | 5.0% (±0.9) | 94.9% | 79.6% | – |
| Welch t-test + CUPED | binary | 4,992 | 4.7% (±0.6) | 95.3% | 87.3% | – |
| Welch t-test | continuous | 4,992 | 5.5% (±0.6) | 94.7% | 79.7% | 79.8% |
| Welch t-test + CUPED | continuous | 4,992 | 4.7% (±0.6) | 94.8% | 97.3% | 97.5% |
| Mann-Whitney U | continuous | 4,992 | 5.4% (±0.6) | – | 78.3% | – |
| Normal-Normal (weak prior) | continuous | 4,992 | 5.5% (±0.6) | 94.7% | 79.7% | – |
| Bootstrap median, percentile | continuous | 1,992 | 4.9% (±1.0) | 95.5% | 58.5% | – |
| Bootstrap median, bca | continuous | 1,992 | 5.8% (±1.0) | 94.6% | 59.1% | – |
| Welch t-test | revenue | 4,008 | 5.3% (±0.7) | 94.6% | 71.8% | 71.5% |
| Welch t-test + CUPED | revenue | 4,008 | 5.5% (±0.7) | 94.4% | 72.9% | – |
| Bootstrap mean, percentile | revenue | 1,992 | 5.8% (±1.0) | 94.0% | 73.9% | – |
| Bootstrap mean, bca | revenue | 1,992 | 6.8% (±1.0) | 93.2% | 74.7% | – |
| Zero-inflated lognormal | revenue | 1,992 | 5.1% (±1.0) | 94.7% | 76.8% | – |
| Delta method | ratio | 4,992 | 4.5% (±0.6) | 95.3% | 85.0% | – |
<!-- validation:end -->

**Peeking:** with 14 looks at the data, stopping at the first p < 0.05 gives **22.2%** false positives instead of 5%. The
O'Brien-Fleming boundary brings this back to **4.9%**, keeps 77.8% power (79.5% for a single final look), and uses 77% of
the sample on average when the effect is real.

![Peeking inflates false positives](docs/images/peeking.png)

**One weak point:** on heavy-tailed revenue the BCa bootstrap is slightly too optimistic (6.8% false positives). Decisions
use Welch's test, which stays at 5.3%. Full results: [docs/validation.md](docs/validation.md).

## Methods, and when to use them

| Question | Method |
|---|---|
| Did a rate change? | Two-proportion z-test, Beta-Binomial model |
| Did a mean change? | Welch's t-test, Normal model |
| Did a skewed metric change (revenue, game rounds)? | Welch + bootstrap + Mann-Whitney, zero-inflated lognormal model |
| Did a ratio change (revenue per session)? | Delta method |
| Can I get a narrower interval without more users? | CUPED, with data from before the test |
| Can I look at the results early? | O'Brien-Fleming alpha spending, or mSPRT |
| I have many metrics or segments | Holm, Benjamini-Hochberg, hierarchical shrinkage |

Formulas, priors, decision rules and references: [docs/methods.md](docs/methods.md).

## Frequentist or Bayesian?

They answer different questions about the same data.

- **Frequentist:** "If the change did nothing, how surprising would this result be?" It controls how often you are wrong
  in the long run.
- **Bayesian:** "Given the data and what I knew before, how likely is it that B is better, and how much do I lose if I am
  wrong?" It is easier to use for a decision, but it needs a prior.

With a lot of data and a weak prior, they give almost the same interval, as in the case studies. They differ when data is
scarce, when the prior is strong, or close to the threshold. Bayesian results are **not** immune to peeking: stopping as
soon as P(better) passes 95% also creates false winners.

## Pitfalls it prevents

| Pitfall | What happens | What abkit does |
|---|---|---|
| **Peeking** | 14 looks give 22% false positives | Boundaries that account for the looks. A test stopped early needs stronger evidence |
| **Sample ratio mismatch** | Lost users bias everything | Checks it first, and blocks the decision if it fails |
| **Multiple testing** | 10 metrics give a 40% chance of a false positive | One primary metric, corrections for the others |
| **Simpson's paradox** | The overall effect contradicts every segment | Compares pooled and within-segment effects, and warns |
| **Wrong unit** | Testing sessions instead of users gives 14% false positives | Delta method |
| **"Significant" but useless** | A tiny effect gets shipped | Compares the interval with the smallest useful effect |

## Run it

With [uv](https://docs.astral.sh/uv/), on Windows, macOS or Linux:

```bash
uv sync --all-extras
uv run streamlit run app/streamlit_app.py --server.address 127.0.0.1   # then open http://127.0.0.1:8501

uv run python -m abkit analyze configs/checkout.yml --out output        # add --lang fr for French
uv run python -m abkit power --baseline 0.10 --mde 0.01 --daily 2000
uv run python -m abkit data                                             # downloads the public datasets
```

`checkout` and `marketing` work right away. `landing_page` and `cookie_cats` need `python -m abkit data` first (no Kaggle
account needed).

As a library:

```python
import pandas as pd
from abkit.analysis import analyse
from abkit.config import load_config
from abkit.decision import decide

config = load_config("configs/checkout.yml")
analysis = analyse(pd.read_parquet(config.data), config)
print(decide(analysis).verdict, analysis.primary.used.ci_low, analysis.primary.bayes.prob_better)
```

Tests and validation:

```bash
uv run pytest -n auto                 # includes a fast subset of the simulations
uv run python -m validation.run       # full simulations, a few minutes
```

## Data

| Dataset | Licence | In this repository? |
|---|---|---|
| [Landing page test](docs/data_cards/landing_page.md) | not stated | No, downloaded by script |
| [Cookie Cats](docs/data_cards/cookie_cats.md) | not stated | No, downloaded by script |
| [Marketing campaign](docs/data_cards/marketing.md) | CC0 | Yes |
| [Simulated checkout](docs/data_cards/simulated.md) | MIT | Yes |

## Limitations

- Two variants only. A test with several treatments must be analysed pair by pair, without correction across pairs.
- One row per user. Repeated measures must be aggregated first.
- Users are assumed independent: no network effects, no cluster randomisation.
- None of the public datasets has revenue, guardrails and a pre-period covariate together. Those features are shown on
  simulated data only.
- The impact estimate assumes that the effect stays the same after the test.
- CUPED is not available for ratio metrics.

## Project structure

```
abkit/         the library: design, sanity, frequentist, cuped, sequential, bayesian, segments, decision, report
app/           Streamlit app
configs/       one YAML file per experiment
validation/    simulations that measure the error rates
reports/       the case studies (Markdown, PDF, Word)
docs/          methods, validation results, data cards, experiment plans, deployment
tests/         pytest suite
```

Code under the [MIT licence](LICENSE). Datasets keep their own terms.
