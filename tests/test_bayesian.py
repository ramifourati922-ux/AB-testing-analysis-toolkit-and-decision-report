import numpy as np
import pytest
from scipy import stats
from scipy.special import betaln

from abkit import bayesian as by
from abkit.simulate import RevenueModel, simulate


def exact_prob(a_a, b_a, a_b, b_b):
    """Closed form of P(B > A) for an integer a_b (Evan Miller's formula)."""
    i = np.arange(a_b)
    return np.exp(betaln(a_a + i, b_a + b_b) - np.log(b_b + i) - betaln(1 + i, b_b) - betaln(a_a, b_a)).sum()


@pytest.mark.parametrize("post", [(1, 1, 1, 1), (3, 20, 6, 18), (121, 881, 141, 861), (1, 101, 6, 96)])
def test_prob_matches_closed_form(post):
    a_a, b_a, a_b, b_b = post
    assert by.prob_beta_greater(a_b, b_b, a_a, b_a) == pytest.approx(exact_prob(*post), abs=1e-5)


def test_posterior_matches_analytical_result():
    r = by.beta_binomial(120, 1000, 140, 1000, rope=0.005)
    assert r.control == pytest.approx(121 / 1002, abs=1e-4)
    assert r.treatment == pytest.approx(141 / 1002, abs=1e-4)
    assert r.prob_better == pytest.approx(exact_prob(121, 881, 141, 861), abs=1e-5)
    sd = np.sqrt(stats.beta.var(121, 881) + stats.beta.var(141, 861))
    assert r.ci_high - r.ci_low == pytest.approx(2 * 1.96 * sd, rel=0.02)


def test_expected_loss_matches_monte_carlo_and_identity():
    r = by.beta_binomial(120, 1000, 140, 1000, rope=0.005)
    rng = np.random.default_rng(9)
    a, b = rng.beta(121, 881, 2_000_000), rng.beta(141, 861, 2_000_000)
    assert r.loss_treatment == pytest.approx(np.maximum(a - b, 0).mean(), rel=0.02)
    assert r.loss_control - r.loss_treatment == pytest.approx(20 / 1002, rel=1e-4)


def test_direction_flips_the_winner():
    up = by.beta_binomial(120, 1000, 140, 1000, rope=0.005)
    down = by.beta_binomial(120, 1000, 140, 1000, rope=0.005, sign=-1)
    assert down.prob_better == pytest.approx(1 - up.prob_better)
    assert down.loss_treatment == pytest.approx(up.loss_control)


def test_rope():
    assert by.rope_decision(0.02, 0.03, 0.01) == "better"
    assert by.rope_decision(0.02, 0.03, 0.01, sign=-1) == "worse"
    assert by.rope_decision(-0.03, -0.02, 0.01) == "worse"
    assert by.rope_decision(-0.005, 0.005, 0.01) == "equivalent"
    assert by.rope_decision(0.005, 0.02, 0.01) == "undecided"


def test_normal_lift_closed_form():
    flat = by.normal_lift(10, 0.5, 0.2, 0.1, by.NormalPrior(0, 1e6))
    assert (flat.ci_low, flat.ci_high) == pytest.approx((0.5 - 1.96 * 0.2, 0.5 + 1.96 * 0.2), abs=1e-3)
    assert flat.prob_better == pytest.approx(stats.norm.cdf(2.5))
    x = np.random.default_rng(0).normal(0.5, 0.2, 2_000_000)
    assert flat.loss_treatment == pytest.approx(np.maximum(-x, 0).mean(), rel=0.03)
    half = by.normal_lift(10, 0.5, 0.2, 0.1, by.NormalPrior(0, 0.2))
    assert half.diff == pytest.approx(0.25)


def test_revenue_model_recovers_truth_and_passes_its_checks():
    model = RevenueModel()
    sim = simulate(60_000, "revenue", 0.10, revenue=model, seed=5)
    arms = [g.to_numpy() for _, g in sim.data.groupby("group")["metric"]]
    r = by.zero_inflated_lognormal(*arms, rope=0.1)
    # 4 posterior standard deviations; interval coverage is measured in validation/.
    assert r.diff == pytest.approx(sim.true_effect, abs=4 * r.draws.std())
    assert r.control == pytest.approx(model.mean, rel=0.05)
    assert all(check.ok for check in by.posterior_predictive(arms[0]))


def test_predictive_check_catches_a_wrong_model():
    values = np.random.default_rng(1).gamma(0.3, 10, 20_000)
    assert not all(check.ok for check in by.posterior_predictive(values))
    with pytest.raises(ValueError):
        by.posterior_predictive(np.zeros(100))
