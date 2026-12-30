import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest
from statsmodels.stats.weightstats import CompareMeans, DescrStatsW

from abkit import frequentist as fq

RNG = np.random.default_rng(0)
A = RNG.lognormal(1, 1, 800)
B = RNG.lognormal(1.1, 1.2, 650)


def test_ztest_matches_statsmodels():
    e = fq.two_proportion_ztest(480, 4000, 560, 4100)
    z, p = proportions_ztest([560, 480], [4100, 4000])
    assert e.p_value == pytest.approx(p, rel=1e-10)
    low, high = confint_proportions_2indep(560, 4100, 480, 4000, method="wald")
    assert (e.ci_low, e.ci_high) == pytest.approx((low, high), rel=1e-6)
    r_low, r_high = confint_proportions_2indep(560, 4100, 480, 4000, compare="ratio", method="log")
    assert (e.rel_low + 1, e.rel_high + 1) == pytest.approx((r_low, r_high), rel=1e-3)


def test_welch_matches_scipy_and_statsmodels():
    e = fq.welch_ttest(A, B)
    assert e.p_value == pytest.approx(stats.ttest_ind(B, A, equal_var=False).pvalue, rel=1e-10)
    ci = CompareMeans(DescrStatsW(B), DescrStatsW(A)).tconfint_diff(usevar="unequal")
    assert (e.ci_low, e.ci_high) == pytest.approx(ci, rel=1e-8)


def test_degenerate_inputs():
    assert fq.two_proportion_ztest(0, 100, 0, 100).p_value == 1
    assert fq.welch_ttest(np.ones(5), np.ones(5)).p_value == 1
    assert np.isnan(fq.two_proportion_ztest(0, 100, 5, 100).rel_low)


def test_delta_method_against_formula_and_bootstrap():
    sessions = 1 + RNG.poisson(2, 5000)
    revenue = sessions * RNG.exponential(2, 5000)
    r, v = fq.ratio_moments(revenue, sessions)
    mx, my = revenue.mean(), sessions.mean()
    cov = np.cov(revenue, sessions)
    formula = (cov[0, 0] / my**2 - 2 * mx * cov[0, 1] / my**3 + mx**2 * cov[1, 1] / my**4) / 5000
    assert v == pytest.approx(formula, rel=1e-10)
    idx = RNG.integers(0, 5000, (3000, 5000))
    boot = revenue[idx].sum(1) / sessions[idx].sum(1)
    assert np.sqrt(v) == pytest.approx(boot.std(), rel=0.05)
    assert r == pytest.approx(revenue.sum() / sessions.sum())


def test_ratio_with_unit_denominator_is_a_mean():
    ratio, mean = fq.ratio_test(A, np.ones(800), B, np.ones(650)), fq.welch_ttest(A, B)
    assert (ratio.diff, ratio.se) == pytest.approx((mean.diff, mean.se))


def test_mann_whitney():
    r = fq.mann_whitney(A, B)
    assert r.p_value == pytest.approx(stats.mannwhitneyu(B, A).pvalue, rel=1e-6)
    assert r.prob_superiority == pytest.approx((B[:, None] > A[None, :]).mean())


@pytest.mark.parametrize("statistic", ["mean", "median"])
@pytest.mark.parametrize("method", ["percentile", "bca"])
def test_bootstrap_matches_scipy(statistic, method):
    ours = {ci.method: ci for ci in fq.bootstrap_cis(A, B, statistic, n_boot=20_000)}[method]
    f = getattr(np, statistic)
    theirs = stats.bootstrap(
        (B, A), lambda x, y, axis: f(x, axis=axis) - f(y, axis=axis),
        n_resamples=10_000, method=method, vectorized=True, batch=500, rng=np.random.default_rng(1),
    ).confidence_interval  # fmt: skip
    width = theirs.high - theirs.low
    assert ours.ci_low == pytest.approx(theirs.low, abs=0.05 * width)
    assert ours.ci_high == pytest.approx(theirs.high, abs=0.05 * width)


@pytest.mark.parametrize("zeros", [0.40, 0.4995, 0.7])
@pytest.mark.parametrize("statistic", ["mean", "median"])
def test_zero_inflated_shortcut_matches_plain_resampling(zeros, statistic):
    values = np.where(RNG.random(2001) < zeros, 0.0, RNG.lognormal(0, 1, 2001))
    fast = fq._resample(values, statistic, 6000, RNG)
    plain = getattr(np, statistic)(values[RNG.integers(0, 2001, (6000, 2001))], axis=1)
    assert stats.ks_2samp(fast, plain).pvalue > 0.001


def test_multinomial_shortcut_matches_plain_resampling():
    values = RNG.poisson(3, 4001).astype(float)
    fast = fq._resample(values, "mean", 4000, np.random.default_rng(1))
    assert fast.std() == pytest.approx(values.std() / np.sqrt(4001), rel=0.05)
    assert set(np.unique(fq._resample(values, "median", 200, RNG))) <= {2.0, 2.5, 3.0, 3.5, 4.0}


def test_jackknife_median():
    for n in (6, 7):
        v = RNG.normal(size=n)
        brute = [np.median(np.delete(np.sort(v), i)) for i in range(n)]
        assert fq._jackknife(v, "median") == pytest.approx(brute)


def test_corrections_match_statsmodels():
    p = RNG.uniform(0, 0.2, 12)
    assert fq.holm(p) == pytest.approx(multipletests(p, method="holm")[1])
    assert fq.benjamini_hochberg(p) == pytest.approx(multipletests(p, method="fdr_bh")[1])
