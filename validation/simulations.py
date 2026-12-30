"""Seeded simulations that measure the error rates of every method in abkit.

Each task simulates many experiments with a known true effect and counts how often a method rejects,
and how often its interval contains the truth.
"""

from __future__ import annotations

import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

from abkit import bayesian as by  # noqa: E402
from abkit import design  # noqa: E402
from abkit import frequentist as fq  # noqa: E402
from abkit.cuped import cuped  # noqa: E402
from abkit.segments import shrink  # noqa: E402
from abkit.sequential import always_valid_ci, simulate_peeking  # noqa: E402
from abkit.simulate import RevenueModel, simulate  # noqa: E402

ALPHA = 0.05
SEED = 20260105
RHO = 0.7
SPEC = {
    # metric: (users, effect under H1, repetitions, expensive repetitions)
    "binary": (4000, 0.028, 5_000, 2_500),
    "continuous": (2000, 0.125, 5_000, 2_000),
    "revenue": (10_000, 0.30, 4_000, 2_000),
    "ratio": (2000, 0.15, 5_000, 0),
}


@dataclass
class Row:
    method: str
    metric: str
    n_sims: int
    false_positive_rate: float
    power: float
    expected_power: float | None
    coverage: float | None


Tally = dict[str, list[tuple[bool, bool | None]]]


def _ratio_data(n: int, effect: float, rng: np.random.Generator) -> tuple[np.ndarray, ...]:
    """Revenue per session, with several sessions per user and user-level heterogeneity."""
    treated = rng.random(n) < 0.5
    sessions = 1 + rng.poisson(2, n)
    level = rng.gamma(2, 0.5, n) * np.where(treated, 1 + effect, 1.0)
    noise = rng.gamma(sessions, 1.0)  # sum of one exponential amount per session
    return level * noise, sessions.astype(float), treated


def _run(metric: str, effect: float, n: int, block: int, reps: int, expensive: int) -> Tally:
    rng = np.random.default_rng([SEED, sorted(SPEC).index(metric), int(effect != 0), block])
    out: Tally = defaultdict(list)

    def add(name: str, e: fq.Effect, truth: float) -> None:
        out[name].append((e.significant, e.ci_low <= truth <= e.ci_high))

    def add_bayes(name: str, b: by.BayesResult, truth: float) -> None:
        clear = b.prob_better > 1 - ALPHA / 2 or b.prob_better < ALPHA / 2
        out[name].append((clear, b.ci_low <= truth <= b.ci_high))

    for i in range(reps):
        if metric == "ratio":
            x, s, treated = _ratio_data(n, effect, rng)
            add("Delta method", fq.ratio_test(x[~treated], s[~treated], x[treated], s[treated]), effect)
            continue
        sim = simulate(n, metric, effect, covariate_corr=RHO, seed=rng)  # type: ignore[arg-type]
        truth = sim.true_effect
        t = (sim.data["group"] == "treatment").to_numpy()
        y, x = sim.data["metric"].to_numpy(dtype=float), sim.data["covariate"].to_numpy(dtype=float)
        c_y, t_y = y[~t], y[t]
        costly = i < expensive
        welch = fq.welch_ttest(c_y, t_y)
        if metric == "binary":
            counts = int(c_y.sum()), len(c_y), int(t_y.sum()), len(t_y)
            add("Two-proportion z-test", fq.two_proportion_ztest(*counts), truth)
            if costly:
                add_bayes(
                    "Beta-Binomial (uniform prior)", by.beta_binomial(*counts, 0.01, n_draws=4000), truth
                )
        else:
            add("Welch t-test", welch, truth)
        add("Welch t-test + CUPED", cuped(c_y, t_y, x[~t], x[t]).effect, truth)
        if metric == "continuous":
            out["Mann-Whitney U"].append((fq.mann_whitney(c_y, t_y).p_value < ALPHA, None))
            prior = by.NormalPrior(0, 10 * SPEC[metric][1])
            add_bayes(
                "Normal-Normal (weak prior)", by.normal_lift(0.1, welch.diff, welch.se, 0.01, prior), truth
            )
            if costly:
                for ci in fq.bootstrap_cis(c_y, t_y, "median", ALPHA, 1000, seed=i):
                    name = f"Bootstrap median, {ci.method}"
                    out[name].append((ci.ci_low > 0 or ci.ci_high < 0, ci.ci_low <= truth <= ci.ci_high))
        if metric == "revenue" and costly:
            for ci in fq.bootstrap_cis(c_y, t_y, "mean", ALPHA, 1000, seed=i):
                name = f"Bootstrap mean, {ci.method}"
                out[name].append((ci.ci_low > 0 or ci.ci_high < 0, ci.ci_low <= truth <= ci.ci_high))
            add_bayes(
                "Zero-inflated lognormal",
                by.zero_inflated_lognormal(c_y, t_y, 0.1, seed=i, n_draws=4000),
                truth,
            )
    return dict(out)


def _expected_power(method: str, metric: str) -> float | None:
    """Theoretical power, when a simple formula exists."""
    n, effect, *_ = SPEC[metric]
    if metric == "binary" and "z-test" in method:
        return design.power_proportions(0.10, effect, n)
    if metric == "continuous" and method.startswith("Welch"):
        sd = np.sqrt(1 - RHO**2) if "CUPED" in method else 1.0
        return design.power_means(sd, effect, n)
    if metric == "revenue" and method == "Welch t-test":
        model = RevenueModel()
        sd = model.sd * np.sqrt((1 + (1 + effect) ** 2) / 2)
        return design.power_means(sd, effect * model.mean, n)
    return None


def error_rates(pool: ProcessPoolExecutor, scale: float, blocks: int = 24) -> list[Row]:
    jobs = {}
    for metric, (n, effect, reps, expensive) in SPEC.items():
        for h1 in (False, True):
            r = max(1, round(reps * scale / blocks))
            e = round(expensive * scale / blocks)
            jobs[metric, h1] = [
                pool.submit(_run, metric, effect if h1 else 0.0, n, b, r, e) for b in range(blocks)
            ]
    merged: dict[tuple[str, bool], Tally] = {}
    for key, futures in jobs.items():
        total: Tally = defaultdict(list)
        for future in futures:
            for name, values in future.result().items():
                total[name] += values
        merged[key] = total
    rows = []
    for metric in SPEC:
        null, alt = merged[metric, False], merged[metric, True]
        for name in null:
            # Coverage is measured on both scenarios together.
            covered = [c for _, c in null[name] + alt[name] if c is not None]
            rows.append(
                Row(
                    name, metric, len(null[name]),
                    float(np.mean([r for r, _ in null[name]])),
                    float(np.mean([r for r, _ in alt[name]])),
                    _expected_power(name, metric),
                    float(np.mean(covered)) if covered else None,
                )
            )  # fmt: skip
    return rows


def naive_ratio(n_sims: int) -> float:
    """False positive rate of the classic mistake: a t-test on sessions when users are randomised."""
    rng = np.random.default_rng([SEED, 10])
    hits = 0
    for _ in range(n_sims):
        treated = rng.random(1000) < 0.5
        sessions = 1 + rng.poisson(2, 1000)
        rows = np.repeat(rng.gamma(2, 0.5, 1000), sessions) * rng.exponential(1, sessions.sum())
        group = np.repeat(treated, sessions)
        hits += fq.welch_ttest(rows[~group], rows[group]).significant
    return hits / n_sims


def cuped_reduction(n_sims: int) -> list[dict[str, float]]:
    out = []
    for j, rho in enumerate((0.3, 0.5, 0.7, 0.9)):
        rng = np.random.default_rng([SEED, 20, j])
        raw, adjusted, claimed = [], [], []
        for _ in range(n_sims):
            d = simulate(1000, "continuous", 0.1, covariate_corr=rho, seed=rng).data
            t = (d["group"] == "treatment").to_numpy()
            y, x = d["metric"].to_numpy(), d["covariate"].to_numpy()
            r = cuped(y[~t], y[t], x[~t], x[t])
            raw.append(y[t].mean() - y[~t].mean())
            adjusted.append(r.effect.diff)
            claimed.append(r.variance_reduction)
        out.append(
            {
                "rho": rho,
                "theory": rho**2,
                "reported": float(np.mean(claimed)),
                "empirical": float(1 - np.var(adjusted) / np.var(raw)),
                "bias": float(np.mean(adjusted) - 0.1),
            }
        )
    return out


def srm_rates(n_sims: int) -> dict[str, float]:
    rng = np.random.default_rng([SEED, 30])

    def rate(share: float, level: float) -> float:
        k = rng.binomial(100_000, share, n_sims)
        return float((stats.chisquare([100_000 - k, k]).pvalue < level).mean())

    return {
        "false_alarm_005": rate(0.5, 0.05),
        "false_alarm_0001": rate(0.5, 0.001),
        "detect_51_49": rate(0.51, 0.001),
    }


def sequential_rates(n_sims: int) -> dict[str, dict[str, dict[str, float]]]:
    out = {}
    for looks in (5, 14, 28):
        users = 14_000 // looks
        effect = design.mde_proportions(0.10, 2 * users * looks)
        null = simulate_peeking(looks, users, 0.10, 0.0, ALPHA, n_sims, seed=SEED + looks)
        alt = simulate_peeking(looks, users, 0.10, effect, ALPHA, n_sims, seed=SEED + looks + 1)
        out[str(looks)] = {
            "false_positive_rate": null.rejection_rate,
            "power": alt.rejection_rate,
            "average_sample": alt.average_sample,
        }
    return out


def always_valid_coverage(n_sims: int, looks: int = 28) -> float:
    """Share of experiments where the confidence sequence covers the truth at every look."""
    rng = np.random.default_rng([SEED, 40])
    n = 500 * np.arange(1, looks + 1)
    se = np.sqrt(2 * 0.09 / n)
    truth = 0.01
    paths = truth + rng.normal(0, np.sqrt(2 * 0.09 * 500), (n_sims, looks)).cumsum(axis=1) / n
    half = np.array([always_valid_ci(0.0, s, 0.01, ALPHA)[1] for s in se])
    return float((np.abs(paths - truth) <= half).all(axis=1).mean())


def multiple_testing(n_sims: int, tests: int = 10) -> dict[str, float]:
    rng = np.random.default_rng([SEED, 50])
    null = 2 * stats.norm.sf(np.abs(rng.standard_normal((n_sims, tests))))
    half = tests // 2
    shift = np.r_[np.full(half, 3.0), np.zeros(tests - half)]
    mixed = 2 * stats.norm.sf(np.abs(rng.standard_normal((n_sims, tests)) + shift))
    bh = np.array([fq.benjamini_hochberg(p) for p in mixed]) < ALPHA
    return {
        "fwer_raw": float((null < ALPHA).any(axis=1).mean()),
        "fwer_holm": float((np.array([fq.holm(p) for p in null]) < ALPHA).any(axis=1).mean()),
        "fdr_bh": float((bh[:, half:].sum(axis=1) / np.maximum(bh.sum(axis=1), 1)).mean()),
        "fdr_bound": ALPHA * (tests - half) / tests,
    }


def shrinkage(n_sims: int) -> dict[str, float]:
    """Eight noisy segments: error and coverage of the raw and the shrunken effects."""
    rng = np.random.default_rng([SEED, 60])
    raw, fitted, cover_raw, cover_fit = [], [], [], []
    se = np.array([0.005, 0.005, 0.008, 0.01, 0.01, 0.015, 0.02, 0.02])
    for i in range(n_sims):
        truth = rng.normal(0.01, abs(rng.normal(0, 0.01)), 8)
        y = rng.normal(truth, se)
        fit = shrink(y, se, 0.01, n_draws=4000, seed=i)
        raw.append((y - truth) ** 2)
        fitted.append((fit.mean - truth) ** 2)
        cover_raw.append(np.abs(y - truth) <= 1.96 * se)
        cover_fit.append((fit.low <= truth) & (truth <= fit.high))
    return {
        "rmse_raw": float(np.sqrt(np.mean(raw))),
        "rmse_shrunk": float(np.sqrt(np.mean(fitted))),
        "coverage_raw": float(np.mean(cover_raw)),
        "coverage_shrunk": float(np.mean(cover_fit)),
    }


def run_all(scale: float = 1.0, workers: int | None = None) -> dict:
    """``scale`` multiplies the number of simulations: 1 for the published results, less for CI."""

    def k(n: int) -> int:
        return max(50, round(n * scale))

    workers = workers or min(8, max(1, (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(workers) as pool:
        extra = {
            "naive_ratio": pool.submit(naive_ratio, k(4000)),
            "cuped": pool.submit(cuped_reduction, k(4000)),
            "srm": pool.submit(srm_rates, k(200_000)),
            "sequential": pool.submit(sequential_rates, k(20_000)),
            "always_valid_coverage": pool.submit(always_valid_coverage, k(20_000)),
            "multiple_testing": pool.submit(multiple_testing, k(20_000)),
            "shrinkage": pool.submit(shrinkage, k(2000)),
        }
        rows = error_rates(pool, scale)
        results = {name: future.result() for name, future in extra.items()}
    return {"alpha": ALPHA, "seed": SEED, "scale": scale, "methods": [asdict(r) for r in rows], **results}
